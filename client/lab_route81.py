"""核对本席受损记录、探路候选、最终回执及同档实机结果。"""
import csv
import hashlib
import json
from pathlib import Path

from client.lab_audit117 import _audit_branch
from client.lab_finance80 import _damage, _series
from client.lab_risk81 import CLIENT, _CONTROL, _HASH, _load, _package, _rates
from explore_fit import adjacent
from saves import unpack
from state_probe import _catalog, _parse

type _Loss=tuple[int,int,int,int,int,int]
type _Options=list[tuple[int,int,int]]


def _verify_menu(options: _Options,source: int,old: int,new: int | None,
                 turn: int,seat: int,recent: dict[tuple[int,int],int]) -> None:
    def age(p: int) -> int:
        prior=recent.get((seat,p))
        if prior is None or turn-prior>8:
            return 0
        if prior>=turn:
            raise ValueError("future damage in menu")
        return turn-prior

    if (not options or len(set(p for p,_,_ in options))!=len(options)
            or any(p not in adjacent(40,40,True,source) or age(p)!=d for p,_,d in options)):
        raise ValueError("invalid path risk")
    if old!=max(options,key=lambda v:v[1])[0]:
        raise ValueError("incorrect reference move")
    clear=[p for p in options if p[2]==0]
    if clear:
        if new!=max(clear,key=lambda v:v[1])[0]:
            raise ValueError("ignored clear alternative")
    elif new!=old and (new is not None or age(source)):
        raise ValueError("unverified fallback")


def _receipts(lines: list[str]) -> tuple[list[_Loss],list[list[str]]]:
    losses: list[_Loss]=[]
    changed: list[list[str]]=[]
    recent: dict[tuple[int,int],int]={}
    active: tuple[int,int] | None=None
    pending: tuple[str,str] | None=None
    count=0
    for line in lines:
        if not line.startswith("PairTrial: "):
            continue
        r=line.removeprefix("PairTrial: ").split("|")
        if r[0]=="PAIR5":
            if r[4]=="begin":
                active=int(r[2]),int(r[3])
            if r[4]=="end_requested":
                active=None
            if pending and r[4]=="observed":
                if (r[5],r[6])!=pending:
                    raise ValueError("wrong movement receipt")
                pending=None
            if pending and active is None:
                raise ValueError("unobserved movement")
        if r[0] not in ("Loss81","Route81"):
            continue
        t,s,u=map(int,r[1:4])
        if (t,s)!=active or pending:
            raise ValueError("wrong hand or missing receipt")
        if r[0]=="Loss81":
            p,a,b=map(int,r[4:])
            if not 0<=a<b<=100 or not 0<=p<1600:
                raise ValueError("invalid unit loss")
            recent[s,p]=t-1
            losses.append((t,s,u,p,a,b))
            continue
        count+=1
        source,old=map(int,r[5:7])
        new=None if r[7]=="skip" else int(r[7])
        options: _Options=[]
        for record in r[8].split("/"):
            plot,score,age=map(int,record.split(","))
            options.append((plot,score,age))
        _verify_menu(options,source,old,new,t,s,recent)
        dest=source if new is None else new
        pending=("skip" if new is None else "move",
                 f"{u},{source%40},{source//40},{dest%40},{dest//40}")
        if new!=old:
            changed.append(r[1:])
    if pending or not count or not losses:
        raise ValueError("missing route observations")
    return losses,changed


def _distances() -> dict[int,int]:
    # 巴比伦第 130 手末记得的三座目标，按同一组格子测两条分支的直线进度。
    distance={487:0,649:0,847:0}
    wave=list(distance)
    for p in wave:
        for n in adjacent(40,40,True,p):
            if n not in distance:
                wave.append(n)
                distance[n]=distance[p]+1
    return distance


def _tracking(game: Path,folder: Path,lines: list[str],last: int) -> dict[str,object]:
    pages="".join(line.split("|",7)[7] for line in lines if line.startswith("PairTrial: SeatMemory1|")
                  and line.split("|")[2:4]==["130","1"])
    if (":Stargets:{:N487:{:Sturn:N71:Sx:N7:Sy:N12:}:N649:{:Sturn:N105:Sx:N9:Sy:N16:}:"
            "N847:{:Sturn:N130:Sx:N7:Sy:N21:}:}" not in pages):
        raise ValueError("unexpected opening targets")
    dist=_distances()
    catalog=_catalog(game)
    tracks: dict[int,list[list[int]]]={uid:[] for uid in (6553649,6684723,7209005,7274541)}
    for t in range(130,last+2):
        data=(folder/f"auto/AutoSave_{t:04d}.Civ6Save").read_bytes()
        units=_parse(unpack(data)[1],catalog,side=40).units
        for uid,history in tracks.items():
            unit=units.get((1,uid))
            if unit and unit.plot is not None:
                history.append([t,unit.plot,unit.damage,dist[unit.plot]])
    attacks: list[list[int]]=[]
    with (folder/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
        rows=csv.reader(stream,skipinitialspace=True)
        next(rows)
        for r in rows:
            if r[1:4]!=["1","0","1:3"] or not 130<=int(r[0])<=last:
                continue
            uid,target=map(int,r[4].split(":"))
            if uid in tracks:
                attacks.append([int(r[0]),uid,target,int(r[-1])])
    return dict(trajectory=tracks,siege=attacks,damage=_damage(folder,last),last_stats=_series(folder,lines,last)[-2:])


def _audit(game: Path,folder: Path) -> dict[str,object]:
    files=_package(game)
    if {name:hashlib.sha256(v).hexdigest() for name,v in files.items()}!=json.loads(
            (folder.parent/"expected.json").read_bytes()):
        raise ValueError("unexpected experiment")
    session=_audit_branch(game,folder,130,files["PairTrial.lua"])
    if session["pending"] or not isinstance(session["rounds"],int):
        raise ValueError("incomplete order")
    last=min(142,129+session["rounds"])
    control=(_CONTROL/"Lua.log").read_bytes()
    raw=(folder/"Lua.log").read_bytes()
    if hashlib.sha256(control).hexdigest()!=_HASH["80a"]:
        raise ValueError("control changed")
    before,after=(r.decode("utf8",errors="replace").splitlines() for r in (control,raw))
    losses,changed=_receipts(after)
    old,new=([l.split("|")[2:] for l in lines if l.startswith("PairTrial: PAIR5|") and "|observed|" in l]
             for lines in (before,after))
    prefix=next((i for i,(a,b) in enumerate(zip(old,new)) if a!=b),min(len(old),len(new)))
    rows,info=_load(game,"80a")
    split=tuple(map(int,new[prefix][:2])) if prefix<len(new) else (last,1)
    predicted={(r.turn+1,r.seat,r.unit,r.plot):r.loss for r in rows
               if r.loss>0 and (r.turn+1,r.seat)<=split and r.turn+1<=last}
    actual={(t,s,u,p):b-a for t,s,u,p,a,b in losses}
    return dict(log=hashlib.sha256(raw).hexdigest(),session=session,through=last,common=prefix,
                first=[old[prefix:prefix+1],new[prefix:prefix+1]],losses=losses,changes=changed,
                menus=sum(l.startswith("PairTrial: Route81|") for l in after),
                control_samples=info,rates=_rates(rows),before_split=len(predicted),
                unconfirmed=[k for k,v in predicted.items() if actual.get(k)!=v],
                original=_tracking(game,_CONTROL,before,last),candidate=_tracking(game,folder,after,last))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_audit(args.game,args.folder),indent=2))
