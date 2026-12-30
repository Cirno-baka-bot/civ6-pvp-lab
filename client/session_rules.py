"""固定 XP2 与六个工坊目录的清单身份，防止训练时用错规则。"""
from pathlib import Path
from xml.etree import ElementTree as ET

from code_probe import MOD_DIGESTS,verify_inputs

XP2="4873eb62-8ccc-4574-b784-dda455e74e68"
PAIR="e27e0379-b5ba-4460-9f54-765b00cab155"
IDS={
    "3344571433":"e1111dd3-3e59-4c42-8cbb-fb03c10aab39",
    "3475004450":"58f3abf8-8074-44d9-bae2-bd1bab701843",
    "3475173328":"3cfbc742-30f5-480f-a938-e7b71f160d4e",
    "2673025199":"5ae72daa-fffe-4c91-b76e-fbe5777946ff",
    "3804214074":"00000000-2514-424e-bc67-95b3a5e3e208",
    "3259466135":"cd46543f-c104-4203-9246-d5714386a4e0",
}


def check_manifest(file: Path,expected: str) -> None:
    root=ET.parse(file).getroot()
    if root.tag!="Mod" or root.get("id","").lower()!=expected:
        raise ValueError(f"wrong mod identity in {file.name}")


def verify(game: Path) -> None:
    verify_inputs(game)
    if IDS.keys()!=MOD_DIGESTS.keys() or len(set(IDS.values())|{XP2,PAIR})!=8:
        raise ValueError("inconsistent mod list")
    check_manifest(game/"DLC/Expansion2/Expansion2.modinfo",XP2)
    check_manifest(Path(__file__).with_name("PairTrial.modinfo"),PAIR)
    folder=game.parent.parent/"workshop/content/289070"
    for key,uid in IDS.items():
        files=list((folder/key).rglob("*.modinfo"))
        if len(files)!=1:
            raise ValueError(f"ambiguous manifest for {key}")
        check_manifest(files[0],uid)


def module() -> str:
    mods=",".join(f'["{uid}"]="{key}"' for key,uid in IDS.items())
    script=Path(__file__).with_name("duo_rules.lua").read_text(encoding="utf8")
    return f'local requiredMods={{{mods}}}\nlocal xp2,pair="{XP2}","{PAIR}"\n'+script
