"""复核第 142 回合两个续局，检查受损时间、集结选择、射击与城防。"""
import csv
import hashlib
import json
from pathlib import Path
from typing import NamedTuple

from client.lab_audit117 import _audit_branch
from client.lab_audit71 import _intervals
from client.lab_branch82 import CLIENT, PREVIOUS, SAVE_SHA, SOURCE, _build, _paired, _past
from client.lab_finance80 import _damage
from explore_fit import adjacent
from saves import unpack
from state_probe import _catalog, _parse


class _Option(NamedTuple):
    turn: int
    seat: int
    uid: int
    kind: str
    origin: int
    first: int
    goal: int
    arrival: int
    home: int
    age: int
    blocked: int


def _menus(lines: list[str],prior: list[str],enabled: bool) -> list[_Option]:
    history: dict[tuple[int,int],int]={}
    options: list[_Option]=[]
    seen: set[_Option]=set()
    active: tuple[int,int] | None=None
    for i,line in enumerate(prior+lines):
        if line.startswith("PairTrial: PAIR5|"):
            r=line.split("|")
            if r[4]=="begin":
                active=int(r[2]),int(r[3])
            if r[4]=="end_requested":
                active=None
        if line.startswith("PairTrial: Loss81|"):
            t,s,_,p,before,after=map(int,line.split("|")[1:])
            if active!=(t,s) or s not in (0,1) or not 0<=before<after<=100 or not 0<=p<1600:
                raise ValueError("unverified loss")
            history[s,p]=t-1
        if i<len(prior) or not line.startswith("PairTrial: March82|"):
            continue
        _,t0,s0,u,kind,origin,first,goal,eta,home,age,blocked=line.split("|")
        t,s=int(t0),int(s0)
        a=_Option(t,s,int(u),kind,int(origin),int(first),int(goal),int(eta),int(home),int(age),int(blocked))
        if (active!=(t,s) or a in seen or not 0<=a.origin<1600 or not 0<=a.goal<1600
                or a.first not in adjacent(40,40,True,a.origin) or a.arrival<1):
            raise ValueError("invalid march option")
        for p,d in ((a.origin,a.home),(a.first,a.age)):
            elapsed=t-history.get((s,p),-100)
            if d!=(elapsed if 1<=elapsed<=8 else 0):
                raise ValueError("incorrect memory or seat")
        if a.blocked!=int(enabled and a.home==0 and a.age>0):
            raise ValueError("policy mismatch")
        seen.add(a)
        options.append(a)
    if not options:
        raise ValueError("no movement menu")
    return options


def _orders(lines: list[str],last: int) -> list[list[str]]:
    return [r[2:] for line in lines if line.startswith("PairTrial: PAIR5|")
            for r in [line.split("|")] if r[4]=="observed" and 142<=int(r[2])<=last]


def _divergence(a: list[list[str]],b: list[list[str]]) -> dict[str,object]:
    common=next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))
    return dict(common=common,counts=[len(a),len(b)],first=[a[common:common+1],b[common:common+1]])


def _exposures(lines: list[str],options: list[_Option]) -> list[dict[str,object]]:
    """核查风险格是否实际进入，区分集结、探路与另外的移动来源。"""
    warnings={(a.turn,a.seat,a.uid,a.origin,a.first):a for a in options if a.age}
    reports: list[dict[str,object]]=[]
    events=[line.split("|") for line in lines if line.startswith("PairTrial: PAIR5|")]
    for i,r in enumerate(events):
        if r[4:6]!=["observed","move"]:
            continue
        uid,x,y,nx,ny=map(int,r[6].split(","))
        k=int(r[2]),int(r[3]),uid,x+y*40,nx+ny*40
        if k not in warnings:
            continue
        option=warnings[k]
        if i<2 or events[i-1][2:7]!=[r[2],r[3],"sent","move",r[6]]:
            raise ValueError("missing issued movement")
        reason=events[i-2][4]
        if reason=="advance" and option.blocked:
            raise ValueError("filtered move still assigned")
        reports.append(dict(key=k,reason=reason,age=option.age,blocked=option.blocked))
    return reports


