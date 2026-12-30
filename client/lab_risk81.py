"""用本席单位的前后血量学习同格受损风险。只读已结束的热座实验。"""
from collections import Counter
import csv
import hashlib
from itertools import groupby
import json
from pathlib import Path
from typing import NamedTuple

from client.lab_branch94 import CLIENT, _once
from client.lab_finance80 import _package as _base
from client.lab_housing78 import _LOGS, _NEW
from client.live_summary import _verify_modding, _verify_save
from code_probe import verify_inputs
from saves import unpack
from state_probe import _catalog, _parse

_TRAIN=("55a","61c","62a","66b","68d","69a","70c","71a")
_HASH=_LOGS|_NEW|{"80a":"9fdbb90553a3427f3aa718b0bff941febbab7aac04f6e8fde999c328ea94ed3f"}
_CONTROL=CLIENT.parent/"runs/local-80a/long"
type _Row=tuple[int,int,int,int,int]


class _Exposure(NamedTuple):
    turn: int
    seat: int
    unit: int
    plot: int
    age: int
    loss: int


def _history(rows: list[_Row]) -> list[_Exposure]:
    """一手内同时打标签。下一手才能看到本手损伤，两个席位分开。"""
    last: dict[tuple[int,int],int]={}
    out: list[_Exposure]=[]
    for t,hand in groupby(sorted(rows),key=lambda row:row[0]):
        hit: set[tuple[int,int]]=set()
        for _,s,u,p,d in hand:
            if s not in (0,1) or not 0<=p<1600 or not -100<=d<=100:
                raise ValueError("invalid own unit observation")
            prior=last.get((s,p))
            out.append(_Exposure(t,s,u,p,0 if prior is None else t-prior,d))
            if d>0:
                hit.add((s,p))
        for key in hit:
            last[key]=t
    return out


