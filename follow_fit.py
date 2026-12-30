"""单独学习近战第一刀的风险代价，候选只能看到本手的攻击菜单。"""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from typing import NamedTuple

from client import formation_pack
from client.check_contact import summarize
from client.contact_pack import MODEL,REPORT,verified
from code_probe import Q,_surviving_hp
from contact_fit import SCALE,WOUND,Setup,Strike,arena,features,resolve
from gpu_contact import Journal
from strike_fit import bins,reference

# Exact joint weights per strike. Future strikes have their own independent draw.
JOINT=tuple(reference())
LOCK=-1
OPEN=-2
OLD=-3
GRID=(1,2,4,8,16,32)


class Quote(NamedTuple):
    kill: int
    loss: int
    surviving: tuple[tuple[int,int],...]


@lru_cache(maxsize=10000)
def quote(a: int,b: int) -> Quote:
    """同时存活时仅记录敌方剩余血量分布，队友尚未出手。"""
    if not 1<=a<=100 or not 1<=b<=100:
        raise ValueError("invalid health")
    hits,replies=bins(WOUND[b]-WOUND[a])
    kill=loss=0
    standing: dict[int,int]={}
    for i,h in enumerate(hits):
        for j,r in enumerate(replies):
            x,y=_surviving_hp(a,b,h,r)
            n=JOINT[12*i+j]
            if y==0:
                kill+=n
            elif x==0:
                loss+=n
            else:
                standing[y]=standing.get(y,0)+n
    return Quote(kill,loss,tuple(standing.items()))


def menu(start: Setup,hp: list[int],seat: int,used: int) -> list[Strike]:
    rows: list[Strike]=[]
    for i in range(2):
        if i==used:
            continue
        a=hp[2*seat+i]
        for j in range(2):
            if (2*j+i if seat else 2*i+j)==start.absent:
                continue
            b=hp[2*(1-seat)+j]
            delta=(20*Q-WOUND[a]+128)//Q-(20*Q-WOUND[b]+128)//Q
            q=quote(a,b)
            rows.append(Strike(i,j,a,b,delta,q.kill,q.loss))
    return rows


@lru_cache(maxsize=150000)
def continuation(a: int,b: int,ally: int,alternative: int) -> int:
    """若双方都活着，再按新血量比较补刀、转火和停手。返回以 2^64 为单位的净收益。"""
    extra=0
    other=0
    if alternative:
        q=quote(ally,alternative)
        other=max(0,q.kill-q.loss)
    for enemy,count in quote(a,b).surviving:
        q=quote(ally,enemy)
        extra+=count*max(other,q.kill-q.loss)
    return extra


def future(row: Strike,rows: list[Strike]) -> int:
    friend=next((s for s in rows if s.actor!=row.actor and s.target==row.target),None)
    other=next((s for s in rows if s.actor!=row.actor and s.target!=row.target),None)
    if friend:
        return continuation(row.health,row.enemy,friend.health,other.enemy if other else 0)
    return max(0,other.kill-other.loss)*(SCALE-row.kill-row.loss) if other else 0


def choose(rows: list[Strike],weights: list[int],mode: int,first: bool) -> Strike | None:
    if mode not in (*GRID,LOCK,OPEN,OLD):
        raise ValueError("unknown policy")
    best: Strike | None=None
    high: tuple[int,int] | None=None
    for row in rows:
        if row.kill<row.loss and (not first or mode in (OLD,LOCK)):
            continue
        rank=sum(x*y for x,y in zip(weights,features(row,rows),strict=True))
        value=0
        if mode not in (OLD,OPEN):
            # 4 is neutral. Only the first strike gets a learned loss multiplier.
            price=mode if first and mode!=LOCK else 4
            value=(4*row.kill-price*row.loss)*SCALE
            if first:
                value+=4*future(row,rows)
            if value<0:
                continue
        if high is None or (value,rank)>high:
            high=(value,rank)
            best=row
    return best


Step=tuple[int,int,int,int,int]


def duel(s: Setup,weights: list[int],left: int,right: int,trace: list[Step] | None=None) -> int:
    hp=list(s.hp)
    for side,policy in enumerate((left,right)):
        used=-1
        for k in range(2):
            rows=menu(s,hp,side,used)
            pick=choose(rows,weights,policy,k==0)
            if pick is None:
                break
            used=pick.actor
            x,y=resolve(pick.health,pick.enemy,s.rolls[2*side+k])
            if trace is not None:
                trace.append((side,used,pick.target,x,y))
            if not x or not y:
                return (1-2*side)*(1 if not y else -1)
            hp[2*side+used],hp[2*(1-side)+pick.target]=x,y
    return 0


def stage(start: int,size: int,models: tuple[list[int],list[int]],mode: int,
          opponent: int=OLD) -> dict[str,dict[str,int|float]]:
    if start<0 or start%4 or size<8 or size%4:
        raise ValueError("unbalanced split")
    samples: list[tuple[int,int]]=[]
    for i in range(start,start+size):
        s=arena(i)
        weights=models[int(s.absent!=-1)]
        samples.append((duel(s,weights,mode,opponent),-duel(s,weights,opponent,mode)))
    return {"all":summarize(samples),"four":summarize(samples[::2]),"three":summarize(samples[1::2])}


def passed(report: dict[str,dict[str,int|float]]) -> bool:
    return all(r["score"]-r["halfwidth"]>0.5 for r in report.values())


def run(game: Path,log: Journal) -> None:
    models=(verified(game,MODEL,REPORT),formation_pack.verified(game))
    log.record("conditions",sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               models=models,grid=GRID,unit="quarter",objective="first casualty",hardware="cpu")
    control=stage(170000000,1024,models,OLD)
    if control["all"]["score"]!=0.5 or control["all"]["halfwidth"]!=0:
        raise ValueError("side switch failed")
    log.record("control",report=control)
    def evaluate(phase: str,start: int,size: int,mode: int,opponent: int=OLD) -> dict[str,dict[str,int|float]]:
        stats=stage(start,size,models,mode,opponent)
        log.record(phase,start=start,pairs=size,policy=mode,opponent=opponent,report=stats,passed=passed(stats))
        return stats
    scores: dict[int,int|float]={}
    for mode in GRID:
        scores[mode]=evaluate("train",171000000,8192,mode)["all"]["score"]
    winner=max(GRID,key=lambda m:scores[m])
    log.record("frozen",price=winner,weights=models,train_bouts=2*8192*len(GRID))
    checks: list[bool]=[]
    for start in (172000000,173000000):
        for mode,opponent in ((OPEN,OLD),(LOCK,OLD),(winner,OLD),(winner,LOCK)):
            stats=evaluate("evaluation",start,32768,mode,opponent)
            if mode==winner:
                checks.append(passed(stats))
    s=arena(150000628)
    for mode in (OLD,OPEN,LOCK,winner):
        steps: list[Step]=[]
        result=duel(s,models[0],mode,OLD,steps)
        log.record("example",seed=150000628,mode=mode,steps=steps,result=result)
    log.record("decision",passed=all(checks),deployed=False,full_games=0)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("journal",type=Path)
    args=parser.parse_args()
    with Journal(args.journal) as journal:
        run(args.game,journal)
