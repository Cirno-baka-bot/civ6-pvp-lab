"""从本机基础和 XP2 XML 提取研究成本，在独立计算机训练科文排序。"""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from xml.etree import ElementTree as ET

from client import vm_check
from client.train_volley import _train
from code_probe import DLL_SHA256, MOD_DIGESTS
from research_path import load

ROOT=vm_check.ROOT


def research_inputs(game: Path) -> tuple[dict[str,list[str]],dict[str,int]]:
    tree=load(game)
    base=game/"Base/Assets/Gameplay/Data"
    xp=game/"DLC/Expansion2/Data"
    merged: dict[str,int]={}
    removed={r.attrib["Type"] for r in ET.parse(xp/"Expansion2_RemoveData.xml").findall("./Types/Delete")}
    for table,key in (("Technologies","TechnologyType"),("Civics","CivicType")):
        costs: dict[str,int]={}
        for i,path in enumerate((base/f"{table}.xml",xp/f"Expansion1_{table}.xml",xp/f"Expansion2_{table}.xml")):
            if i==1:
                for name in removed:
                    costs.pop(name,None)
            for row in ET.parse(path).findall(f"./{table}/*"):
                if row.tag=="Row":
                    name=row.attrib[key]
                    if name in costs:
                        raise ValueError("duplicate research row")
                    costs[name]=int(row.attrib["Cost"])
                elif row.tag=="Update":
                    patch=row.find("Set")
                    if patch is None:
                        raise ValueError("missing update")
                    value=patch.get("Cost") or patch.findtext("Cost")
                    if value is not None:
                        where=row.find("Where")
                        if where is None or where.get(key) not in costs:
                            raise ValueError("unknown research cost")
                        costs[where.attrib[key]]=int(value)
                else:
                    raise ValueError("unexpected research cost operation")
        merged.update(costs)
    if merged.keys()!=tree.parents.keys():
        raise ValueError("research cost coverage mismatch")
    paths={k:sorted(tree.needed({k},set())) for k in sorted(merged) if k not in tree.dynamic}
    if any(merged[k]<=0 for k in paths):
        raise ValueError("invalid research cost")
    return paths,{k:merged[k] for k in paths}


def source(game: Path) -> bytes:
    paths,costs=research_inputs(game)
    ui=(game/"Base/Assets/UI/TechAndCivicUnlockables.lua").read_bytes()
    if b"GetFilteredUnlockableItems" not in ui or b"RemoveReplacedUnlockables" not in ui:
        raise ValueError("unexpected unlock API")
    finish="""
model=train_strategy(graph,costs)
model["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""
    return "\n".join([vm_check._SETUP,"ui_digest="+repr(hashlib.sha256(ui).hexdigest()),
                      (ROOT/"strategy_fit.py").read_text(encoding="utf8"),
                      "graph="+json.dumps(paths,sort_keys=True),"costs="+json.dumps(costs,sort_keys=True),
                      finish]).encode()


def rank(weights: list[float]) -> str:
    if (not isinstance(weights,list) or len(weights)!=10 or not any(weights)
            or any(type(w) not in (int,float) or not math.isfinite(w) or abs(w)>1000 for w in weights)):
        raise ValueError("invalid research weights")
    return "local weights={"+",".join(map(str,weights))+"}\n"+(ROOT/"client/strategy_rank.lua").read_text(encoding="utf8")


def module(weights: list[float],dynamic: list[str]) -> str:
    if any(not re.fullmatch(r"(TECH|CIVIC)_[A-Z0-9_]+",key) for key in dynamic):
        raise ValueError("invalid dynamic entry")
    return "\n".join(["local dynamic={"+",".join(key+"=true" for key in dynamic)+"}",
                      "local chooseGoal=(function()",rank(weights),"end)()",
                      (ROOT/"client/duo_strategy.lua").read_text(encoding="utf8")])


def verified(game: Path,path: Path) -> tuple[list[float],list[str]]:
    data=json.loads(path.read_text(encoding="utf8"))
    if (data.get("scope")!="weighted-unlocks" or data.get("dll")!=DLL_SHA256
            or data.get("mods")!=MOD_DIGESTS or data.get("source_sha256")!=hashlib.sha256(source(game)).hexdigest()):
        raise ValueError("strategy inputs changed")
    weights: list[float]=data["weights"]
    rank(weights)
    return weights,sorted(load(game).dynamic)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    _train(source(args.game),args.target)
