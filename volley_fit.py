"""在给定可射击关系、血量和有效战力差的条件下训练首击排序。"""
from functools import lru_cache
from random import Random

if __name__ != "code_probe":
    from code_probe import Q, WORD, _damage_rolls, wound_q8

_WEIGHTS = tuple(((k+1)*WORD+11)//12 - (k*WORD+11)//12 for k in range(12))
_WOUND = (0,) + tuple(wound_q8(i) for i in range(1,101))


@lru_cache(maxsize=4096)
def rolls(q: int) -> tuple[tuple[int,int], ...]:
    return tuple(zip(_damage_rolls(q),_WEIGHTS))


@lru_cache(maxsize=65536)
def lethal(q: int, hp: int) -> int:
    return sum(n for hit,n in rolls(q) if hit>=hp)


def options(hp: tuple[int,...], grid: tuple[tuple[int | None,...],...]) -> list[tuple[int,int,int]]:
    if (not 1<=len(grid)<=3 or not hp or any(type(h) is not int or not 1<=h<=100 for h in hp)
            or any(len(row)!=len(hp) for row in grid)):
        raise ValueError("bad shot menu")
    shots: list[tuple[int,int,int]]=[]
    for i,row in enumerate(grid):
        for j,d in enumerate(row):
            if d is not None:
                if type(d) is not int or not -20<=d<=10:
                    raise ValueError("effective difference outside training domain")
                shots.append((i,j,d))
    if not shots:
        raise ValueError("no available shot")
    return shots


def oracle(hp: tuple[int,...], grid: tuple[tuple[int | None,...],...]) -> list[float]:
    """在独立抽样、普通伤势修正、目标关系不变条件下，穷举后续最优射击。"""
    shots=options(hp,grid)
    by_source=[[ (j,d*Q-_WOUND[hp[j]]) for i,j,d in shots if i==unit] for unit in range(len(grid))]

    def take(left: int, health: tuple[int,...], j: int, q: int) -> int:
        if not left:
            return lethal(q,health[j])
        scale=WORD if left & (left-1)==0 else WORD*WORD
        result=0
        for hit,w in rolls(q):
            after=max(0,health[j]-hit)
            nxt=health[:j]+(after,)+health[j+1:]
            result+=w*((scale if not after else 0)+best(left,nxt))
        return result

    @lru_cache(maxsize=2048)
    def best(mask: int, health: tuple[int,...]) -> int:
        value=0
        for i,row in enumerate(by_source):
            if not mask & (1<<i):
                continue
            left=mask^(1<<i)
            for j,base in row:
                if health[j]:
                    value=max(value,take(left,health,j,base+_WOUND[health[j]]))
        return value

    all_units=(1<<len(grid))-1
    values=[take(all_units^(1<<i),hp,j,d*Q)/WORD**len(grid) for i,j,d in shots]
    best.cache_clear()
    return values


def features(hp: tuple[int,...], grid: tuple[tuple[int | None,...],...]) -> list[tuple[float,...]]:
    """只依赖已知射击候选。不读取下一次随机数或其他席位。"""
    entries: list[tuple[int,int,float,float,float]]=[]
    for i,j,d in options(hp,grid):
        hits=rolls(d*Q)
        kill=lethal(d*Q,hp[j])/WORD
        mean=sum(v*n for v,n in hits)/WORD
        effective=sum(min(v,hp[j])*n for v,n in hits)/WORD
        entries.append((i,j,kill,mean,effective))
    rows: list[tuple[float,...]]=[]
    for i,j,p,mean,eff in entries:
        same=[e for e in entries if e[1]==j and e[0]!=i]
        alt=[e for e in entries if e[0]==i and e[1]!=j]
        spare=max((e[2] for e in alt),default=0)
        backup=max((e[2] for e in same),default=0)
        partner=max((e[3] for e in same),default=0)
        locked=sum(1 for e in same if not any(r[0]==e[0] and r[1]!=j for r in entries))
        pooled=mean+sum(e[3] for e in same)
        def cover(dmg: float) -> float:
            return min(1.0,max(0.0,0.5+2.5*(1-hp[j]/dmg)))
        assist=cover(mean+partner) if same else p
        rows.append((p,eff/100,mean/100,(hp[j]-eff)/100,spare,backup,p*backup,p*locked,
                     len(alt)/3,len(same)/2,assist-p,cover(pooled)-assist,
                     (assist-p)*spare,(1-p)*locked,1.0 if not alt else 0.0))
    return rows


def sample(rng: Random, count: int) -> tuple[tuple[int,...],tuple[tuple[int | None,...],...]]:
    n=rng.choice((2,3))
    while True:
        strengths=[rng.randint(-9,5) for _ in range(count)]
        guards=[rng.randint(-5,7) for _ in range(n)]
        grid=tuple(tuple(x-y if rng.random()<0.7 else None for y in guards) for x in strengths)
        if (all(any(v is not None for v in row) for row in grid)
                and all(any(v is not None for v in col) for col in zip(*grid))):
            break
    hp: list[int]=[]
    for j in range(n):
        values=[rolls(row[j]*Q)[6][0] for row in grid if row[j] is not None]
        rng.shuffle(values)
        center=sum(values[:rng.randint(1,len(values))])
        hp.append(rng.randint(1,100) if rng.random()<0.3 else rng.randint(max(1,min(100,center)-10),min(100,center+10)))
    return tuple(hp),grid


def dot(row: tuple[float,...], weights: list[float]) -> float:
    return sum(x*w for x,w in zip(row,weights))


def fit(rng: Random, count: int, seen: set[str]) -> list[float]:
    weights=[0.0]*15
    average=[0.0]*15
    updates=0
    for i in range(count):
        data=sample(rng,2+i%2)
        while repr(data) in seen:
            data=sample(rng,2+i%2)
        seen.add(repr(data))
        xs=features(*data)
        ys=oracle(*data)
        for j,x in enumerate(xs):
            for k,y in enumerate(xs[:j]):
                diff=ys[j]-ys[k]
                if abs(diff)<1e-8:
                    continue
                direction=tuple((a-b) if diff>0 else (b-a) for a,b in zip(x,y))
                margin=dot(direction,weights)
                step=min(abs(diff),max(0.0,(0.5-margin)/(0.01+dot(direction,list(direction)))))
                for pos,v in enumerate(direction):
                    weights[pos]+=step*v
                    average[pos]+=weights[pos]
                updates+=1
    if not updates:
        raise ValueError("no distinct preferences")
    return [round(w/updates,10) for w in average]


def evaluate(weights: list[float], count: int, n: int, rng: Random, seen: set[str]) -> dict[str,object]:
    optimum=0.0
    totals=[0.0,0.0]
    correct=[0,0]
    useful=0
    for _ in range(count):
        data=sample(rng,n)
        while repr(data) in seen:
            data=sample(rng,n)
        seen.add(repr(data))
        xs=features(*data)
        ys=oracle(*data)
        peak=max(ys)
        optimum+=peak
        useful+=int(peak-min(ys)>1e-8)
        for j,ranking in enumerate(([(x[0],x[1]) for x in xs],[(dot(x,weights),x[1]) for x in xs])):
            chosen=max(range(len(xs)),key=ranking.__getitem__)
            totals[j]+=ys[chosen]
            correct[j]+=int(peak-ys[chosen]<1e-8)
    return dict(count=count,informative=useful,oracle=optimum/count,
                metrics={label:dict(mean=totals[i]/count,optimal=correct[i],regret=(optimum-totals[i])/count)
                         for i,label in enumerate(("greedy","trained"))})


def train_volley() -> dict[str,object]:
    seen: set[str]=set()
    weights=fit(Random(617201),6000,seen)
    return dict(weights=weights,training=6000,games=0,scope="ranged-first-choice",
                two=evaluate(weights,1200,2,Random(617202),seen),
                three=evaluate(weights,1200,3,Random(617203),seen))
