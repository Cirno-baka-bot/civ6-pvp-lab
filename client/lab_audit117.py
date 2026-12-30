"""核对实机断点、每手指令、历史存档和战斗记录。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from client.field_audit import report
from client.lab_audit94 import _movement, _receipts
from client.lab_branch117 import PREVIOUS, _resume117
from client.lab_probe94 import _compare, _compare_copy
from client.mixed_audit import _replay
from saves import check_step, read_save


def _orders(lines: list[str]) -> list[tuple[str,...]]:
    rows=[s.split("|") for s in lines if s.startswith("PairTrial: PAIR5|")]
    return [tuple(r[3:]) for r in rows if r[2]=="117" and r[4]=="sent"]


def _opening(lines: list[str]) -> dict[str,int]:
    old=_orders((PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines())
    new=_orders(lines)
    if Counter(r[0] for r in old)!={"0":5,"1":64}:
        raise ValueError("wrong reference hand")
    prefix=next((i for i,(a,b) in enumerate(zip(old,new)) if a!=b),min(len(old),len(new)))
    return dict(previous=len(old),current=len(new),prefix=prefix,shared=(Counter(old)&Counter(new)).total())


def _limits(lines: list[str],start: int=117) -> dict[str,int]:
    limits: dict[tuple[int,int],int]={}
    confirmed: Counter[tuple[int,int]]=Counter()
    ended: set[tuple[int,int]]=set()
    for line in lines:
        if line.startswith("PairTrial: LabLimit|"):
            turn,seat,units,limit=map(int,line.split("|")[1:])
            key=turn,seat
            if (key!=(start+len(limits)//2,len(limits)%2) or units<0
                    or not min(256,max(64,32+units))<=limit<=256):
                raise ValueError("unexpected command budget")
            limits[key]=limit
        if not line.startswith("PairTrial: PAIR5|"):
            continue
        t,s,kind=line.split("|")[2:5]
        key=int(t),int(s)
        if kind in ("begin","observed","end_requested") and (key not in limits or key in ended):
            raise ValueError("missing budget")
        if kind=="observed":
            confirmed[key]+=1
            if confirmed[key]>limits[key]:
                raise ValueError("exceeded budget")
        if kind=="end_requested":
            ended.add(key)
    if (start,0) not in ended or (start,1) not in limits or (start!=130 and (start,1) not in ended):
        raise ValueError("missing opening hand")
    return dict(first=confirmed[start,1],limit=limits[start,1],largest=max(confirmed.values(),default=0),
                completed_at_64_or_more=sum(confirmed[k]>=64 for k in ended))


def _audit117(game: Path,folder: Path) -> dict[str,object]:
    return _audit_branch(game,folder,117,_resume117(game)["PairTrial.lua"])


def _exit_kind(lines: list[str],stop: list[str]) -> str:
    """区分控制器退出与游戏在失败画面关闭时追加的两条界面日志。"""
    marker="PairTrial: Lab94|exit|"+stop[0]
    if [r for r in lines if r.startswith("PairTrial: Lab94|exit|")]!=[marker]:
        raise ValueError("missing or duplicate recorded exit")
    if lines[-1]==marker:
        return "controller"
    if (len(lines)>=7 and stop[2:]==["refuse","timeout"]
            and lines[-7:-4]==["EndGameMenu: Showing EndGame Menu",
                               "InGame: Request to BulkHide( true, EndGame ), Show on 0 = 1",
                               "PlayerChange: OnEndGameMenu_ViewingPlayerDefeat"]
            and lines[-4].startswith("PairTrial: PAIR5|") and lines[-4].split("|")[2:]==stop
            and lines[-3:]==[marker,"EndGameMenu: Hiding EndGame Menu",
                             "InGame: Request to BulkHide( false, EndGame ), Show on 0 = 0"]):
        return "defeat_screen"
    raise ValueError("unexpected exit sequence")


def _audit_branch(game: Path,folder: Path,start: int,controller: bytes,*,
                  reference: tuple[Path,str,int,tuple[int,int]] | None=None) -> dict[str,object]:
    script=(folder/"PairTrial.lua").read_bytes()
    if script!=controller:
        raise ValueError("unexpected controller")
    session=hashlib.sha256(script.partition(b"\n")[2]).hexdigest()
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    if any(t in line for line in lines for t in ("SIMULATED_API_ONLY","Runtime Error:","SeatMemoryRejected")):
        raise ValueError("unexpected session error")
    summary=_receipts(lines,session,start,seeds=reference[3] if reference else None)
    stop=summary["stop"]
    if not isinstance(stop,list) or not stop:
        raise ValueError("missing recorded exit")
    _exit_kind(lines,stop)
    paths=sorted((folder/"auto").glob("AutoSave_*.Civ6Save"))
    if len(paths)!=int(stop[0])-start+1:
        raise ValueError("missing turn start")
    prior=None
    for turn,path in enumerate(paths,start):
        if path.name!=f"AutoSave_{turn:04d}.Civ6Save":
            raise ValueError("wrong checkpoint sequence")
        after=read_save(path,turn-1)
        if prior is not None:
            check_step(prior,after,turn-1)
        prior=after
    audit=report(folder)
    if start==117:
        summary["opening"]=_opening(lines)
    reload=(_compare_copy(game,folder,start,*reference[:3]) if reference else _compare(game,folder,start))
    return dict(**summary,limits=_limits(lines,start),checkpoints=len(paths),
                reload=reload,movement=_movement(lines),combat=audit["actions"],
                menu=_replay(game,lines),precise=audit["precise"],training_eligible=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_audit117(args.game,args.folder),indent=2))
