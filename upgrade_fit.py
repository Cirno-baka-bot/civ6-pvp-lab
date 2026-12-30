"""从局部交手学习升级增益。报价仅用于约束组合，不是训练特征。"""
from collections.abc import Callable
from random import Random
from statistics import mean,stdev
from typing import NamedTuple

from code_probe import Q,_surviving_hp,wound_q8
from strike_fit import bins

WOUND=(0,)+tuple(wound_q8(i) for i in range(1,101))


class Quote(NamedTuple):
    unit: int
    kind: int  # 1 投石兵，2 战士，同时对应两条路径的基础维护费增量。
    hp: int
    cost: int
    iron: int


class Budget(NamedTuple):
    gold: int
    income: int
    stock: int
    reserved: int


def slot(q: Quote) -> int:
    if q.kind not in (1,2) or not 1<=q.hp<=100:
        raise ValueError("unsupported upgrade")
    return (q.kind-1)*10+(q.hp-1)//10


def gain(q: Quote,target: int,far: bool,word: int) -> int:
    """下一次进攻相对未升级时多打出与少承受的总血量。"""
    if not 60<=target<=100 or not 0<=word<2**32:
        raise ValueError("outside single attack sample")
    wound=WOUND[target]-WOUND[q.hp]
    attack=(word>>16)*12>>16
    defense=(((1103515245*word+12345)%2**32)>>16)*12>>16
    def swing(power: int) -> int:
        hit,counter=bins((power-20)*Q+wound)
        taken=counter[defense] if q.kind==2 else 0
        a,b=_surviving_hp(q.hp,target,hit[attack],taken)
        return target-b-(q.hp-a)
    if q.kind==1:
        return swing(25)-(0 if far else swing(15))
    if q.kind!=2:
        raise ValueError("unknown class")
    return swing(36)-swing(20)


def fit(seed: int=4100000,per_slot: int=4096) -> list[int]:
    if per_slot<=0:
        raise ValueError("empty training bucket")
    rng=Random(seed)
    weights: list[int]=[]
    for bucket in range(20):
        total=0
        for _ in range(per_slot):
            q=Quote(0,bucket//10+1,bucket%10*10+rng.randint(1,10),0,0)
            total+=gain(q,rng.randint(60,100),rng.randrange(2)==1,rng.getrandbits(32))
        weights.append(round(100*total/per_slot))
    return weights


def feasible(b: Budget,gold: int,iron: int,maintenance: int) -> bool:
    return (gold+max(0,maintenance-b.income)<=b.gold and iron<=max(0,b.stock-b.reserved))


def plan(menu: list[Quote],b: Budget,w: list[int]) -> tuple[int,...]:
    """稀疏背包。按金币、铁和新增维护费记账。"""
    if (len(w)!=20 or any(type(x) is not int or not 1<=x<=10000 for x in w)
            or min(b.gold,b.stock,b.reserved)<0 or len({q.unit for q in menu})!=len(menu)):
        raise ValueError("invalid menu or budget")
    states: dict[tuple[int,int,int],tuple[int,tuple[int,...]]]={
        (0,0,0):(0,())}
    for q in sorted(menu):
        if q.unit<0 or q.cost<0 or q.iron<0 or q.kind==1 and q.iron:
            raise ValueError("invalid quote")
        value=w[slot(q)]
        for (g,i,m),(score,ids) in list(states.items()):
            key=(g+q.cost,i+q.iron,m+q.kind)
            if not feasible(b,*key):
                continue
            proposal=(score-value,ids+(q.unit,))
            if key not in states or proposal<states[key]:
                states[key]=proposal
    return min((score,g,i,m,ids) for (g,i,m),(score,ids) in states.items())[-1]


def greedy(menu: list[Quote],b: Budget,key: Callable[[Quote],float]) -> tuple[int,...]:
    chosen: list[int]=[]
    gold=iron=maintenance=0
    for q in sorted(menu,key=lambda x:(key(x),x.unit)):
        if feasible(b,gold+q.cost,iron+q.iron,maintenance+q.kind):
            chosen.append(q.unit)
            gold+=q.cost
            iron+=q.iron
            maintenance+=q.kind
    return tuple(chosen)


def sample(rng: Random,count: int) -> tuple[list[Quote],Budget]:
    """生成约束压力样本。价格、收入和库存是测试量，不预测游戏实际报价。"""
    costs=(rng.randrange(15,66,5),rng.randrange(30,126,5))
    metal=rng.choice((5,10,15,20))
    menu: list[Quote]=[]
    for uid in range(count):
        kind=rng.randint(1,2)
        menu.append(Quote(uid,kind,rng.randint(1,100),costs[kind-1],metal if kind==2 else 0))
    return menu,Budget(rng.randint(0,240),rng.randint(-10,15),rng.randint(0,60),rng.choice((0,0,5,10,20)))


def evaluate(w: list[int],seed: int,size: int,far_percent: int) -> dict[str,object]:
    if not 0<=far_percent<=100 or size<2:
        raise ValueError("invalid evaluation split")
    rng=Random(seed)
    gains: list[int]=[]
    diffs: dict[str,list[int]]={"id":[],"cheapest":[],"ratio":[]}
    empty=0
    for _ in range(size):
        menu,b=sample(rng,rng.randint(2,8))
        chosen=plan(menu,b,w)
        empty+=int(not chosen)
        values=[gain(q,rng.randint(60,100),rng.randrange(100)<far_percent,rng.getrandbits(32)) for q in menu]
        result=sum(values[i] for i in chosen)
        gains.append(result)
        for name,key in (("id",lambda q:q.unit),("cheapest",lambda q:q.cost),
                         ("ratio",lambda q:-w[slot(q)]/q.cost)):
            other=greedy(menu,b,key)
            diffs[name].append(result-sum(values[i] for i in other))
    comparisons={k:dict(gain=mean(d),halfwidth=1.96*stdev(d)/size**0.5,better=sum(x>0 for x in d),
                        worse=sum(x<0 for x in d),equal=d.count(0)) for k,d in diffs.items()}
    return dict(seed=seed,menus=size,empty=empty,far_percent=far_percent,net_hp=mean(gains),comparisons=comparisons,
                passed=all(comparisons[k]["gain"]>comparisons[k]["halfwidth"] for k in ("id","cheapest")))
