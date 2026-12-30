"""战士首次晋升的局部训练。只比较已经决定晋升时游戏给出的两种选择。"""
import argparse
from collections.abc import Iterator
import hashlib
import json
from pathlib import Path
from random import Random
from statistics import mean,stdev
from typing import NamedTuple
from xml.etree import ElementTree as ET

from client.train_contact import ROOT
from code_probe import Q,verify_inputs,wound_q8,_surviving_hp
from strike_fit import bins

PROMOTION="Base/Assets/UI/Popups/UnitPromotionPopup.lua"
POPUP_SHA="16cfe965049babb1d82a63a42a6cfc1c93e5dba68e417ba276c669e8186b099b"
FILES={
    PROMOTION:POPUP_SHA,
    "Base/Assets/Gameplay/Data/UnitPromotions.xml":"f4f842dae32489b4cf97b5fb85f467c1948cf0bd9ae9a0c5f1d68afa98927430",
    "Base/Assets/Gameplay/Data/GlobalParameters.xml":"c3077c9149d5b4765088a27121390f63f47c74ac60133a0f297ad4caad686afc",
}
WOUND=(0,)+tuple(wound_q8(i) for i in range(1,101))
TRAIN=3100000


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(game: Path) -> dict[str,str]:
    verify_inputs(game)
    for key,expected in FILES.items():
        if sha(game/key)!=expected:
            raise ValueError("changed promotion input "+key)
    mod=game.parent.parent/"workshop/content/289070/3804214074/InGame/NewHotKeys/NewUnitOperation.lua"
    if sha(mod)!="ea013861ecd1a1ff703009fc0ab8dfaf4ecf8dd64c44aa3b755cfe4716fb65eb":
        raise ValueError("changed MPT promotion shortcut")
    units=game/"Base/Assets/Gameplay/Data/Units.xml"
    db=ET.parse(units)
    for name,fields in (("WARRIOR",{"Combat":"20","PromotionClass":"PROMOTION_CLASS_MELEE"}),
                        ("ARCHER",{"RangedCombat":"25","Range":"2","PromotionClass":"PROMOTION_CLASS_RANGED"})):
        row=db.find(f"./Units/Row[@UnitType='UNIT_{name}']")
        if row is None or any(row.get(k)!=v for k,v in fields.items()):
            raise ValueError("unit profile changed")
    return {**FILES,"shortcut":sha(mod),"units":sha(units),
            **{p:sha(ROOT/p) for p in ("client/train_veteran.py","code_probe.py","strike_fit.py")}}


class Situation(NamedTuple):
    hp: int
    target: int
    archers: int
    shots: tuple[int,...]
    melee: int


def cases(seed: int,size: int,rate: int) -> Iterator[Situation]:
    if not 0<=rate<=100 or size<=0 or size%4:
        raise ValueError("bad threat distribution")
    rng=Random(seed)
    for i in range(size):
        hp,enemy,count=rng.randint(1,99),rng.randint(1,100),i%4
        rolls=tuple(rng.getrandbits(16) for _ in range(count))
        shots=tuple(word for word in rolls if rng.randrange(100)<rate)
        yield Situation(hp,enemy,count,shots,rng.getrandbits(32))


def index(hp: int,target: int,archers: int) -> int:
    if not 1<=hp<=99 or not 1<=target<=100 or not 0<=archers<=3:
        raise ValueError("outside veteran training")
    return 50*archers+10*((hp-1)//20)+(target-1)//10


def score(case: Situation,shield: bool) -> int:
    """已有预览模型的简化战斗。无支援、地形或其他战力修正。"""
    hp=min(100,case.hp+50)
    for word in case.shots:
        delta=(25-20-(10 if shield else 0))*Q+WOUND[hp]
        hp-=bins(delta)[0][word*12>>16]
        if hp<=0:
            return -1
    melee=(0 if shield else 7)*Q+WOUND[case.target]-WOUND[hp]
    hit,counter=bins(melee)
    word=case.melee
    other=(word*1103515245+12345)%2**32
    a,b=_surviving_hp(hp,case.target,hit[(word>>16)*12>>16],counter[(other>>16)*12>>16])
    return 1 if not b else -1 if not a else 0


def fit(seed: int,size: int) -> str:
    """按可见信息分组，以相同来箭和反击抽样比较两项，平分时取第一个。"""
    gain=[0]*200
    for c in cases(seed,size,75):
        gain[index(c.hp,c.target,c.archers)]+=score(c,True)-score(c,False)
    return "".join("1" if v>0 else "0" for v in gain)


def evaluate(model: str,seed: int,size: int,rate: int) -> dict[str,object]:
    if len(model)!=200 or set(model)-set("01"):
        raise ValueError("bad veteran policy")
    actual: list[int]=[]
    cry: list[int]=[]
    shield: list[int]=[]
    chosen=0
    for c in cases(seed,size,rate):
        i=index(c.hp,c.target,c.archers)
        cry.append(score(c,False))
        shield.append(score(c,True))
        chosen+=int(model[i])
        actual.append((cry[-1],shield[-1])[int(model[i])])
    def compare(other: list[int]) -> dict[str,float]:
        d=[(a-b)*0.5 for a,b in zip(actual,other,strict=True)]
        return dict(baseline=0.5+mean(other)*0.5,gain=mean(d),halfwidth=1.96*stdev(d)/size**0.5)
    results=[compare(cry),compare(shield)]
    return dict(seed=seed,size=size,shot_percent=rate,tortoise=chosen,score=0.5+mean(actual)*0.5,
                kills=actual.count(1),deaths=actual.count(-1),ties=actual.count(0),
                vs_battlecry=results[0],vs_tortoise=results[1],
                passed=all(d["gain"]>d["halfwidth"] for d in results))


def run(game: Path,out: Path) -> None:
    if out.exists() or out.resolve().parent!=(ROOT/"runs").resolve() or out.suffix!=".json":
        raise ValueError("new runs/*.json required")
    source=inputs(game)
    policy=fit(TRAIN,131072)
    test=[evaluate(policy,seed,65536,rate) for seed,rate in ((3400000,100),(3500000,50))]
    stress=evaluate(policy,3600000,32768,0)
    if inputs(game)!=source:
        raise ValueError("inputs changed")
    report=dict(scope="warrior-first-promotion",games=0,training_cases=131072,seed=TRAIN,policy=policy,
                sources=source,tests=test,no_shots=stress,passed=all(r["passed"] for r in test))
    with out.open("x",encoding="utf8") as f:
        json.dump(report,f,indent=2)
    print(sha(out),policy,test,stress)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    run(args.game,args.output)
