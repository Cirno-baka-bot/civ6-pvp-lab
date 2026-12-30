"""低优先级离线接战训练。只读取规则与本项目代码。"""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from client.vm_check import ROOT
from code_probe import DLL_SHA256,MOD_DIGESTS,verify_inputs
from contact_fit import WIDTH,fit


def sources(game: Path) -> dict[str,str]:
    verify_inputs(game)
    units=game/"Base/Assets/Gameplay/Data/Units.xml"
    row=ET.parse(units).find("./Units/Row[@UnitType='UNIT_WARRIOR']")
    if row is None or tuple(row.get(k) for k in ("Combat","BaseMoves","Domain","FormationClass"))!=(
            "20","2","DOMAIN_LAND","FORMATION_CLASS_LAND_COMBAT"):
        raise ValueError("changed warrior")
    paths=["client/train_contact.py","client/contact_rank.lua","client/strike.lua","client/support_rank.lua",
           "client/combat_table.py","client/train_support.py","contact_fit.py","strike_fit.py","code_probe.py"]
    return {key:hashlib.sha256((ROOT/key).read_bytes()).hexdigest() for key in paths}


def module(weights: list[int]) -> str:
    if (not isinstance(weights,list) or len(weights)!=WIDTH or not any(weights)
            or any(type(w) is not int or abs(w)>2048 for w in weights)):
        raise ValueError("invalid contact weights")
    return ("local contactWeights={"+",".join(map(str,weights))+"}\n"+
            (ROOT/"client/contact_rank.lua").read_text(encoding="utf8"))


def load_weights(game: Path,path: Path) -> list[int]:
    data=json.loads(path.read_text(encoding="utf8"))
    if (data.get("scope")!="warrior-first-casualty" or data.get("games")!=0
            or data.get("dll")!=DLL_SHA256 or data.get("mods")!=MOD_DIGESTS
            or data.get("sources")!=sources(game) or data.get("epochs")!=32 or data.get("batch")!=160):
        raise ValueError("unknown contact inputs")
    weights: list[int]=data["weights"]
    module(weights)
    return weights


def run(game: Path,target: Path) -> None:
    _train(game,target,32,160)


def _train(game: Path,target: Path,epochs: int,batch: int) -> None:
    if target.exists() or target.resolve().parent!=(ROOT/"runs").resolve() or target.suffix!=".json":
        raise ValueError("new runs/*.json required")
    files=sources(game)
    model=fit(epochs,batch)
    module(model["weights"])
    if files!=sources(game):
        raise ValueError("inputs changed")
    model.update(scope="warrior-first-casualty",sources=files,dll=DLL_SHA256,mods=MOD_DIGESTS)
    with target.open("x",encoding="utf8") as out:
        json.dump(model,out,indent=2)
    print(model["weights"],model["local_bouts"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    parser.add_argument("--formation",action="store_true",help="复训 64 轮阵形候选")
    args=parser.parse_args()
    if args.formation:
        _train(args.game,args.target,64,512)
    else:
        run(args.game,args.target)
