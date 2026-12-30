"""从 XP2 与本机 PVP 脚本复核晋升数据，在计算客机拟合顺序。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from client import vm_check
from client.train_strategy import research_inputs
from client.train_volley import _train
from code_probe import DLL_SHA256, MOD_DIGESTS,verify_inputs

ROOT=vm_check.ROOT
RULES=(("RESEARCHER","SCIENCE"),("CONNOISSEUR","CULTURE"))


def rates(doc: ET.Element,sql: str) -> list[int]:
    values: list[int]=[]
    for role,category in RULES:
        name="GOVERNOR_PROMOTION_EDUCATOR_"+role
        mod=f"{role}_{category}_CITIZEN"
        links=[r.findtext("ModifierId") for r in doc.findall("./GovernorPromotionModifiers/Row")
               if r.findtext("GovernorPromotionType")==name]
        kinds=[r.findtext("ModifierType") for r in doc.findall("./Modifiers/Row") if r.findtext("ModifierId")==mod]
        args=[(r.findtext("Name"),r.findtext("Value")) for r in doc.findall("./ModifierArguments/Row")
              if r.findtext("ModifierId")==mod]
        if (doc.find(f"./GovernorPromotionSets/Row[@GovernorType='GOVERNOR_THE_EDUCATOR'][@GovernorPromotion='{name}']") is None
                or links!=[mod] or kinds!=["MODIFIER_SINGLE_CITY_ADJUST_CITY_YIELD_PER_POPULATION"]
                or len(args)!=2 or dict(args)!={"Amount":"1","YieldType":"YIELD_"+category}):
            raise ValueError("unexpected governor modifiers")
        match=re.findall(r"^\s*UPDATE ModifierArguments SET Value='0\.([1-9])' WHERE ModifierId='"+
                         mod+r"' AND Name='Amount';\s*$",sql,re.M)
        if len(match)!=1:
            raise ValueError("unknown governor rate")
        values.append(int(match[0]))
    return values


def inputs(game: Path) -> tuple[list[list[int]],list[int]]:
    verify_inputs(game)
    xml=ET.parse(game/"DLC/Expansion2/Data/Expansion1_Governors.xml")
    mod=game.parent.parent/"workshop/content/289070/3475004450"
    sql=(mod/"civs_sql.sql").read_text(encoding="utf-8-sig")
    amounts=rates(xml.getroot(),sql)
    _,costs=research_inputs(game)
    pools=[sorted({v for k,v in costs.items() if k.startswith(prefix)}) for prefix in ("TECH_","CIVIC_")]
    return pools,amounts


def source(game: Path) -> bytes:
    pools,amounts=inputs(game)
    finish="""
model=fit(pools,rates)
model["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""
    return "\n".join([vm_check._SETUP,(ROOT/"governor_fit.py").read_text(encoding="utf8"),
                      "pools="+repr(pools),"rates="+repr(amounts),finish]).encode()


def verified(game: Path,model: Path) -> list[int]:
    data=json.loads(model.read_text(encoding="utf8"))
    if (data.get("scope")!="governor-order" or data.get("dll")!=DLL_SHA256 or data.get("mods")!=MOD_DIGESTS
            or data.get("rates")!=[8,6] or data.get("source_sha256")!=hashlib.sha256(source(game)).hexdigest()):
        raise ValueError("governor training inputs changed")
    w: list[int]=data["weights"]
    literal(w)
    return w


def literal(weights: list[int]) -> str:
    if (not isinstance(weights,list) or len(weights)!=4 or any(type(x) is not int or x<0 for x in weights)
            or sum(weights)!=10):
        raise ValueError("invalid governor weights")
    return "local orderWeights={"+",".join(map(str,weights))+"}"


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("game","target"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    _train(source(args.game),args.target)
