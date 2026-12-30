"""只读核对第 23 回合双分支，检验工业城邦首都加成假设。"""
from contextlib import closing
import csv
import json
import os
from pathlib import Path
import sqlite3
import struct

from client.live_summary import _verify_save
from header_probe import _identifier
from saves import unpack

ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get("LOCALAPPDATA","."))/"Firaxis Games/Sid Meier's Civilization VI/Cache/DebugGameplay.sqlite"
NAME="MINOR_CIV_INDUSTRIAL_DISTRICT_PRODUCTION_FOR_CAPITAL_ETHIOPIA"
KIND="MODIFIER_PLAYER_CAPITAL_CITY_ADJUST_DISTRICT_PRODUCTION"
SOURCE="MINOR_CIV_INDUSTRIAL_SMALL_INFLUENCE_BONUS_DISTRICT_CAPITAL"


def _rule() -> int:
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        row,=db.execute("""
            SELECT m.SubjectRequirementSetId,child.ModifierType,d.CollectionType,d.EffectType,amount.Value
            FROM Leaders l JOIN LeaderTraits lt ON lt.LeaderType=l.InheritFrom
            JOIN TraitModifiers tm ON tm.TraitType=lt.TraitType
            JOIN Modifiers m ON tm.ModifierId=m.ModifierId
            JOIN ModifierArguments link ON link.ModifierId=m.ModifierId AND link.Name='ModifierId'
            JOIN Modifiers child ON child.ModifierId=link.Value
            JOIN DynamicModifiers d ON child.ModifierType=d.ModifierType
            JOIN ModifierArguments amount ON amount.ModifierId=child.ModifierId AND amount.Name='Amount'
            WHERE l.LeaderType='LEADER_MINOR_CIV_BRUSSELS' AND l.InheritFrom='LEADER_MINOR_CIV_INDUSTRIAL'
              AND tm.ModifierId=? AND child.ModifierId=? AND m.ModifierType='MODIFIER_ALL_PLAYERS_ATTACH_MODIFIER'
        """,(SOURCE,NAME))
        conditions=db.execute("""
            SELECT r.RequirementType,a.Name,a.Value FROM Requirements r
            JOIN RequirementSetRequirements s ON r.RequirementId=s.RequirementId
            LEFT JOIN RequirementArguments a ON r.RequirementId=a.RequirementId
            WHERE s.RequirementSetId=? ORDER BY r.RequirementType
        """,(row[0],)).fetchall()
        if row!=("PLAYER_HAS_SMALL_INFLUENCE",KIND,"COLLECTION_PLAYER_CAPITAL_CITY",
                 "EFFECT_ADJUST_CITY_PRODUCTION_DISTRICT","1") or conditions!=[
                ("REQUIREMENT_PLAYER_HAS_GIVEN_INFLUENCE_TOKENS","MinimumTokens","1"),
                ("REQUIREMENT_PLAYER_IS_AT_PEACE",None,None)]:
            raise ValueError("industrial bonus changed")
        return int(row[-1])


def instance(data: bytes) -> int:
    """区分指向修正的字符串和携带类型、Amount 的修正记录。未解码归属。"""
    name=NAME.encode("ascii")
    prefix=b"\x03"+struct.pack("<I",len(name))+name
    record=(prefix+struct.pack("<I",_identifier(KIND))+bytes(10)+struct.pack("<II",1,1)
            +b"a\x06\0\0\0Amount\x01\0\0\x001\x10\0\0\0ARGTYPE_IDENTITY")
    count=data.count(prefix)
    if data.count(record)!=count:
        raise ValueError("unsupported modifier record")
    return count


def credit(item: str,capital: bool,base: int,overflow: int,bonus: int) -> int:
    """当前两条分支的出锤假设。限定无其他修正变化的整数样本。"""
    if item not in {"UNIT_SLINGER","DISTRICT_CAMPUS"} or min(base,overflow,bonus)<0:
        raise ValueError("unsupported production case")
    return base+overflow+(bonus if capital and item=="DISTRICT_CAMPUS" else 0)


def _rows(path: Path) -> list[dict[str,str]]:
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream,skipinitialspace=True))


def audit() -> list[dict[str,int|str]]:
    bonus=_rule()
    results: list[dict[str,int|str]]=[]
    for version in (50,51):
        folder=ROOT/f"runs/local-{version}a/long"
        for turn in (20,21,23,24):
            blob=(folder/f"auto/AutoSave_{turn:04}.Civ6Save").read_bytes()
            _verify_save(blob,True)
            if instance(unpack(blob)[1])!=int(turn>=21):
                raise ValueError("unexpected industrial modifier history")
        log=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        events=[s.split("PAIR5|")[1].split("|") for s in log if s.startswith("PairTrial: PAIR5|")]
        deck,=[r[4] for r in events if r[1:4]==["23","0","deck"]]
        if deck!="GOVERNMENT_CHIEFDOM,POLICY_DISCIPLINE,POLICY_URBAN_PLANNING":
            raise ValueError("policies changed")
        queue=_rows(folder/"City_BuildQueue.csv")
        amount=0
        for city,name in (("65536","ADDIS_ABABA"),("131073","MEKELE")):
            snap,=[r for r in events if r[1:5]==["23","0","snapshot",city]]
            before,after=[r for r in queue if r["City"]=="LOC_CITY_NAME_"+name and r["Game Turn"] in ("23","24")]
            overflow=int(before["Overflow"].removesuffix(".0"))
            base=int(snap[-1])
            item=snap[-4]
            predicted=credit(item,city=="65536",base,overflow,bonus)
            if (item!=after["Current Item"] or float(after["Production Added"])!=predicted
                    or int(snap[-3])+predicted!=float(after["Current Production"])):
                raise ValueError("unexplained production difference")
            amount+=predicted-overflow
            if city=="65536":
                results.append(dict(version=version,item=item,base=base,overflow=overflow,
                                    predicted=predicted,actual=int(float(after["Production Added"]))))
        stats,=[r for r in _rows(folder/"Player_Stats.csv") if r["Game Turn"]=="24" and
                r["Player"]=="CIVILIZATION_ETHIOPIA"]
        if amount!=int(stats["Production"]):
            raise ValueError("production total mismatch")
        results[-1]["total"]=amount
    return results


if __name__=="__main__":
    print(json.dumps(audit(),indent=2))
