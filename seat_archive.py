"""核实第 57 版逐手记忆与回合初自动档，记录断点证据。只在本地赛后使用。"""
import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

from client.live_summary import _verify_generation, _verify_modding, _verify_save
from client.train_economy import _DUEL_57
from code_probe import verify_inputs
from saves import read_match, unpack
from state_probe import _catalog, _parse

ROOT=Path(__file__).resolve().parent
ARCHIVE=ROOT/"runs/PairDuel-57.zip"


@dataclass(frozen=True)
class _Hand:
    turn: int
    seat: int
    sequence: int
    pages: tuple[str,...]
    cities: dict[int,int]
    report: tuple[str,...]
    draw: str
    moves: int
    governors: int
    recruited: int


def _collect(lines: list[str],session: str,rounds: int) -> list[_Hand]:
    """仅处理指定断点前、两席都有确认记录的手。"""
    if not 1<=rounds<150:
        raise ValueError("invalid cut")
    hands: list[_Hand]=[]
    moves=[0,0]
    governors=[0,0]
    recruited=[0,0]
    draws=["-","-"]
    pending: list[str] | None=None
    snapshots: dict[int,int]={}
    report: tuple[str,...]=()
    pages: list[str]=[]
    stage="session"
    seq=0
    for line in lines:
        if not line.startswith("PairTrial: "):
            continue
        data=line.removeprefix("PairTrial: ")
        fields=data.split("|")
        turn,seat=len(hands)//2+1,len(hands)%2
        key=[str(turn),str(seat)]
        if fields[0]=="Resource56":
            if stage!="active" or fields[1:3]!=key or report or len(fields)!=8:
                raise ValueError("ambiguous report")
            report=tuple(fields[3:])
        elif fields[0]=="ECON1":
            if stage!="active" or fields[1:3]!=key or len(fields)!=9:
                raise ValueError("unbound production draw")
            prior=int(draws[seat]) if draws[seat]!="-" else 381630+104729*seat
            if int(fields[6])!=prior*48271%2147483647:
                raise ValueError("wrong production stream")
            draws[seat]=fields[6]
        elif fields[0]=="SeatMemoryRejected":
            raise ValueError("controller rejected memory")
        elif fields[0]=="SeatMemory1":
            if not snapshots or pending or stage!="active":
                raise ValueError("memory outside hand")
            pages.append(data)
        elif fields[0]=="PAIR5":
            seq+=1
            if fields[1:4]!=[str(seq),*key] or len(fields)<5:
                raise ValueError("broken order or turn")
            kind=fields[4]
            if stage=="session":
                if fields[4:]!=["session",session,"841729","381629","150","0"]:
                    raise ValueError("controller or configuration mismatch")
                stage="start"
            elif stage in ("start","begin"):
                if kind!=stage:
                    raise ValueError("missing handoff")
                stage="begin" if kind=="start" else "active"
            elif pages and kind!="end_requested":
                raise ValueError("stale memory")
            elif kind=="sent":
                if pending or snapshots or len(fields)!=8:
                    raise ValueError("unconfirmed order")
                pending=fields[5:7]
            elif kind=="observed":
                if not pending or pending!=fields[5:]:
                    raise ValueError("unmatched receipt")
                moves[seat]+=int(pending[0]=="move")
                governors[seat]+=int(pending[0]=="appoint")
                recruited[seat]+=int(pending[0]=="recruit")
                pending=None
            elif kind=="snapshot":
                if pending or len(fields)!=19 or int(fields[5]) in snapshots:
                    raise ValueError("bad snapshot")
                snapshots[int(fields[5])]=int(fields[6])
            elif kind=="end_requested":
                if not pages or not report or pending or not snapshots:
                    raise ValueError("incomplete hand")
                hands.append(_Hand(turn,seat,seq,tuple(pages),snapshots,report,draws[seat],
                                   moves[seat],governors[seat],recruited[seat]))
                snapshots,report,pages={},(),[]
                stage="start"
                if len(hands)==2*rounds:
                    return hands
            elif kind in ("session","start","begin","terminal","refuse","cutoff"):
                raise ValueError("invalid boundary")
    raise ValueError("incomplete round")


