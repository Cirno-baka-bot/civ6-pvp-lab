"""冻结候选，按本席第一次可见的攻击选项数检验双战士分组策略。"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from client.check_contact import summarize
from client.contact_pack import MODEL,REPORT,embedded,verified
from client.train_contact import ROOT,module,sources
from contact_fit import Setup,Strike,arena,bout

CANDIDATE="7b500d514db3594a4b973cbc6b05c59a024f520da54adafa12f331083e23405e"


def play_side(case: Setup,side: int,old: list[int],new: list[int],rounded: bool) -> tuple[int,int]:
    """固定对方策略，重放至本席首次行动。只按首次可见菜单选模型。"""
    if side not in (0,1):
        raise ValueError("invalid side")
    initial: list[Strike]=[]
    def observe(actor: int,menu: list[Strike],pick: Strike | None,end: tuple[int,int] | None) -> None:
        if actor==side and not initial:
            initial.extend(menu)
    original=bout(case,old,old,observe,round_delta=rounded)
    count=len(initial)
    if count not in (0,3,4):
        raise ValueError("unexpected initial menu")
    sign=1-2*side
    if count!=3:
        return sign*original,count
    # 第一次行动前，对方仍使用同一个基线策略。只复用菜单长度，不传入先前的结果。
    expected=initial.copy()
    initial.clear()
    left,right=(new,old) if side==0 else (old,new)
    outcome=bout(case,left,right,observe,round_delta=rounded)
    if initial!=expected:
        raise ValueError("first visible attack menu changed")
    return sign*outcome,count


def stage(old: list[int],new: list[int],start: int,pairs: int,rounded: bool) -> dict[str,object]:
    if pairs<8 or pairs%4 or start%4 or start<2700000:
        raise ValueError("balanced fresh split required")
    groups: dict[str,list[tuple[int,int]]]={"all":[]}
    counts: dict[int,int]={0:0,3:0,4:0}
    for seed in range(start,start+pairs):
        case=arena(seed)
        first,n=play_side(case,0,old,new,rounded)
        second,m=play_side(case,1,old,new,rounded)
        counts[n]+=1
        counts[m]+=1
        if n not in (3,4) or m not in (0,n):
            raise ValueError("unexpected contact topology")
        if n==4 and first+second!=0:
            raise ValueError("unchanged strategy diverged")
        key=("wide" if seed%4<2 else "upper")+("_open" if n==4 else "_partial")
        groups["all"].append((first,second))
        groups.setdefault(key,[]).append((first,second))
    scores={k:summarize(v) for k,v in groups.items()}
    total=scores["all"]
    passed=total["score"]-total["halfwidth"]>0.5 and all(r["score"]>=0.5 for r in scores.values())
    return dict(start=start,round_delta=rounded,results=scores,first_menu_counts=counts,passed=passed)


def run(game: Path,target: Path) -> None:
    folder=ROOT/"runs"
    if target.exists() or target.resolve().parent!=folder.resolve() or target.suffix!=".json":
        raise ValueError("new runs/*.json required")
    current=MODEL
    old=verified(game,current,REPORT)
    with zipfile.ZipFile(folder/"PairDuel-20.zip") as archive:
        if embedded(archive.read("PairTrial/PairTrial.lua"))!=old:
            raise ValueError("unexpected reference")
    raw=(folder/"contact-19-research.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CANDIDATE:
        raise ValueError("unrecognized candidate")
    data=json.loads(raw)
    if data["sources"]!=sources(game):
        raise ValueError("changed training sources")
    new: list[int]=data["weights"]
    module(new)
    stages=[stage(old,new,start,32768,rd) for start,rd in ((2700000,False),(2800000,True))]
    report=dict(scope="warrior-first-casualty-formation",games=0,local_bouts=131072,stages=stages,
                candidate=CANDIDATE,opponent=hashlib.sha256(current.read_bytes()).hexdigest(),
                passed=all(s["passed"] for s in stages))
    with target.open("x",encoding="utf8") as out:
        json.dump(report,out,indent=2)
    for item in stages:
        print(item["start"],item["results"],item["passed"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    run(args.game,args.target)
