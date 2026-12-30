"""核对本机基础区域与 Mod，计算虚拟机训练区域选址。"""
import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from client import vm_check
from client.train_volley import _train
from code_probe import DLL_SHA256,MOD_DIGESTS,verify_inputs

ROOT=vm_check.ROOT


def source(game: Path) -> bytes:
    verify_inputs(game)
    path=game/"Base/Assets/Gameplay/Data/Districts.xml"
    campus=ET.parse(path).find("./Districts/Row[@DistrictType='DISTRICT_CAMPUS']")
    if campus is None or (campus.get("PrereqTech"),campus.get("Cost"),campus.get("RequiresPlacement"),
                          campus.get("CostProgressionParam1"))!=("TECH_WRITING","54","true","40"):
        raise ValueError("base district data changed")
    finish="""
model=train_districts()
model["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""
    return "\n".join([vm_check._SETUP,"district_xml="+repr(hashlib.sha256(path.read_bytes()).hexdigest()),
                      (ROOT/"district_fit.py").read_text(encoding="utf8"),finish]).encode()


def rank(weights: list[int]) -> str:
    if (not isinstance(weights,list) or len(weights)!=6 or not any(weights)
            or any(type(w) is not int or abs(w)>1000000000 for w in weights)):
        raise ValueError("invalid district weights")
    return "\n".join(["local weights={"+",".join(map(str,weights))+"}",
                      (ROOT/"client/district_rank.lua").read_text(encoding="utf8")])


def verified(game: Path,path: Path) -> list[int]:
    data=json.loads(path.read_text(encoding="utf8"))
    if (data.get("scope")!="district-site-conflicts" or data.get("dll")!=DLL_SHA256
            or data.get("mods")!=MOD_DIGESTS or data.get("source_sha256")!=hashlib.sha256(source(game)).hexdigest()):
        raise ValueError("district training inputs changed")
    weights: list[int]=data["weights"]
    rank(weights)
    return weights


def module(weights: list[int]) -> str:
    return rank(weights)+"\n"+(ROOT/"client/duo_district.lua").read_text(encoding="utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    _train(source(args.game),args.target)
