"""核对本机规则与升级菜单后训练局部价值表。"""
import argparse
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from client.train_veteran import ROOT,sha
from client.duel_pack import verify
from upgrade_fit import evaluate,fit

PANEL="Base/Assets/UI/Panels/UnitPanel.lua"
RESOURCE="DLC/Expansion2/UI/Replacements/UnitPanel_Expansion2.lua"
FILES={
    PANEL:"6d029bfa8f7119c18ee88956ef775f7d05a57aae9d2ffe3be60c256c7a8d5b6e",
    RESOURCE:"c4e930f6bffead7b5c1c92658fe89c8daae162c41e489be6a64bb2636212a81d",
    "Base/Assets/Gameplay/Data/UnitCommands.xml":"86bef51e6370211443672bb3971cbdc85ad5db4739eaae9072e49965197c3461",
    "Base/Assets/Gameplay/Data/Units.xml":"f7d9d5e7658c6024e131722d957ad13b9665b34a7ffdb374b095a502bc3a6ebe",
    "DLC/Expansion2/Data/Expansion2_Units.xml":"39f393fb547e734efd2d794c8a45c779902398a77d39ac720c343bf7f4ecd760",
}
SQL="74a8ade9fcc99fd0e35c6b4de3ca7ebb185fec27f5a9334f4bc6d6701c259986"


def inputs(game: Path) -> dict[str,str]:
    verify(game)
    folder=game.parent.parent/"workshop/content/289070/3475004450"
    sql=folder/"civs_sql.sql"
    for key,value in FILES.items():
        if sha(game/key)!=value:
            raise ValueError("changed game input "+key)
    manifest=ET.parse(folder/"PVP_balanced_mod.modinfo")
    if (sha(sql)!=SQL or not any(node.text=="civs_sql.sql" for node in
            manifest.findall("./InGameActions/UpdateDatabase/File"))):
        raise ValueError("cannot confirm swordsman balance")
    base=game/"Base/Assets/Gameplay/Data"
    units=ET.parse(base/"Units.xml")
    for source,target,tech in (("SLINGER","ARCHER","ARCHERY"),("WARRIOR","SWORDSMAN","IRON_WORKING")):
        link=units.find(f"./UnitUpgrades/Row[@Unit='UNIT_{source}'][@UpgradeUnit='UNIT_{target}']")
        upgrade=units.find(f"./Units/Row[@UnitType='UNIT_{target}'][@PrereqTech='TECH_{tech}']")
        if link is None or upgrade is None:
            raise ValueError("unexpected upgrade path")
    cmd=ET.parse(base/"UnitCommands.xml").find("./UnitCommands/Row[@CommandType='UNITCOMMAND_UPGRADE']")
    if cmd is None or cmd.get("InterfaceMode"):
        raise ValueError("upgrade requires a different interface")
    return {**FILES,"civs_sql.sql":SQL,**{name:sha(ROOT/name) for name in (
        "client/train_upgrade.py","upgrade_fit.py","code_probe.py","strike_fit.py")}}


def run(game: Path,target: Path) -> None:
    if target.exists() or target.resolve().parent!=(ROOT/"runs").resolve() or target.suffix!=".json":
        raise ValueError("new runs/*.json required")
    sources=inputs(game)
    w=fit()
    tests=[evaluate(w,seed,16384,rate) for seed,rate in ((4200000,25),(4300000,75))]
    stress=evaluate(w,4400000,8192,0)
    if inputs(game)!=sources:
        raise ValueError("training inputs changed")
    result=dict(scope="opening-upgrade-hp",games=0,sources=sources,training=81920,weights=w,
                tests=tests,adjacent=stress,passed=all(t["passed"] for t in tests))
    with target.open("x",encoding="utf8") as out:
        json.dump(result,out,indent=2)
    print(sha(target),w,tests,stress)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    run(args.game,args.target)
