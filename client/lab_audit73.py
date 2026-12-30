"""只读复验选城、军营出生和步兵临行前的近战检查。"""
import hashlib
import json
from pathlib import Path

from client.lab_audit70 import _audit70
from client.lab_audit71 import _intervals
from client.lab_audit72 import CONTROL, _track
from client.lab_buy73 import _before73, _buy73, _certain73, _second73, _weights
from saves import unpack
from state_probe import _State, _catalog, _parse

FRONT=CONTROL.parents[1]/"local-73a/long"
EARLY=CONTROL.parents[1]/"local-73b/long"
FOLLOW=CONTROL.parents[1]/"local-73c/long"
CERTAIN=CONTROL.parents[1]/"local-73d/long"


def _decision(lines: list[str]) -> tuple[dict[int,int],dict[str,int]]:
    raw=(CONTROL.parents[1]/"local-72b/long/gold.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!="ebe6e804dca91e929f4ee398f1f54737db2e3db7e314e07400dde8ce8ef397b3":
        raise ValueError("unexpected city reference")
    cities=json.loads(raw)["cities"]
    weights=_weights()
    scores: dict[int,int]={}
    known: dict[int,tuple[int,int]]={}
    records=[s.split("|") for s in lines if s.startswith(("PairTrial: Contact73|","PairTrial: Buy72|","PairTrial: PAIR5|"))]
    if (len(records)<13 or records[4][1:5]!=["5","201","0","research"]
            or sum(r[0]!="PairTrial: PAIR5" for r in records)!=8):
        raise ValueError("unexpected purchase count")
    for r in records[5:11]:
        if r[:3]!=["PairTrial: Contact73","201","0"] or len(r)!=9 or r[3] not in cities:
            raise ValueError("incomplete city evidence")
        city,x,y,score=map(int,r[3:7])
        if city in scores or [x,y]!=cities[r[3]][:2]:
            raise ValueError("wrong city")
        counts=[0]*5
        seen: set[int]=set()
        for item in r[8].split(";") if r[8] else []:
            uid,a,b,d=map(int,item.split(","))
            if (uid in seen or not 1<=d<=5 or not (0<=a<40 and 0<=b<40)
                    or known.setdefault(uid,(a,b))!=(a,b)):
                raise ValueError("invalid target evidence")
            counts[d-1]+=1
            seen.add(uid)
        if (counts!=list(map(int,r[7].split(",")))
                or score!=sum(n*w for n,w in zip(counts,weights,strict=True))):
            raise ValueError("wrong city score")
        scores[city]=score
    winner=str(max(scores,key=lambda i:(scores[i],-i)))
    head=str(cities[winner][3])
    sent,after=records[11:13]
    if (not scores[int(winner)] or sent!=["PairTrial: Buy72","sent","201","0",winner,"UNIT_INFANTRY",
            "4121","800","RESOURCE_NITER","50","10","40",head] or len(after)!=13
            or after[:8]!=["PairTrial: Buy72","observed","201","0",winner,"UNIT_INFANTRY","3321","45"]
            or after[-1]!=head):
        raise ValueError("purchase does not match the winning city")
    unit,x,y,moves=map(int,after[8:12])
    return scores,dict(city=int(winner),unit=unit,x=x,y=y,moves=moves,paid=800,shown_niter=10,
                       spent_niter=5,reserved=40)


def _before(lines: list[str]) -> list[list[int]]:
    rows=[s.split("|") for s in lines if s.startswith(("PairTrial: Before73|","PairTrial: PAIR5|"))]
    changes: list[list[int]]=[]
    for i,r in enumerate(rows):
        if r[0]!="PairTrial: Before73":
            continue
        turn,seat,uid,x,y,a,b,c,d,enemy,kill,loss=map(int,r[1:])
        if (i+4>=len(rows) or seat!=0 or (a,b)==(c,d) or not 0<=loss<=kill<=2**32):
            raise ValueError("invalid advance alternative")
        preview,order,effect,receipt=rows[i+1:i+5]
        pos=",".join(map(str,(uid,x,y,c,d)))
        if (preview[2:7]!=[str(turn),"0","preview",str(uid),str(enemy)]
                or list(map(int,preview[8:]))!=[d*40+c,kill,loss]
                or order[2:7]!=[str(turn),"0","sent","melee",pos]
                or effect[2:5]!=[str(turn),"0","effect"]
                or receipt[2:]!=[str(turn),"0","observed","melee",pos]):
            raise ValueError("unbound attack alternative")
        changes.append(list(map(int,r[1:])))
    return changes


def _passed(lines: list[str]) -> list[list[int]]:
    rows=[s.split("|") for s in lines if s.startswith(("PairTrial: Pass73|","PairTrial: PAIR5|"))]
    result: list[list[int]]=[]
    for i,r in enumerate(rows):
        if r[0]!="PairTrial: Pass73":
            continue
        turn,seat,uid,x,y,a,b,c,d,enemy,kill,loss=map(int,r[1:])
        if (seat!=0 or not 0<=loss<=kill<2**32 or i+3>=len(rows) or (a,b)==(c,d)):
            raise ValueError("invalid pass")
        plan,order,receipt=rows[i+1:i+4]
        pos=",".join(map(str,(uid,x,y,a,b)))
        if (plan[2:5]!=[str(turn),"0","advance"]
                or order[2:7]!=[str(turn),"0","sent","move",pos]
                or receipt[2:]!=[str(turn),"0","observed","move",pos]):
            raise ValueError("unbound move after declining attack")
        result.append(list(map(int,r[1:])))
    if not result or result[0]!=[203,0,5439494,12,18,11,17,13,18,8781861,3221225472,0]:
        raise ValueError("wrong first alternative")
    return result


def _events(lines: list[str]) -> list[str]:
    return [s for s in lines if s.startswith("PairTrial: PAIR5|")][1:]


def _read(folder: Path) -> list[str]:
    return (folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()


def _audit73(game: Path,folder: Path) -> dict[str,object]:
    build={FRONT:_buy73,EARLY:_before73,FOLLOW:_second73,CERTAIN:_certain73}[folder.resolve()]
    result=_audit70(game,folder,build(game)["PairTrial.lua"])
    lines=_read(folder)
    scores,debit=_decision(lines)
    result["scores"]=scores
    result["before"]=_before(lines)
    result["intervals"]=_intervals(lines)
    catalog=_catalog(game)
    def checkpoint(t: int) -> _State:
        src=folder/f"auto/AutoSave_{t:04d}.Civ6Save"
        return _parse(unpack(src.read_bytes())[1],catalog,side=40)
    hand=checkpoint(202)
    plot=40*debit["y"]+debit["x"]
    soldier=(0,debit["unit"])
    if (soldier in checkpoint(201).units or hand.units[soldier].kind!="UNIT_INFANTRY"
            or hand.units[soldier].plot!=plot or hand.tiles[plot].owner!=0
            or hand.districts[plot].kind!="DISTRICT_ENCAMPMENT" or not hand.districts[plot].complete):
        raise ValueError("unexpected infantry spawn")
    result["purchase"]=debit
    events=_events(lines)
    if build!=_buy73:
        original=_read(FRONT)
        if (_decision(original)!=(scores,debit) or _events(original)[:135]!=events[:135]
                or _events(original)[135]!="PairTrial: PAIR5|137|202|0|advance|5439494,690,690,1"
                or events[135]!="PairTrial: PAIR5|137|202|0|preview|5439494|9633833|732|732|4294967296|0"
                or result["before"][:1]!=[[202,0,5439494,11,18,10,17,12,18,9633833,4294967296,0]]):
            raise ValueError("different opening")
    if build==_before73:
        if result["stop"]!=["202","1","refuse","ranged_bounds"] or result["pending"] is not None:
            raise ValueError("unexpected interruption")
        return result
    if build in (_second73,_certain73) and (_events(_read(EARLY))[:179]!=events[:179]
            or events[179]!="PairTrial: PAIR5|181|202|1|shot|8781861|5439494|75|-13|0|1|1|single"):
        raise ValueError("changed before second shot")
    if build==_certain73:
        if events[:282]!=_events(_read(FOLLOW))[:282]:
            raise ValueError("changed before second infantry attack")
        result["passed"]=_passed(lines)
    result["roster"]={t:soldier in checkpoint(t).units for t in range(203,212)}
    return _track(folder,result,lines,debit)
