"""在可见的步兵与野战加农炮局面，比较立即近战和按原路线走一格。"""
import argparse
from collections import Counter
from contextlib import closing
from functools import cache
import hashlib
import json
from pathlib import Path
from random import Random
import sqlite3
from typing import NamedTuple

from client.combat_table import _battle_rolls, _weighted
from code_probe import Q, _surviving_hp, verify_inputs, wound_q8
from production_probe import DB
from strike_fit import reference

_PAIRS=tuple(reference())
_MASS=2**32
_WOUND=(0,*(wound_q8(i) for i in range(1,101)))
_FOOT=400
_GUN=330
_RULES=[("UNIT_FIELD_CANNON",50,60,2,_GUN),("UNIT_INFANTRY",75,0,0,_FOOT)]


def _verify(game: Path) -> None:
    verify_inputs(game)
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        rows=db.execute("""SELECT UnitType,Combat,RangedCombat,Range,Cost FROM Units
            WHERE UnitType IN ('UNIT_INFANTRY','UNIT_FIELD_CANNON')
            AND Domain='DOMAIN_LAND' AND Bombard=0 ORDER BY UnitType""").fetchall()
        river=db.execute("SELECT Value FROM GlobalParameters WHERE Name='COMBAT_RIVER_DEFENSE'").fetchall()
    if rows!=_RULES or river!=[('5',)]:
        raise ValueError("unexpected pursuit rules")


class _Result(NamedTuple):
    kill: float
    death: float

    @property
    def net(self) -> float:
        return _GUN*self.kill-_FOOT*self.death


class _Trial(NamedTuple):
    features: tuple[int,...]
    attack: _Result
    march: _Result


@cache
def _fire(own: int,gun: int) -> tuple[tuple[int,int],...]:
    """用射手与步兵此时的伤势计算一次射击，保留各档频数。"""
    delta=-15*Q-_WOUND[gun]+_WOUND[own]
    return tuple(_weighted(_battle_rolls(delta)).items())


@cache
def _death(own: int,target: int,others: int) -> float:
    """目标若存活则先开火，其余射手满血。各次远射独立抽样。"""
    if not own:
        return 1.0
    if not (target or others):
        return 0.0
    return sum(weight*_death(max(0,own-hit),0,others-int(not target))
               for hit,weight in _fire(own,target or 100))/65536


