"""核对本机建造者配置，离线训练有限次数的改良路线排序。"""
import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from client import vm_check
from client.train_volley import _train
from code_probe import DLL_SHA256, MOD_DIGESTS, verify_inputs

ROOT=vm_check.ROOT
LAND=("FARM","MINE","QUARRY","PASTURE","CAMP","PLANTATION")


def source(game: Path) -> bytes:
    verify_inputs(game)
    data=game/"Base/Assets/Gameplay/Data"
    unit=ET.parse(data/"Units.xml").find("./Units/Row[@UnitType='UNIT_BUILDER']")
    if unit is None or (unit.get("BuildCharges"),unit.get("Domain"))!=("3","DOMAIN_LAND"):
        raise ValueError("base builder changed")
    doc=ET.parse(data/"Improvements.xml")
    for suffix in LAND:
        key="IMPROVEMENT_"+suffix
        row=doc.find(f"./Improvements/Row[@ImprovementType='{key}']")
        if row is None or row.get("Buildable")!="true":
            raise ValueError("base improvement changed")
    finish="""
model=train_routes()
model["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""
    return "\n".join([vm_check._SETUP,"land="+json.dumps(LAND),
                      (ROOT/"builder_fit.py").read_text(encoding="utf8"),finish]).encode()


def verified(game: Path,path: Path) -> list[int]:
    data=json.loads(path.read_text(encoding="utf8"))
    if (data.get("scope")!="visible-builder-route" or data.get("dll")!=DLL_SHA256
            or data.get("mods")!=MOD_DIGESTS or data.get("source_sha256")!=hashlib.sha256(source(game)).hexdigest()):
        raise ValueError("wrong route model or source")
    weights: list[int]=data["weights"]
    rank(weights)
    return weights


def rank(weights: list[int]) -> str:
    if (not isinstance(weights,list) or len(weights)!=6 or not any(weights)
            or any(type(w) is not int or abs(w)>10000000 for w in weights)):
        raise ValueError("bad route weights")
    return "\n".join(["local weights={"+",".join(map(str,weights))+"}",
                      "local function route(first,dist,charges)",
                      (ROOT/"client/builder_rank.lua").read_text(encoding="utf8"),"end"])


def module(weights: list[int]) -> str:
    land="local land={"+",".join("IMPROVEMENT_"+key+"=true" for key in LAND)+"}"
    return "\n".join([rank(weights),land,(ROOT/"client/duo_builder.lua").read_text(encoding="utf8")])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    _train(source(args.game),args.target)
