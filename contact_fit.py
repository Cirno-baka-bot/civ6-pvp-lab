"""用本席的近战候选进行局部换边学习。一次接战最多双方各行动一手。"""
from collections.abc import Callable
from functools import lru_cache
from random import Random
from typing import NamedTuple

from code_probe import Q,_surviving_hp,wound_q8
from strike_fit import bins,outcomes,reference

WOUND=(0,)+tuple(wound_q8(i) for i in range(1,101))
SCALE=2**32
WIDTH=10
ORDER="unit"
GREEDY="greedy"
Policy=list[int] | str


class Strike(NamedTuple):
    actor: int
    target: int
    health: int
    enemy: int
    delta: int
    kill: int
    loss: int


@lru_cache(maxsize=1)
def _joint() -> list[int]:
    return reference()


@lru_cache(maxsize=16384)
def chances(a: int,b: int,delta: int) -> tuple[int,int]:
    if not 1<=a<=100 or not 1<=b<=100 or not -10<=delta<=10:
        raise ValueError("outside contact preview")
    hit,counter=bins(delta*Q)
    if b>max(hit) and a>max(counter):
        return 0,0
    result=outcomes(a,b,delta*Q)
    weights=_joint()
    return (sum(n for n,t in zip(weights,result) if t==1),
            sum(n for n,t in zip(weights,result) if t==2))


def features(row: Strike,menu: list[Strike]) -> tuple[int,...]:
    ally=next((s for s in menu if s.target==row.target and s.actor!=row.actor),None)
    other=next((s for s in menu if s.actor==row.actor and s.target!=row.target),None)
    return (row.kill*1000//SCALE,row.loss*1000//SCALE,row.health*10,row.enemy*10,row.delta*100,
            1000 if ally else 0,ally.health*10 if ally else 0,1000 if other else 0,
            other.enemy*10 if other else 0,other.kill*1000//SCALE if other else 0)


def select(menu: list[Strike],policy: Policy) -> Strike | None:
    """输入按本方、对方单位编号排序。保留原近战的非负即时净击杀约束。"""
    valid=[r for r in menu if r.kill>=r.loss]
    if not valid:
        return None
    if policy==ORDER:
        return max(valid,key=lambda r:(-r.actor,r.kill-r.loss))
    if policy==GREEDY:
        return max(valid,key=lambda r:r.kill-r.loss)
    if not isinstance(policy,list) or len(policy)!=WIDTH:
        raise ValueError("unknown contact policy")
    def score(row: Strike) -> int:
        return sum(w*x for w,x in zip(policy,features(row,menu),strict=True))
    return max(valid,key=score)


class Setup(NamedTuple):
    hp: tuple[int,int,int,int]
    absent: int
    rolls: tuple[int,...]


def arena(seed: int) -> Setup:
    """四条对位边全部存在或少一条。行动者看不到未来的抽样结果。"""
    rng=Random(seed)
    lower=15 if seed%4<2 else 45
    return Setup((rng.randint(lower,100),rng.randint(lower,100),
                  rng.randint(lower,100),rng.randint(lower,100)),
                 rng.randrange(4) if seed%2 else -1,tuple(rng.getrandbits(32) for _ in range(4)))


def resolve(own: int,enemy: int,word: int) -> tuple[int,int]:
    """每次近战内部使用两次连续抽样，攻防战力取交手前的值。"""
    hit,counter=bins(WOUND[enemy]-WOUND[own])
    second=(1103515245*word+12345)%SCALE
    return _surviving_hp(own,enemy,hit[(word>>16)*12>>16],counter[(second>>16)*12>>16])


Trace=Callable[[int,list[Strike],Strike | None,tuple[int,int] | None],None]


def bout(start: Setup,first: Policy,second: Policy,trace: Trace | None=None,*,round_delta: bool=False) -> int:
    """先手先造成阵亡为正，反击同样有效。无阵亡记零，未外推后续战局。"""
    hp=[list(start.hp[:2]),list(start.hp[2:])]
    for side,model in enumerate((first,second)):
        used: set[int]=set()
        for step in range(2):
            menu: list[Strike]=[]
            for i,a in enumerate(hp[side]):
                if i in used:
                    continue
                for j,b in enumerate(hp[1-side]):
                    if (2*i+j if not side else 2*j+i)==start.absent:
                        continue
                    d=((WOUND[b]-WOUND[a]+128)//Q if round_delta else
                       (20*Q-WOUND[a]+128)//Q-(20*Q-WOUND[b]+128)//Q)
                    menu.append(Strike(i,j,a,b,d,*chances(a,b,d)))
            pick=select(menu,model)
            if pick is None:
                if trace:
                    trace(side,menu,None,None)
                break
            i,j=pick.actor,pick.target
            used.add(i)
            a,b=resolve(pick.health,pick.enemy,start.rolls[2*side+step])
            if trace:
                trace(side,menu,pick,(a,b))
            if a==0 or b==0:
                return (1-2*side)*(1 if b==0 else -1)
            hp[side][i],hp[1-side][j]=a,b
    return 0


def paired(start: Setup,model: Policy,opponent: Policy) -> tuple[int,int]:
    return bout(start,model,opponent),-bout(start,opponent,model)


def fit(epochs: int=32,batch: int=160) -> dict[str,object]:
    """从零权重出发，按局部胜负比较对称扰动，由新样本决定是否接纳。"""
    if not 1<=epochs<=64 or not 4<=batch<=512 or batch%4:
        raise ValueError("bad training split")
    rng=Random(932117)
    parent=[0]*WIDTH
    history: list[dict[str,object]]=[]
    games=0
    for epoch in range(epochs):
        start=2100000+4*epoch*batch
        cases=[arena(n) for n in range(start,start+batch)]
        scale=24 if epoch<epochs//2 else 8
        choices: list[list[int]]=[]
        for _ in range(3):
            shift=[rng.randint(-scale,scale) for _ in range(WIDTH)]
            choices.extend([[w+s*x for w,x in zip(parent,shift)] for s in (-1,1)])
        margins=[sum(sum(paired(c,child,parent)) for c in cases) for child in choices]
        games+=2*len(choices)*batch
        best=margins.index(max(margins))
        confirm=0
        if margins[best]>0:
            confirm=sum(sum(paired(arena(n),choices[best],parent)) for n in range(start+batch,start+4*batch))
            games+=6*batch
            if confirm>0:
                parent=choices[best]
        history.append(dict(start=start,margins=margins,selected=best,rematch=confirm))
    return dict(weights=parent,epochs=epochs,batch=batch,history=history,local_bouts=games,games=0)