@cache
def _exchange(own: int,target: int,delta: int) -> tuple[int,int,tuple[tuple[int,int,int],...]]:
    hits,counters=_battle_rolls(delta),_battle_rolls(-delta)
    outcomes: Counter[tuple[int,int]]=Counter()
    for i,amount in enumerate(_PAIRS):
        a,b=_surviving_hp(own,target,hits[i//12],counters[i%12])
        outcomes[a,b]+=amount
    return (sum(n for (_,b),n in outcomes.items() if b==0),
            sum(n for (a,_),n in outcomes.items() if a==0),
            tuple((a,b,n) for (a,b),n in outcomes.items()))


def _compare(own: int,target: int,delta: int,advance: int,stay: int,move: int) -> _Trial | None:
    """三处威胁数均排除目标。目标与原地相邻，另一条一步路线仍在其两格射程内。"""
    if (not 1<=own<=100 or not 1<=target<=100
            or not all(0<=n<=5 for n in (advance,stay,move))):
        raise ValueError("invalid local positions")
    kill,loss,dist=_exchange(own,target,delta)
    if kill<loss:
        return None
    dead=sum(n*_death(a,b,stay if b else advance) for a,b,n in dist)/_MASS
    features=(own,target,kill,loss,advance,stay,move)
    return _Trial(features,_Result(kill/_MASS,dead),_Result(0,_death(own,target,move)))


type _Point=tuple[int,int]
type _Tree=list[tuple[int,int,int,int]]


def _distance(p: _Point,q: _Point) -> int:
    x,y=p[0]-q[0],p[1]-q[1]
    return max(abs(x),abs(y),abs(x+y))


def _cases(seed: int,count: int,split: str) -> list[_Trial]:
    """平地六角格。留出正后方行军和独立血量，另测过河攻击与五门支援炮。"""
    if count<=0 or split not in ("train","rear","river","dense"):
        raise ValueError("invalid trial split")
    rng=Random(seed)
    near=[(0,1),(-1,1),(0,-1),(1,-1)]
    routes=near if split=="train" else [(-1,0)]
    hp=[a for a in range(1,101) if (a%5==0)==(split!="train")]
    boards: list[list[tuple[int,int,int]]]=[]
    for route in routes:
        points=((1,0),(0,0),route)
        board: list[tuple[int,int,int]]=[]
        for x in range(-3,4):
            for y in range(-3,4):
                distances=[_distance((x,y),p) for p in points]
                if 0<min(distances)<=2:
                    board.append(tuple(int(n<=2) for n in distances))
        boards.append(board)
    rows: list[_Trial]=[]
    for _ in range(3*count):
        own,target=rng.choice(hp),rng.randint(1,100)
        guns=rng.sample(rng.choice(boards),5 if split=="dense" else rng.randrange(5))
        delta=(20 if split=="river" else 25)*Q+_WOUND[target]-_WOUND[own]
        row=_compare(own,target,delta,*(sum(g[i] for g in guns) for i in range(3)))
        if row is not None:
            rows.append(row)
            if len(rows)==count:
                return rows
    raise ValueError("too few eligible cases")


def _learn(rows: list[_Trial]) -> _Tree:
    """用平方误差分裂，叶子按组内两种动作的总净收益决定是否追击。"""
    if not rows:
        raise ValueError("missing training data")
    data=[(r.features,r.attack.net-r.march.net) for r in rows]
    tree: _Tree=[]

    def grow(indices: list[int],depth: int) -> int:
        n=len(indices)
        total=sum(data[i][1] for i in indices)
        node=len(tree)
        tree.append((-1,int(total>0),0,0))
        if depth>=8 or n<64 or all((data[i][1]>0)==(total>0) for i in indices):
            return node
        best=1e-6
        feature,split=-1,0
        for k in range(7):
            group: dict[int,tuple[int,float]]={}
            for i in indices:
                x,y=data[i]
                num,value=group.get(x[k],(0,0.0))
                group[x[k]]=(num+1,value+y)
            size,subtotal=0,0.0
            for v,(num,value) in sorted(group.items()):
                size+=num
                subtotal+=value
                if 32<=size<=n-32:
                    gain=(n*subtotal-size*total)**2/(n*size*(n-size))
                    if gain>best:
                        best,feature,split=gain,k,v
        if feature>=0:
            left=[i for i in indices if data[i][0][feature]<=split]
            right=[i for i in indices if data[i][0][feature]>split]
            tree[node]=(feature,split,grow(left,depth+1),grow(right,depth+1))
        return node

    grow(list(range(len(data))),0)
    return tree


def _predict(tree: _Tree,features: tuple[int,...]) -> bool:
    pos=0
    while True:
        column,value,left,right=tree[pos]
        if column<0:
            return bool(value)
        pos=left if features[column]<=value else right


def _evaluate(rows: list[_Trial],tree: _Tree) -> dict[str,dict[str,float]]:
    report: dict[str,dict[str,float]]={}
    for name in ("march","attack","certain","learned","best"):
        kills,deaths,attacks=0.0,0.0,0
        for r in rows:
            chase=(name=="attack" or name=="certain" and r.features[2]==_MASS
                   or name=="learned" and _predict(tree,r.features)
                   or name=="best" and r.attack.net>r.march.net)
            result=r.attack if chase else r.march
            attacks+=int(chase)
            kills+=result.kill
            deaths+=result.death
        report[name]=dict(attacks=attacks,kills=round(kills,4),deaths=round(deaths,4),
                          net=round((_GUN*kills-_FOOT*deaths)/len(rows),6))
    return report


def _fit(game: Path) -> dict[str,object]:
    _verify(game)
    training=_cases(74000,32768,"train")
    tree=_learn(training)
    held={name:_evaluate(_cases(74100+i,8192,name),tree)
          for i,name in enumerate(("rear","river","dense"))}
    passed=all(row["learned"]["net"]>max(row[k]["net"] for k in ("attack","certain","march"))
               for row in held.values())
    return dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),train=len(training),
                test_each=8192,tree=tree,held=held,passed=passed)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_fit(parser.parse_args().game),indent=2))