def _metrics(game: Path,folder: Path,lines: list[str],last: int) -> dict[str,object]:
    catalog=_catalog(game)
    trace: list[list[int]]=[]
    roster: list[list[int]]=[]
    for turn in range(142,last+2):
        raw=(folder/f"auto/AutoSave_{turn:04d}.Civ6Save").read_bytes()
        state=_parse(unpack(raw)[1],catalog,side=40)
        unit=state.units.get((1,7274552))
        if unit and unit.plot is not None:
            if unit.kind!="UNIT_BOMBARD":
                raise ValueError("unit type changed")
            trace.append([turn,unit.plot,unit.damage])
        roster.append([turn,*(sum(owner==s for owner,_,_ in state.cities.values()) for s in (0,1))])
    attacks: list[list[int]]=[]
    received: list[list[int]]=[]
    with (folder/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
        rows=csv.reader(stream,skipinitialspace=True)
        next(rows)
        for row in rows:
            t,source,target=map(int,row[:3])
            if not 142<=t<=last:
                continue
            a,b=map(int,row[4].split(":"))
            if source==1 and target==0 and row[3]=="1:3":
                attacks.append([t,a,b,int(row[-1])])
            if target==1 and row[3]=="1:1" and b==7274552:
                received.append([t,source,int(row[-1])])
    orders=_orders(lines,last)
    commands=[r for r in orders if r[1]=="1" and r[4].startswith("7274552,")]
    return dict(trace=trace,commands=commands,roster=roster,attacks=attacks,received=received,
                accepted=[r for r in orders if r[3]=="accept"],damage=_damage(folder,last))


def _check(game: Path,folder: Path,enabled: bool,*,pilot: bool=False) -> tuple[list[str],dict[str,object],int]:
    files=_build(game,enabled) if pilot else _paired(game,enabled)
    if {n:hashlib.sha256(b).hexdigest() for n,b in files.items()}!=json.loads(
            (folder.parent/"expected.json").read_bytes()):
        raise ValueError("different live controller")
    session=_audit_branch(game,folder,142,files["PairTrial.lua"],
                          reference=(SOURCE,SAVE_SHA,13,(292649573,1861359492)))
    raw=(folder/"Lua.log").read_bytes()
    lines=raw.decode("utf8",errors="replace").splitlines()
    menus=_menus(lines,_past(),enabled)
    if session["pending"] or not isinstance(session["rounds"],int) or not session["rounds"]:
        raise ValueError("unverified paired turns")
    return lines,dict(session=session,log=hashlib.sha256(raw).hexdigest(),count=len(menus),
                      intervals=_intervals(lines) if not pilot else [],
                      exposures=_exposures(lines,menus),
                      warnings=[a for a in menus if a.age>0]),session['rounds']


def _compare(game: Path) -> dict[str,object]:
    pilot,review,_=_check(game,CLIENT.parent/"runs/local-82a/long",False,pilot=True)
    folders=[CLIENT.parent/f"runs/local-82{name}/long" for name in ("b","c")]
    left,right=((folder/"PairTrial.lua").read_bytes().partition(b"\n")[2] for folder in folders)
    toggle=b"local enabled=false\n-- Only called after the game has validated"
    if left.count(toggle)!=1 or left.replace(toggle,toggle.replace(b"false",b"true"))!=right:
        raise ValueError("other controller differences")
    a,b=(_check(game,p,active) for p,active in zip(folders,(False,True),strict=True))
    last=141+min(a[2],b[2])
    for p,(lines,report,_) in zip(folders,(a,b),strict=True):
        report["metrics"]=_metrics(game,p,lines,last)
    parent=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    return dict(last=last,baseline=a[1],candidate=b[1],pilot=review,
                before_interval=_divergence(_orders(pilot,144),_orders(a[0],144)),
                reload_difference=_divergence(_orders(parent,142),_orders(a[0],142)),
                paired=_divergence(_orders(a[0],last),_orders(b[0],last)))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_compare(parser.parse_args().game),indent=2))
