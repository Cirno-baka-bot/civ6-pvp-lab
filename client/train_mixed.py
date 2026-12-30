"""仅在固定可攻击关系中训练弓弩、前排混编的射击顺序。"""
import argparse
from contextlib import closing
from dataclasses import asdict,dataclass
import hashlib
import json
from math import sqrt
from pathlib import Path
from random import Random
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

from client import check_exchange,combat_table,strike_pack,volley_pack
from client.first_trial import BODY,ROOT,V58_HEADER,_reference
from code_probe import wound_q8,verify_inputs
from production_probe import DB

_TYPES=("UNIT_ARCHER","UNIT_CROSSBOWMAN","UNIT_WARRIOR","UNIT_HORSEMAN","UNIT_SWORDSMAN","UNIT_MAN_AT_ARMS")
_RUNS=ROOT/"runs"
_BASE=(24,0,0,0,0,0,0,0)


def _program(game: Path) -> str:
    verify_inputs(game)
    body=_reference(V58_HEADER)[BODY]
    weights=check_exchange.verified(game,_RUNS/"volley-refined-01.json",_RUNS/"exchange-single-01.json")
    rank=volley_pack.lua_rank(weights)
    strike=strike_pack.module(json.loads((_RUNS/"strike-01.json").read_bytes())["support"])
    if body.count(rank.encode())!=1 or body.count(strike.encode())!=1:
        raise ValueError("unverified old ranker or melee inputs")
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        units={name:(power,shot,distance) for name,power,shot,distance in db.execute(
            "SELECT UnitType, Combat, RangedCombat, Range FROM Units WHERE Domain='DOMAIN_LAND'")}
    if [units.get(name) for name in _TYPES]!=[(15,25,2),(32,42,2),(20,0,0),(36,0,0),(36,0,0),(45,0,0)]:
        raise ValueError("unit stats or mods changed")
    lines=["local unitNames={"+",".join(json.dumps(name) for name in _TYPES)+"}","local stats={}"]
    for name in _TYPES:
        power,shot,_=units[name]
        lines.append(f"stats.{name}={{{power},{shot}}}")
    lines+=["local wound={"+",".join(str(wound_q8(i)) for i in range(1,101))+"}","local dice={}"]
    steps=combat_table.STEPS
    for i,(start,values) in enumerate(steps):
        stop=steps[i+1][0]-1 if i+1<len(steps) else combat_table.LIMIT
        lines.append("do local hits={"+",".join(map(str,values))+
                     f"}} for q={start},{stop} do dice[q]=hits end end")
    lines+=["local strike=(function()",strike,"end)()",rank,"local decide=(function()",
            (ROOT/"client/mixed_rank.lua").read_text(encoding="utf8"),"end)()",
            (ROOT/"client/mixed_drill.lua").read_text(encoding="utf8")]
    return "\n".join(lines)


@dataclass(frozen=True)
class _Result:
    wins: int
    ties: int
    losses: int
    squares: int
    eligible: int
    changed: int
    shots: int

    @property
    def margin(self) -> int:
        return self.wins-self.losses

    def metrics(self) -> dict[str,float]:
        n=(self.wins+self.losses+self.ties)//2
        half=1.96*sqrt((self.squares-self.margin**2/n)/(n*(n-1)))/4
        return dict(score=0.5+self.margin/(4*n),half95=half)


def _evaluate(script: Path,start: int,n: int,challengers: list[tuple[int,...]],
              old: tuple[int,...] | None) -> list[_Result]:
    if n<2 or start<1 or start+n>=2147483647 or not challengers:
        raise ValueError("invalid paired sample")
    def encode(w: tuple[int,...]) -> str:
        if len(w)!=8 or any(type(x) is not int or abs(x)>256 for x in w):
            raise ValueError("invalid weights")
        return ",".join(map(str,w))
    rival=encode(old) if old is not None else "old"
    cases="".join(f"{start} {n} {encode(w)} {rival}\n" for w in challengers)
    result=subprocess.run(["texlua",str(script)],text=True,input=cases,capture_output=True,timeout=120)
    if result.returncode:
        raise ValueError(result.stdout[-400:]+result.stderr[-400:])
    scores: list[_Result]=[]
    for _,row in zip(challengers,result.stdout.splitlines(),strict=True):
        score=_Result(*map(int,row.split()))
        if (score.wins+score.ties+score.losses!=2*n or min(asdict(score).values())<0 or
                not score.changed<=score.eligible<=score.shots or score.squares>4*n):
            raise ValueError("invalid duel totals")
        scores.append(score)
    return scores


def _fit(game: Path) -> dict[str,object]:
    source=_program(game)
    rng=Random(591105)
    rounds: list[dict[str,object]]=[]
    samples=0
    with TemporaryDirectory() as tmp:
        script=Path(tmp)/"mixed.lua"
        script.write_text(source,encoding="utf8")
        control,=_evaluate(script,301000000,512,[_BASE],None)
        if control.changed or control.margin or control.squares or not control.eligible:
            raise ValueError("baseline differs from old selector")
        current=_BASE
        for epoch in range(12):
            start=302000000+epoch*4096
            scale=12 if epoch<6 else 4
            proposals: list[tuple[int,...]]=[]
            for _ in range(3):
                noise=[rng.randint(-scale,scale) for _ in range(8)]
                proposals.extend(tuple(x+sign*d for x,d in zip(current,noise,strict=True)) for sign in (-1,1))
            scores=_evaluate(script,start,256,proposals,current)
            samples+=2*256*len(scores)
            best=max(range(len(scores)),key=lambda i:scores[i].margin)
            rematch=0
            if scores[best].margin>0:
                repeat,=_evaluate(script,start+256,768,[proposals[best]],current)
                rematch=repeat.margin
                samples+=2*768
                if rematch>0:
                    current=proposals[best]
            rounds.append(dict(start=start,margins=[v.margin for v in scores],rematch=rematch,weights=current))
            print(epoch+1,rematch,current,flush=True)
        checks: list[dict[str,object]]=[]
        passed=True
        for start in (310000000,320000000):
            score,=_evaluate(script,start,8192,[current],None)
            stats=score.metrics()
            passed=passed and stats["score"]-stats["half95"]>0.5
            checks.append(dict(start=start,pairs=8192,**asdict(score),**stats))
    if _program(game)!=source:
        raise ValueError("inputs changed")
    return dict(scope="mixed-fire-window",games=0,weights=current,control=asdict(control),
                source_sha256=hashlib.sha256(source.encode()).hexdigest(),training=samples,
                rounds=rounds,holdouts=checks,passed=passed)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    if args.output.exists() or args.output.resolve().parent!=_RUNS or args.output.suffix!=".json":
        parser.error("new runs/*.json required")
    result=_fit(args.game)
    with args.output.open("x",encoding="utf8") as out:
        json.dump(result,out,indent=2,allow_nan=False)
    print(result["holdouts"],result["passed"])
