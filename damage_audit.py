"""逐条配对 AI 热座的近战指令、回执、预览输入与引擎实际伤害。"""
from collections import Counter
import csv
import json
from pathlib import Path

from client.combat_table import rolls
from rounding_probe import ROOT,_adjust,_delta

Key=tuple[int,int,int,int]


def possible(a: int,b: int,ap: int,bp: int,precise: bool) -> set[tuple[int,int]]:
    """CombatLog 保留超出当前生命的伤害，双方濒死时先裁决幸存者。"""
    diff=_delta(a,b,ap,bp,precise)
    return {_adjust(a,b,x,y) for x in rolls(-diff) for y in rolls(diff)}


def _attacks(lines: list[str]) -> dict[Key,tuple[int,...]]:
    records=[s.split("|") for s in lines if s.startswith(("PairTrial: PAIR5|","PairTrial: MeleeCheck|"))]
    attacks: dict[Key,tuple[int,...]]={}
    for i,r in enumerate(records):
        if r[0]!="PairTrial: PAIR5" or r[4:6]!=["sent","melee"]:
            continue
        if i<1 or i+2>=len(records):
            raise ValueError("missing melee receipt")
        pre,effect,after=records[i-1],records[i+1],records[i+2]
        if (any(row[0]!=r[0] or row[2:4]!=r[2:4] or int(row[1])!=int(r[1])+offset
                for row,offset in ((pre,-1),(effect,1),(after,2)))
                or pre[4]!="preview" or pre[5]!=r[6].split(",")[0]
                or effect[4]!="effect" or effect[5] not in {"damage","advanced","attacker_missing"}
                or after[4:]!=["observed","melee",r[6]]):
            raise ValueError("inconsistent action sequence")
        key=(int(r[2]),int(r[3]),int(pre[5]),int(pre[6]))
        if key in attacks:
            raise ValueError("duplicate melee action")
        matches: list[tuple[int,...]]=[]
        for j in range(i-2,-1,-1):
            row=records[j]
            if row[0]!="PairTrial: MeleeCheck":
                break
            if tuple(map(int,row[1:5]))==key:
                matches.append(tuple(map(int,row[5:9])))
        if len(matches)>1:
            raise ValueError("ambiguous melee input")
        attacks[key]=matches[0] if matches else ()
    if not attacks:
        raise ValueError("no melee attacks")
    return attacks


def audit(folder: Path) -> dict[str,object]:
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    attacks=_attacks(lines)
    results: dict[Key,tuple[int,int,int,int]]={}
    with (folder/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
        rows=csv.reader(stream,skipinitialspace=True)
        # These captures combine both object types and both IDs into colon-separated fields.
        if next(rows)[-2:]!=["AttackerDmg","DefenderDmg"]:
            raise ValueError("unknown combat table")
        for row in rows:
            if len(row)!=13:
                raise ValueError("unknown combat record")
            if row[3]!="1:1" or row[1:3] not in (["0","1"],["1","0"]):
                continue
            source,target=map(int,row[4].split(":"))
            key=(int(row[0]),int(row[1]),source,target)
            if key not in attacks:
                continue
            if key in results:
                raise ValueError("ambiguous combat record")
            ap,bp,left,right,taken,dealt=map(int,row[7:])
            results[key]=(ap+left,bp+right,taken,dealt)
    if results.keys()!=attacks.keys():
        raise ValueError("unmatched melee command")
    counts: Counter[str]=Counter()
    cases: list[dict[str,object]]=[]
    for key,inputs in attacks.items():
        ap,bp,taken,dealt=results[key]
        if not inputs:
            counts["missing_health"]+=1
            continue
        a,b,x,y=inputs
        if (ap,bp)!=(x,y):
            raise ValueError("combat power mismatch")
        counts["checked"]+=1
        fine=(taken,dealt) in possible(a,b,ap,bp,True)
        coarse=(taken,dealt) in possible(a,b,ap,bp,False)
        counts["precise"]+=fine
        counts["integer"]+=coarse
        counts["overkill"]+=taken>a or dealt>b
        if not fine or not coarse:
            cases.append(dict(key=key,inputs=inputs,damage=[taken,dealt],precise=fine,integer=coarse))
    return dict(sent=len(attacks),counts=dict(counts),differences=cases)


if __name__=="__main__":
    for version in (50,51):
        print(version,json.dumps(audit(ROOT/f"runs/local-{version}a/long")))
