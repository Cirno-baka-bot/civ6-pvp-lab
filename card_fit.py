"""经济卡选择的条件题。固定队首和产出，仅考虑下一次免费换卡。"""
from random import Random


def rates(kind: int, production: int) -> tuple[int,int,int]:
    """返回三种候选下的百分之一生产力，输入为整点基础产出。"""
    return ((production+1)*100,production*(150 if kind==1 else 100),
            production*(130 if kind==2 else 100))


def menu(jobs: tuple[tuple[int,int,int],...],window: int,available: tuple[int,...]
         ) -> tuple[list[list[float]],list[int]]:
    if (not 1<=len(jobs)<=4 or type(window) is not int or not 1<=window<=20
            or available not in ((0,1),(0,2),(0,1,2)) or any(type(i) is not int for i in available)):
        raise ValueError("unsupported menu")
    data: list[tuple[int,int,list[int]]]=[]
    for kind,prod,left in jobs:
        if (any(type(i) is not int for i in (kind,prod,left)) or not 0<=kind<=2
                or not 1<=prod<=24 or not 1<=left<=160):
            raise ValueError("invalid queue")
        speeds=rates(kind,prod)
        data.append((prod*100,left*100,[speeds[i] for i in available]))
    features: list[list[float]]=[]
    costs: list[int]=[]
    for i in range(len(available)):
        row=[0.0]*7
        totals=[0]*len(available)
        for base,need,speeds in data:
            speed=speeds[i]
            finish=(need+speed-1)//speed
            ordinary=(need+base-1)//base
            rest=max(0,need-window*speed)
            for j,after in enumerate(speeds):
                totals[j]+=min(window,finish)+(rest+after-1)//after
            fixed=ordinary-finish
            prefix=ordinary-min(window,finish)-(rest+base-1)//base
            best=max(speeds)
            flexible=(min(window,ordinary)+(max(0,need-window*base)+best-1)//best
                      -min(window,finish)-(rest+best-1)//best)
            gain=(min(need,window*speed)-min(need,window*base))/base
            terms=(fixed,prefix,flexible,gain,(speed-base)/base,
                   int(finish<=window<ordinary),int(speed==best and speed>base))
            for k,v in enumerate(terms):
                row[k]+=v
        features.append(row)
        costs.append(min(totals))
    return features,costs


def sample_card(rng: Random,seen: set[tuple]) -> tuple[tuple[tuple[int,int,int],...],int,tuple[int,...]]:
    while True:
        jobs=tuple(sorted((rng.randrange(3),rng.randint(1,24),rng.randint(1,160))
                          for _ in range(rng.randint(1,4))))
        window=rng.randint(1,20)
        available=rng.choice(((0,1),(0,2),(0,1,2)))
        case=(jobs,window,available)
        if case not in seen:
            seen.add(case)
            return case


def card_scores(xs: list[list[float]],weights: list[float]) -> list[float]:
    return [sum(a*b for a,b in zip(row,weights)) for row in xs]


def fit_cards(n: int,seen: set[tuple]) -> list[float]:
    if type(n) is not int or n<1:
        raise ValueError("positive size required")
    rng=Random(830011)
    weights=[0.0]*7
    total=[0.0]*7
    for _ in range(n):
        rows,costs=menu(*sample_card(rng,seen))
        scores=card_scores(rows,weights)
        best=min(range(len(rows)),key=lambda i:(costs[i],-scores[i]))
        other=max(range(len(rows)),key=lambda i:scores[i]+costs[i])
        loss=costs[other]-costs[best]
        if loss:
            direction=[a-b for a,b in zip(rows[best],rows[other])]
            rate=min(1.0,(loss+scores[other]-scores[best])/(0.001+sum(x*x for x in direction)))
            for i,x in enumerate(direction):
                weights[i]+=rate*x
        for i,w in enumerate(weights):
            total[i]+=w
    return [round(w/n,10) for w in total]


def train_cards() -> dict[str,object]:
    seen: set[tuple]=set()
    weights=fit_cards(24000,seen)
    rng=Random(830012)
    exact=[0,0]
    regret=[0,0]
    useful=better=worse=0
    for _ in range(6000):
        xs,costs=menu(*sample_card(rng,seen))
        useful+=int(min(costs)!=max(costs))
        scores=card_scores(xs,weights)
        old=max(range(len(xs)),key=lambda i:xs[i][0])
        new=max(range(len(xs)),key=scores.__getitem__)
        better+=int(costs[new]<costs[old])
        worse+=int(costs[new]>costs[old])
        for i,pick in enumerate((old,new)):
            regret[i]+=costs[pick]-min(costs)
            exact[i]+=int(costs[pick]==min(costs))
    return dict(scope="policy-production-window",games=0,training=24000,weights=weights,
                test=6000,informative=useful,better=better,worse=worse,
                fixed=dict(optimal=exact[0],excess=regret[0]),
                learned=dict(optimal=exact[1],excess=regret[1]))
