"""核对生产建筑对当前科文项目的直接增量与逐回合预测。"""
import hashlib
from pathlib import Path
import re
from xml.etree import ElementTree as ET

MONUMENT="BUILDING_MONUMENT"
LIBRARY="BUILDING_LIBRARY"
BONUS="MONUMENT_CULTURE_AT_FULL_LOYALTY"
GROUP="MONUMENT_FULL_LOYALTY_REQUIREMENTS"
LOYALTY="REQUIRES_FULL_LOYALTY"


def verify_tables(base: ET.Element,xp: ET.Element) -> None:
    for key,kind in [(MONUMENT,"YIELD_CULTURE"),(LIBRARY,"YIELD_SCIENCE")]:
        rows=base.findall(f"./Building_YieldChanges/Row[@BuildingType='{key}'][@YieldType='{kind}']")
        if len(rows)!=1 or rows[0].get("YieldChange")!="2":
            raise ValueError("unexpected direct building yield")
    changes=[r.findtext("Set/YieldChange") for r in xp.findall("./Building_YieldChanges/Update")
             if r.find(f"Where[@BuildingType='{MONUMENT}']") is not None]
    if changes!=["1"] or len(xp.findall(f"./BuildingModifiers/Row[@BuildingType='{MONUMENT}'][@ModifierId='{BONUS}']"))!=1:
        raise ValueError("unexpected monument adjustment")
    expected=[
        ("Modifiers","ModifierId",BONUS,{"ModifierType":"MODIFIER_SINGLE_CITY_ADJUST_YIELD_CHANGE",
                                       "SubjectRequirementSetId":GROUP}),
        ("RequirementSets","RequirementSetId",GROUP,{"RequirementSetType":"REQUIREMENTSET_TEST_ALL"}),
        ("RequirementSetRequirements","RequirementSetId",GROUP,{"RequirementId":LOYALTY}),
        ("Requirements","RequirementId",LOYALTY,{"RequirementType":"REQUIREMENT_CITY_HAS_FULL_LOYALTY"})]
    for table,field,key,attrs in expected:
        entries=[r for r in xp.findall(f"./{table}/Row") if r.findtext(field)==key]
        if len(entries)!=1 or any(entries[0].findtext(k)!=v for k,v in attrs.items()):
            raise ValueError("unexpected loyalty requirement")
    args=[(r.findtext("Name"),r.findtext("Value")) for r in xp.findall("./ModifierArguments/Row")
          if r.findtext("ModifierId")==BONUS]
    if len(args)!=2 or dict(args)!={"Amount":"1","YieldType":"YIELD_CULTURE"}:
        raise ValueError("unexpected loyalty bonus")


def verify(game: Path) -> None:
    science=game/"Base/Assets/Gameplay/Data/GreatPeople_Scientists.xml"
    if hashlib.sha256(science.read_bytes()).hexdigest()!="d46cc58d0fe9c81e2b14d48ff58c0a89d4ab02c493a2ffff761abc64704351b5":
        raise ValueError("unexpected scientist definitions")
    verify_tables(ET.parse(game/"Base/Assets/Gameplay/Data/Buildings.xml").getroot(),
                  ET.parse(game/"DLC/Expansion2/Data/Expansion1_Buildings.xml").getroot())


def eta(rate: int,need: int,events: list[tuple[int,int]]) -> int:
    """按建筑完工顺序逐段累加，产出从完工后下一轮起计算。"""
    if rate<=0 or need<=0 or any(delay<1 or extra<1 for delay,extra in events):
        raise ValueError("invalid yield schedule")
    elapsed=0
    for delay,extra in sorted(events):
        span=delay-elapsed
        if rate*span>=need:
            break
        need-=rate*span
        elapsed=delay
        rate+=extra
    return elapsed+(need+rate-1)//rate


def check(item: str,details: str,cities: int) -> None:
    check_plan(item,details,cities,hypatia=False)


def check_plan(item: str,details: str,cities: int,*,hypatia: bool) -> None:
    if item not in (MONUMENT,LIBRARY) or not re.fullmatch(
            r"study(?:,[1-9][0-9]{0,7}){6}(?:,[1-9][0-9]{0,7},[1-9][0-9]{0,7})*",details):
        raise ValueError("invalid building forecast")
    rate,need,delay,extra,before,after,*rest=map(int,details.split(",")[1:])
    active=list(zip(rest[::2],rest[1::2],strict=True))
    gains=((768 if hypatia else 512),) if item==LIBRARY else (256,512)
    if (len(active)>=cities or before<=after or any(g not in gains
            for _,g in [*active,(delay,extra)]) or eta(rate,need,active)!=before
            or eta(rate,need,[*active,(delay,extra)])!=after):
        raise ValueError("inconsistent building forecast")