def _first_strikes(folder: Path) -> Counter[tuple[int,int]]:
    """赛后还原后手开手血量。只用后手作为受击者的编号和伤害，不取敌方位置。"""
    result: Counter[tuple[int,int]]=Counter()
    with (folder/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
        rows=csv.reader(stream,skipinitialspace=True)
        next(rows)
        for row in rows:
            if len(row)!=13 or row[3] not in ("1:1","1:3","3:1"):
                raise ValueError("unsupported combat record")
            if row[1:3]==["0","1"] and row[3] in ("1:1","3:1"):
                _,victim=row[4].split(":")
                if int(row[-1])<0:
                    raise ValueError("negative damage")
                result[int(row[0]),int(victim)]+=int(row[-1])
    return result


def _delta(strikes: Counter[tuple[int,int]],turn: int,seat: int,uid: int,
           before: int,after: int) -> int | None:
    if seat==1:
        before+=strikes[turn,uid]
        after+=strikes[turn+1,uid]
    if not (0<=before<100 and 0<=after<100):
        return None
    return after-before


def _load(game: Path,name: str) -> tuple[list[_Exposure],dict[str,int]]:
    folder=CLIENT.parent/f"runs/local-{name}/long"
    raw=(folder/"Lua.log").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=_HASH[name]:
        raise ValueError("changed source run")
    _verify_modding((folder/"Modding.log").read_text(encoding="utf8",errors="replace"))
    catalog=_catalog(game)
    strikes=_first_strikes(folder)
    attacks: set[tuple[int,int,int]]=set()
    targets: dict[tuple[int,int,int],int]={}
    lines=raw.decode("utf8",errors="replace").splitlines()
    hands={(int(r[2]),int(r[3])) for line in lines if line.startswith("PairTrial: PAIR5|")
           for r in [line.split("|")] if r[4]=="begin"}
    for line in lines:
        if not line.startswith("PairTrial: PAIR5|") or "|observed|" not in line:
            continue
        _,_,t,s,_,action,key=line.split("|")
        if action in ("move","skip"):
            uid,_,_,x,y=map(int,key.split(","))
            if not 0<=x<40 or not 0<=y<40:
                raise ValueError("invalid destination")
            targets[int(t),int(s),uid]=x+40*y
        elif action in ("assault","melee","shell","ranged"):
            attacks.add((int(t),int(s),int(key.split(",")[0])))
    previous=None
    first=0
    turn=0
    rows: list[_Row]=[]
    rejected: Counter[str]=Counter()
    for path in sorted((folder/"auto").glob("AutoSave_*.Civ6Save")):
        n=int(path.stem.split("_")[-1])
        if not first:
            first=n
        data=path.read_bytes()
        _verify_save(data,True)
        current=_parse(unpack(data)[1],catalog,side=40)
        if previous is not None:
            if turn+1!=n:
                raise ValueError("discontinuous turn history")
            for (s,u),old in previous.units.items():
                if s not in (0,1) or (turn,s,u) not in targets:
                    continue
                dest=targets[turn,s,u]
                new=current.units.get((s,u))
                if new is None or new.plot!=dest or old.kind!=new.kind:
                    rejected["changed_or_absent"]+=1
                    continue
                if (turn,s,u) in attacks or (s==1 and (turn+1,s) not in hands):
                    rejected["attacked_or_incomplete"]+=1
                    continue
                loss=_delta(strikes,turn,s,u,old.damage,new.damage)
                if loss is None:
                    rejected["absent_at_handoff"]+=1
                    continue
                rows.append((turn,s,u,dest,loss))
        turn,previous=n,current
    if not rows or (name in _TRAIN and first<143 and turn>130):
        raise ValueError("empty or overlapping history")
    return _history(rows),dict(first=first,until=turn-1,usable=len(rows),**rejected)


def _bucket(age: int) -> int:
    if age<0:
        raise ValueError("future information")
    return 1 if age==1 else 2 if 2<=age<=4 else 3 if 5<=age<=8 else 0


def _rates(rows: list[_Exposure]) -> list[tuple[int,int,float]]:
    samples=Counter(_bucket(r.age) for r in rows)
    hits=Counter(_bucket(r.age) for r in rows if r.loss>0)
    if not samples[0]:
        raise ValueError("missing control")
    base=(hits[0]+1)/(samples[0]+2)
    return [(samples[i],hits[i],(hits[i]+1)/(samples[i]+2) if samples[i] else base) for i in range(4)]


def _fit(groups: dict[str,list[_Exposure]]) -> dict[str,object]:
    """按片段轮流留出，用平方误差检验风险档，未改善的档不介入。"""
    if len(groups)<2:
        raise ValueError("need separate runs")
    rows=[r for group in groups.values() for r in group]
    rates=_rates(rows)
    gains=[0.0]*4
    for name,test in groups.items():
        train=[r for k,v in groups.items() if name!=k for r in v]
        p=_rates(train)
        base=(sum(r.loss>0 for r in train)+1)/(len(train)+2)
        for r in test:
            i=_bucket(r.age)
            hit=int(r.loss>0)
            gains[i]+=(hit-base)**2-(hit-p[i][2])**2
    flags=[i for i in (1,2,3) if gains[i]>0 and rates[i][2]>rates[0][2]]
    return dict(rates=rates,gains=gains,avoid=flags)


def _train(game: Path) -> dict[str,object]:
    verify_inputs(game)
    pairs={name:_load(game,name) for name in _TRAIN}
    groups={k:rows for k,(rows,_) in pairs.items()}
    model=_fit(groups)
    return dict(training={k:info for k,(_,info) in pairs.items()},model=model)


def _script(source: bytes,report: bytes) -> bytes:
    if (hashlib.sha256(source).hexdigest()!="ad99f77ea224421819cf9f4f6fa229f0b38b75c502ba6090f090b848bf45e7d2"
            or hashlib.sha256(report).hexdigest()!="47b3526eb8e51c69b03a7c705523e3026ccb590ee3571777c91f056fe674ee92"):
        raise ValueError("changed movement model or controller")
    selected=json.loads(report)["model"]["avoid"]
    flags=",".join("true" if k in selected else "false" for k in (1,2,3))
    body=source.partition(b"\n")[2]
    marker=b"local scout,allowed,openLand=(function()"
    module=b"local route81=(function()\nlocal warning={"+flags.encode()+b"}\n"
    body=_once(body,marker,module+(CLIENT/"lab_risk81.lua").read_bytes()+b"\nend)()\n"+marker)
    for field,flag in (('Players[trial.seat],"begin"',"true"),('p,"end"',"false")):
        point=f"    finance80.sample({field})".encode()
        body=_once(body,point,point+b"\n    route81.sample("+flag.encode()+b")")
    point=b"    local best=nil\n    if not hold and row.Domain"
    body=_once(body,point,b"    local options81={}\n"+point)
    point=b"                    if not best or score>best.score or (not exploreWeights and score==best.score and seen<best.seen) then"
    body=_once(body,point,b"                    local better=not best or score>best.score or (not exploreWeights and score==best.score and seen<best.seen)\n                    do")
    body=_once(body,b'                        best={kind="move",op=UnitOperationTypes.MOVE_TO,params=params,x=x,y=y,id=id,',
               b'                        local option={kind="move",op=UnitOperationTypes.MOVE_TO,params=params,x=x,y=y,id=id,')
    point=b"direction=d,seen=seen,score=score,explore=inputs,border=border~=nil,team=team~=nil}"
    body=_once(body,point,point+b"\n                        options81[#options81+1]=option\n                        if better then best=option end")
    point=b"    end\n    if best then\n        if exploreWeights then"
    body=_once(body,point,b"        best=route81.choose(u,row,border,team,options81,best)\n"+point)
    return f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body


def _package(game: Path) -> dict[str,bytes]:
    files=_base(game)
    files["PairTrial.lua"]=_script(files["PairTrial.lua"],(CLIENT.parent/"runs/risk-handoff-81.json").read_bytes())
    return files


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_train(parser.parse_args().game),indent=2))
