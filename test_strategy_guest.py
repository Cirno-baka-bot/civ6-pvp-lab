"""验收玩家过滤、科技成本选择、当前队列和生产资格。"""
import hashlib
from pathlib import Path
import shutil
import unittest
import zipfile
from xml.etree import ElementTree as ET

from client.check_duo import inspect
from client.duo_pack import _scripts
from test_volley_guest import _run_extra


def installed_filter(game: Path) -> str:
    """仅在本地验证时通过内存传入指定版过滤脚本。"""
    sources=[("Base/Assets/UI/TechAndCivicUnlockables.lua",
              "76441cd5bf961cc42e25f743dede08e97ecdfaf513372fb5a34d56a3ea36252a"),
             ("DLC/Expansion2/UI/Loaders/TechAndCivicUnlockables_Expansion2.lua",
              "f4ace5647545014e31691ac350522256759783933f4f2d15bc930eb80ee34b40")]
    parts: list[str]=[]
    for rel,digest in sources:
        data=(game/rel).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError("unexpected game filter")
        parts.append(data.decode("utf-8-sig").replace("local has_trait:table","local has_trait"))
    base=game/"Base/Assets/Gameplay/Data"
    unit=ET.parse(base/"Units.xml")
    civ=ET.parse(base/"Civilizations.xml")
    folder=game.parent.parent/"workshop/content/289070/3475004450"
    if (unit.find("./UnitReplaces/Row[@CivUniqueUnitType='UNIT_GREEK_HOPLITE'][@ReplacesUnitType='UNIT_SPEARMAN']") is None
            or civ.find("./CivilizationTraits/Row[@CivilizationType='CIVILIZATION_GREECE'][@TraitType='TRAIT_CIVILIZATION_UNIT_GREEK_HOPLITE']") is None
            or "UPDATE Units SET Combat=25 WHERE UnitType='UNIT_GREEK_HOPLITE'" not in
            (folder/"updataFourMonth.sql").read_text(encoding="utf-8-sig")):
        raise ValueError("replacement fixture invalid")
    return "\n".join(parts)


def verify_archive(game: Path,path: Path,nodes: list[str],edges: list[str]) -> str:
    native=installed_filter(game)
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("corrupted archive")
        body=z.read("PairTrial/PairTrial.lua").decode()
        if "function GetFilteredUnlockableItems" in body or "draw=" in body:
            raise ValueError("unexpected game source or fallback policy")
        return _run_extra(body,z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "strategy","test_campaign.lua",native)


@unittest.skipUnless(shutil.which("texlua"),"requires texlua")
class StrategyGuest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        edges=sorted(["TECH_ARCHERY>TECH_ANIMAL_HUSBANDRY","TECH_BRONZE_WORKING>TECH_MINING",
                      "TECH_IRON_WORKING>TECH_BRONZE_WORKING","CIVIC_CRAFTSMANSHIP>CIVIC_CODE_OF_LAWS"])
        nodes=sorted({s for edge in edges for s in edge.split(">")}|{"TECH_POTTERY"})
        body,change=_scripts({},{},edges,841729,381629,10,list(range(24)),[0.0]*14+[1.0],
                             expansion=True,cards=[1.0]*7,campaign=[1]*5,strategy=([1.0]*10,[]))
        cls.log=_run_extra(body,change,nodes,edges,"strategy","test_campaign.lua")

    def test_should_separate_automatic_research_and_unit_unlocks(self) -> None:
        audit=inspect(self.log.splitlines(),10)
        self.assertEqual(audit.requests["tech"],8)
        self.assertEqual(audit.requests["civic"],2)
        self.assertIn("|3|0|sent|build|11,UNIT_ARCHER",self.log)
        self.assertIn("|5|1|sent|build|12,UNIT_ARCHER",self.log)
        self.assertIn("|5|1|sent|build|17,UNIT_SETTLER",self.log)
        self.assertNotIn(",UNIT_SWORDSMAN",self.log)
        self.assertIn("|1|1|intent|",self.log)
        self.assertEqual(self.log.count("|research|"),20)

    def test_should_reject_wrong_intent_or_queue(self) -> None:
        for old,new in [("|TECH_ARCHERY|2|75|","|TECH_ARCHERY|2|1|"),
                        ("|research|TECH_POTTERY|","|research|TECH_MINING|"),
                        ("|intent|","|shot|"),("|on","|off"),
                        ("|research|-|-|","|research|TECH_MINING|-|")]:
            self.assertIn(old,self.log)
            with self.subTest(old=old),self.assertRaises(ValueError):
                inspect(self.log.replace(old,new,1).splitlines(),10)
