"""复盘城市归属、接手次序与生产。仅在实机对局结束后使用。"""
import argparse
import csv
import json
from pathlib import Path

from client.lab_audit117 import _audit_branch
from client.lab_branch65 import PREVIOUS, _resume65, _resume65b
from saves import unpack
from state_probe import _catalog, _parse


def _production(folder: Path,lines: list[str],turn: int,seat: int,uid: int,name: str) -> dict[str,object]:
    """仅复核两个已定位城市的首笔入账。生产表只给城名，不用它给玩家下令。"""
    before=[s.split("|") for s in lines if s.startswith(f"PlayerChange: Food55|{turn}|{seat}|{uid}|")]
    after=[s.split("|") for s in lines if s.startswith("PairTrial: PAIR5|")
           and s.split("|")[2:6]==[str(turn),str(seat),"snapshot",str(uid)]]
    if len(before)!=1 or len(after)!=1 or after[0][16]!="0":
        raise ValueError("missing initial production")
    first,last=float(before[0][13]),float(after[0][18])
    with (folder/"City_BuildQueue.csv").open(encoding="utf-8-sig",newline="") as stream:
        rows=[r for r in csv.reader(stream,skipinitialspace=True) if r[:2]==[str(turn+1),name]]
    if len(rows)!=1 or rows[0][3]!=after[0][15] or rows[0][2]!=rows[0][4] or float(rows[0][6])!=0:
        raise ValueError("unexpected first deposit")
    return dict(before=first,after=last,credited=float(rows[0][2]))


def _opening(lines: list[str]) -> list[list[str]]:
    rows=[s.split("|") for s in lines if s.startswith("PairTrial: PAIR5|")]
    return [r[3:] for r in rows if r[2]=="142" and r[4]=="sent"]


def _handoff(lines: list[str]) -> list[tuple[int,int,int,int,int]]:
    """只有开手前出现的城市变化才是被动接管。"""
    entries: list[tuple[int,int,int,int,int]]=[]
    active: tuple[int,int] | None=None
    seen: set[int]=set()
    for line in lines:
        if line.startswith("PairTrial: PAIR5|"):
            row=line.split("|")
            if row[4]=="start":
                active=int(row[2]),int(row[3])
                seen.clear()
            else:
                active=None
        elif line.startswith("PairTrial: CityJoined|"):
            turn,seat,uid,x,y=map(int,line.split("|")[1:])
            if (active!=(turn,seat) or uid in seen or not 0<=x<40 or not 0<=y<40):
                raise ValueError("unverified city handoff")
            seen.add(uid)
            entries.append((turn,seat,uid,x,y))
    return entries


def _audit65(game: Path,folder: Path,*,accept: bool=False) -> dict[str,object]:
    files=_resume65b(game) if accept else _resume65(game)
    summary=_audit_branch(game,folder,142,files["PairTrial.lua"])
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    old=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    original,current=_opening(old),_opening(lines)
    summary["opening"]=dict(previous=len(original),current=len(current),identical=current==original)
    if accept:
        first=PREVIOUS.parents[1]/"local-65a/long/Lua.log"
        summary["matches_65a"]=_opening(first.read_text(encoding="utf8",errors="replace").splitlines())==current
    catalog=_catalog(game)
    joined: list[dict[str,object]]=[]
    rows=[s.split("|") for s in lines if s.startswith("PairTrial: PAIR5|")]
    confirmed: set[tuple[str,str,str]]=set()
    for i,r in enumerate(rows):
        if r[4:6]!=["observed","accept"]:
            continue
        key=r[2],r[3],r[6]
        if (not accept or i<2 or key in confirmed
                or rows[i-2][2:]!=[r[2],r[3],"sent","accept",r[6],"-"]
                or rows[i-1][2:]!=[r[2],r[3],"effect","joined"]):
            raise ValueError("unverified acceptance")
        confirmed.add(key)
    for turn,seat,uid,x,y in _handoff(lines):
        site=y*40+x
        owners: list[int]=[]
        for t in (turn-1,turn):
            path=folder/"auto"/f"AutoSave_{t:04d}.Civ6Save"
            city=_parse(unpack(path.read_bytes())[1],catalog,side=40).cities[site]
            owners.append(city[0])
            if t==turn and city[:2]!=(seat,uid):
                raise ValueError("wrong joined city")
        if owners[0]==seat:
            raise ValueError("city already owned")
        hand=[r[4:] for r in rows if r[2:4]==[str(turn),str(seat)]]
        orders=[r[2] for r in hand if r[0]=="observed" and r[1] in ("build","district")
                and r[2].split(",")[0]==str(uid)]
        queue=[r[11] for r in hand if r[:2]==["snapshot",str(uid)]]
        if ["end_requested"] in hand and len(queue)!=1:
            raise ValueError("missing joined city snapshot")
        joined.append(dict(turn=turn,seat=seat,id=uid,site=site,owners=owners,orders=orders,queue=queue))
        if accept:
            key=str(turn),str(seat),f"{uid},{x},{y}"
            joined[-1]["accepted"]=key in confirmed
            confirmed.discard(key)
            following=folder/"auto"/f"AutoSave_{turn+1:04d}.Civ6Save"
            if following.exists():
                state=_parse(unpack(following.read_bytes())[1],catalog,side=40)
                joined[-1]["next_city"]=state.cities.get(site)
            joined[-1]["next_queue"]=[r[15] for r in rows
                if r[2:6]==[str(turn+1),str(seat),"snapshot",str(uid)]]
            name={(143,0,524293,531):"LOC_CITY_NAME_AXUM",
                  (146,1,720905,823):"LOC_CITY_NAME_NERIBTUM"}.get((turn,seat,uid,site))
            if name and joined[-1]["next_queue"]:
                joined[-1]["production"]=_production(folder,lines,turn,seat,uid,name)
    if confirmed:
        raise ValueError("accepted an unrelated city")
    summary["joined"]=joined
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--accept",action="store_true",help="复核 65b 接纳选择")
    args=parser.parse_args()
    print(json.dumps(_audit65(args.game,args.folder,accept=args.accept),indent=2))
