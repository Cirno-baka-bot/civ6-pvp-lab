"""轮流射击的局部对抗训练。无移动、治疗或阵地以外的单位。"""
from collections.abc import Callable
from functools import lru_cache
from random import Random

if __name__!="code_probe":
    from code_probe import Q,WORD
    from volley_fit import _WOUND,rolls,features,dot


@lru_cache(maxsize=8192)
def _stats(delta: int,hp: int) -> tuple[float,float]:
    data=rolls(delta*Q)
    return (sum(n for d,n in data if d>=hp)/WORD,
            sum(min(d,hp)*n for d,n in data)/WORD)


def select(rows: list[tuple[int,int,int,int]],weights: list[float]) -> int:
    """使用与热座排序器相同的整数预览和并列顺序。"""
    sources=sorted({r[0] for r in rows})
    health={r[1]:r[2] for r in rows}
    stats=[_stats(d,h) for i,j,h,d in rows]
    if len(weights)==19 and len(sources)==1 and len(health) in (2,3):
        def single(k: int) -> tuple[float,float]:
            _,_,hp,d=rows[k]
            p,eff=stats[k]
            return dot((p,eff/100,hp/100,d/20),weights[15:]),eff
        return max(range(len(rows)),key=single)
    if len(sources)==1 or len(health)==1 or any(d < -16 or d>10 for i,j,h,d in rows):
        return max(range(len(rows)),key=stats.__getitem__)
    targets=sorted(health)
    lookup={(i,j):d for i,j,h,d in rows}
    grid=tuple(tuple(lookup.get((i,j)) for j in targets) for i in sources)
    xs=features(tuple(health[j] for j in targets),grid)
    return max(range(len(rows)),key=lambda k:(dot(xs[k],weights),stats[k][1]))


def arena(seed: int,size: int,sparse: bool) -> tuple[list[list[int]],list[list[int]],list[list[bool]]]:
    """每个单位至少有一个初始目标，可射关系为对称输入，未推断地图。"""
    if size not in (2,3):
        raise ValueError("two or three shooters required")
    rng=Random(seed)
    hp=[[rng.randint(15,100) for i in range(size)] for _ in range(2)]
    skill=[[rng.randint(-3,3) for i in range(size)] for _ in range(2)]
    while True:
        links=[[not sparse or rng.random()<0.6 for j in range(size)] for i in range(size)]
        if all(map(any,links)) and all(map(any,zip(*links))) and (not sparse or not all(map(all,links))):
            return hp,skill,links


def exchange(seed: int,size: int,sparse: bool,first: list[float],second: list[float],
             trace: Callable[[int,int,list[tuple[int,int,int,int]],int,int],None] | None=None) -> int:
    """返回先手结果，胜一、负一记负数，双方不能再射为零。"""
    hp,skill,links=arena(seed,size,sparse)
    draws=[Random(3*seed+1),Random(3*seed+2)]
    # Each non-stalled round causes at least one HP of damage.
    for turn in range(sum(map(sum,hp))):
        acted=False
        for seat,policy in enumerate((first,second)):
            foe=1-seat
            spent: set[int]=set()
            while True:
                rows: list[tuple[int,int,int,int]]=[]
                actual: list[int]=[]
                for i,ours in enumerate(hp[seat]):
                    if not ours or i in spent:
                        continue
                    for j,theirs in enumerate(hp[foe]):
                        if not theirs or not (links[i][j] if seat==0 else links[j][i]):
                            continue
                        q=(skill[seat][i]-skill[foe][j])*Q-_WOUND[ours]+_WOUND[theirs]
                        rows.append((i,j,theirs,(q+Q//2)//Q))
                        actual.append(q)
                if not rows:
                    break
                pick=select(rows,policy)
                i,j,h,_=rows[pick]
                spent.add(i)
                acted=True
                hit=rolls(actual[pick])[draws[seat].getrandbits(16)*12//WORD][0]
                hp[foe][j]=max(0,h-hit)
                if trace is not None:
                    trace(turn,seat,rows,pick,hit)
                if not any(hp[foe]):
                    return 1 if seat==0 else -1
        if not acted:
            return 0
    raise ArithmeticError("non-decreasing health")


def duel_pair(seed: int,a: list[float],b: list[float]) -> tuple[int,int]:
    size,sparse=2+seed%2,bool(seed%4>=2)
    return exchange(seed,size,sparse,a,b),-exchange(seed,size,sparse,b,a)


def train_exchange(base: list[float],rounds: int=32,batch: int=96,single: bool=False) -> dict[str,object]:
    """与当前策略换边对战，在另一批种子与初始模型复赛。"""
    rng=Random(847351)
    best=base+[1.0,0.0,0.0,0.0] if single else base.copy()
    scores: list[list[int]]=[]
    games=0
    for epoch in range(rounds):
        frozen=15 if single else 0
        candidate=best[:frozen]+[round(w+rng.gauss(0,0.85 if epoch<rounds//2 else 0.35),9)
                                 for w in best[frozen:]]
        start=(700000 if single else 500000)+epoch*batch
        margin=sum(sum(duel_pair(s,candidate,best)) for s in range(start,start+batch))
        games+=2*batch
        check=0
        if margin>0:
            for s in range(start+100000,start+100000+batch):
                check+=sum(duel_pair(s,candidate,base))-sum(duel_pair(s,best,base))
            games+=4*batch
            if check>0:
                best=candidate
        scores.append([margin,check])
    return dict(scope="fixed-ranged-exchange",games=0,local_duels=games,weights=best,
                scores=scores,rounds=rounds,batch=batch)
