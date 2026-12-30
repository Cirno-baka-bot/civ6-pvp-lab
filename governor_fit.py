"""平伽拉两项晋升的先后顺序练习，只有定额科文进度，不作游戏结算。"""
from random import Random


def eta(remaining: int,rate: int,extra: int=0,delay: int=0) -> int:
    """以十分之一为单位。延迟结束前完工的项目不计后续加成。"""
    if remaining<=0 or rate<=0 or extra<0 or delay<0:
        raise ValueError("invalid research window")
    if remaining<=rate*delay:
        return (remaining+rate-1)//rate
    return delay+(remaining-rate*delay+rate+extra-1)//(rate+extra)


def advantages(case: tuple[int,...],rates: list[int]) -> tuple[int,...]:
    """按不同等待长度比较两种顺序。正值表示科技先行的总代价较小。"""
    pop,science,science_left,culture,culture_left=case
    out: list[int]=[]
    a,b=pop*rates[0],pop*rates[1]
    x,y=eta(science_left,science,a),eta(culture_left,culture,b)
    for wait in (1,4,12,100,2,3,6,8,10,16,24):
        after_x=eta(science_left,science,a,wait)
        after_y=eta(culture_left,culture,b,wait)
        out.append((after_x+y+max(after_x,y))-(x+after_y+max(x,after_y)))
    return tuple(out)


def examples(seed: int,n: int,pools: list[list[int]],rates: list[int]) -> list[tuple[tuple[int,...],tuple[int,...]]]:
    rng=Random(seed)
    data: list[tuple[tuple[int,...],tuple[int,...]]]=[]
    seen: set[tuple[int,...]]=set()
    for _ in range(n*10):
        case: list[int]=[rng.randint(1,20)]
        for pool in pools:
            rate=rng.randint(10,1000)
            case.extend([rate,rng.randint(1,min(40*rate,10*rng.choice(pool)))])
        key=tuple(case)
        if key in seen:
            continue
        seen.add(key)
        data.append((key,advantages(key,rates)))
        if len(data)==n:
            return data
    raise ValueError("insufficient independent examples")


def evaluate(data: list[tuple[tuple[int,...],tuple[int,...]]],w: list[int]) -> dict[str,int]:
    excess=miss=ties=0
    for _,v in data:
        desired=sum(v)
        choose_science=w[0]*v[0]+w[1]*v[1]+w[2]*v[2]+w[3]*v[3]>=0
        if desired==0:
            ties+=1
        elif (desired>0)!=choose_science:
            excess+=abs(desired)
            miss+=1
    return dict(cases=len(data),ties=ties,miss=miss,excess=excess)


def fit(pools: list[list[int]],rates: list[int]) -> dict[str,object]:
    if len(pools)!=2 or len(rates)!=2 or any(len(set(p))<4 for p in pools) or min(rates)<1:
        raise ValueError("invalid research or promotion data")
    # Hold out entire groups of base prices and use a separate random stream.
    train=examples(38531,8000,[[k for i,k in enumerate(sorted(set(p))) if i%4] for p in pools],rates)
    exam=examples(9391,2000,[sorted(set(p))[::4] for p in pools],rates)
    known={case for case,_ in train}
    if any(case in known for case,_ in exam):
        raise ValueError("training overlap")
    candidates=[[a,b,c,10-a-b-c] for a in range(11) for b in range(11-a) for c in range(11-a-b)]
    rated=[(evaluate(train,w)["excess"],w) for w in candidates]
    loss,winner=min(rated)
    return dict(scope="governor-order",games=0,rates=rates,weights=winner,training=len(train),loss=loss,
                candidates=len(candidates),baseline=evaluate(exam,[0,0,0,1]),learned=evaluate(exam,winner))