def _decode(hands: list[_Hand],session: str) -> list[tuple[dict[int,int],int]]:
    inputs=[session,str(len(hands))]
    for h in hands:
        inputs.extend([f"{h.sequence} {len(h.pages)}",*h.pages])
    run=subprocess.run(["texlua","client/audit_memory.lua"],input="\n".join(inputs)+"\n",
                       cwd=ROOT,text=True,capture_output=True,timeout=30)
    if run.returncode:
        raise ValueError(run.stdout[-400:]+run.stderr[-400:])
    decoded: list[tuple[dict[int,int],int]]=[]
    for h,line in zip(hands,run.stdout.splitlines(),strict=True):
        f=line.split("|")
        if (len(f)!=13 or f[:3]!=[str(h.turn),str(h.seat),h.draw] or tuple(f[8:])!=h.report
                or [int(f[4]),int(f[6]),int(f[7])]!=[h.moves,h.governors,h.recruited]):
            raise ValueError(f"memory vs history at {h.turn}/{h.seat}")
        positions={int(k):int(v) for k,v in (item.split("=") for item in f[3].split(","))}
        if positions.keys()!=h.cities.keys():
            raise ValueError("city list mismatch")
        decoded.append((positions,int(f[5])))
    return decoded


def _amounts(raw: str) -> dict[str,int]:
    values: dict[str,int]={}
    if raw!="-":
        for item in raw.split(","):
            key,value=item.split("=")
            if key in values or not re.fullmatch("RESOURCE_[A-Z_0-9]+",key):
                raise ValueError("bad resource name")
            values[key]=int(value)
    return values


def _reports(hands: list[_Hand]) -> dict[str,object]:
    former: list[dict[str,int]]=[{},{}]
    counts: Counter[str]=Counter()
    falls: list[dict[str,object]]=[]
    for h in hands:
        relation,status,own,observed,change=h.report
        limits=_amounts(observed)
        if (status not in ("not_visible","no_rows","reported") or (status=="reported")!=bool(limits)
                or (status=="not_visible")!=(relation=="unknown") or relation not in ("unknown","peace","war")
                or any(n<=0 for n in [*_amounts(own).values(),*limits.values()])):
            raise ValueError("unverified resource observation")
        previous=former[h.seat]
        delta={key:n-previous[key] for key,n in limits.items() if key in previous}
        if delta!=_amounts(change):
            raise ValueError("invalid resource delta")
        for key,n in delta.items():
            if n<0:
                falls.append(dict(turn=h.turn,observer=h.seat,resource=key,before=previous[key],after=limits[key]))
        counts[relation+"/"+status]+=1
        former[h.seat]=limits
    return dict(counts=dict(counts),declines=falls)


def _audit(game: Path,folder: Path,turn: int) -> dict[str,object]:
    verify_inputs(game)
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()!=_DUEL_57:
        raise ValueError("unverified archive")
    with zipfile.ZipFile(ARCHIVE) as z:
        script=z.read("PairTrial/PairTrial.lua")
    if (folder/"PairTrial.lua").read_bytes()!=script:
        raise ValueError("wrong controller")
    session=script.splitlines()[0].decode().split('"')[1]
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    _verify_modding((folder/"Modding.log").read_text(encoding="utf8",errors="replace"))
    _verify_generation(lines)
    if any("SIMULATED_API_ONLY" in line for line in lines):
        raise ValueError("fixture")
    hands=_collect(lines,session,turn-1)
    decoded=_decode(hands,session)
    indicators=_reports(hands)
    read_match(folder/"auto")
    catalog=_catalog(game)
    evidence: list[dict[str,object]]=[]
    for t in range(2,turn+1):
        data=(folder/"auto"/f"AutoSave_{t:04d}.Civ6Save").read_bytes()
        _verify_save(data,True)
        state=_parse(unpack(data)[1],catalog,side=40)
        pair: list[dict[str,object]]=[]
        for seat in (0,1):
            i=2*(t-2)+seat
            hand=hands[i]
            pos,targets=decoded[i]
            if {site for site,c in state.cities.items() if c[0]==seat}!=set(pos.values()):
                raise ValueError(f"own city coverage differs in next save {t}/{seat}")
            for city,site in pos.items():
                if state.cities.get(site)!=(seat,city,hand.cities[city]):
                    raise ValueError(f"own city differs in next save {t}/{seat}/{city}")
            pair.append(dict(seat=seat,receipt=hand.sequence,remembered_targets=targets,
                             cities=len(pos),visits=hand.moves,
                             memory_sha256=hashlib.sha256("\n".join(hand.pages).encode()).hexdigest()))
        evidence.append(dict(turn=t,save_sha256=hashlib.sha256(data).hexdigest(),hands=pair))
    return dict(session=session,verified_hands=len(hands),resources=indicators,checkpoints=evidence,
                live_resume_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("turn",type=int)
    args=parser.parse_args()
    print(json.dumps(_audit(args.game,args.folder,args.turn),indent=2))
