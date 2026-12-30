"""只以地球与欧洲两张本机图训练开拓者短程路径。"""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from client.train_explore import TRAIN,ROOT,inputs
from code_probe import DLL_SHA256,MOD_DIGESTS,verify_inputs
from settler_fit import CAPS,Ground,fit


def sources(game: Path) -> dict[str,str]:
    verify_inputs(game)
    base=game/"Base/Assets/Gameplay/Data"
    unit=ET.parse(base/"Units.xml").find("./Units/Row[@UnitType='UNIT_SETTLER']")
    spacing=ET.parse(base/"GlobalParameters.xml").find(".//Replace[@Name='CITY_MIN_RANGE']")
    if (spacing is None or spacing.get("Value")!="3" or unit is None
            or tuple(unit.get(n) for n in ("BaseSightRange","Domain","FoundCity"))!=("3","DOMAIN_LAND","true")):
        raise ValueError("unknown city spacing or settler")
    return {name:hashlib.sha256((root/name).read_bytes()).hexdigest()
            for root,names in [(game,TRAIN),(ROOT,("client/train_settler.py","client/train_explore.py",
            "explore_fit.py","settler_fit.py","client/settler_rank.lua"))] for name in names}


def module(weights: list[int]) -> str:
    if (not isinstance(weights,list) or len(weights)!=len(CAPS) or not any(weights)
            or any(type(x) is not int or abs(x)>512 for x in weights)):
        raise ValueError("invalid route model")
    return "local settleWeights={"+",".join(map(str,weights))+"}\n"+"""
local function rank(rows)
    local best,value=nil,nil
    for _,row in ipairs(rows) do
        local score=0
        for i,w in ipairs(settleWeights) do score=score+w*row.factors[i] end
        if not best or score>value then best,value=row,score end
    end
    return best,value
end
return {select=rank}
"""


def load(game: Path,model: Path) -> list[int]:
    data=json.loads(model.read_bytes())
    if (data.get("scope")!="settler-land-distance" or data.get("sources")!=sources(game)
            or data.get("dll")!=DLL_SHA256 or data.get("mods")!=MOD_DIGESTS or data.get("games")!=0):
        raise ValueError("settler inputs changed")
    weights: list[int]=data["weights"]
    module(weights)
    return weights


def run(game: Path,out: Path) -> None:
    if out.exists() or out.resolve().parent!=(ROOT/"runs").resolve() or out.suffix!=".json":
        raise ValueError("expected new runs/*.json")
    digests=sources(game)
    data=fit([Ground(*parts) for parts in inputs(game,TRAIN).values()])
    module(data["weights"])
    if sources(game)!=digests:
        raise ValueError("changed during training")
    print(data)
    data.update(scope="settler-land-distance",sources=digests,dll=DLL_SHA256,mods=MOD_DIGESTS)
    with out.open("x",encoding="utf8") as f:
        json.dump(data,f,indent=2)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    run(args.game,args.out)
