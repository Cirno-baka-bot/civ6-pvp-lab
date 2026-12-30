"""独立种子换边对照，逐次核对候选的 Lua 选人、选靶和出手概率。"""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean,stdev
import subprocess
from tempfile import TemporaryDirectory

from client.strike_pack import module as strike_module
from client.train_contact import ROOT,load_weights,module
from code_probe import Q,_surviving_hp
from contact_fit import GREEDY,ORDER,Strike,arena,bout
from strike_fit import bins

TEST=2300000
REPEAT=2400000


def lua_check(weights: list[int],support: list[int]) -> str:
    return ("local strike=(function()\n"+strike_module(support)+"\nend)()\n"+
            "local rank=(function()\n"+module(weights)+"\nend)()\n"+"""
local count=0
for line in io.lines() do
    local menu={}
    local wanted=tonumber(line:match("^(%d+)"))
    for segment in line:gmatch(":([^:]+)") do
        local v={}
        for value in segment:gmatch("%-?%d+") do v[#v+1]=tonumber(value) end
        local i,j,a,b,d,taken,dealt,k,l=table.unpack(v)
        local r=assert(strike.estimate(a,b,d,taken,dealt))
        assert(r.kill==k and r.loss==l,line)
        r.actor,r.enemy,r.health,r.hp,r.delta=i,j,a,b,d
        menu[#menu+1]=r
    end
    local choice=rank(menu)
    assert((choice and 1+choice.actor*2+choice.enemy or 0)==wanted,line)
    count=count+1
end
print(count)
""")


def encode(menu: list[Strike],pick: Strike | None) -> str:
    line=str(0 if pick is None else 1+pick.actor*2+pick.target)
    for i,j,a,b,d,k,l in menu:
        hit,counter=bins(d*Q)
        x,y=_surviving_hp(a,b,hit[6],counter[6])
        line+=f":{i},{j},{a},{b},{d},{a-x},{b-y},{k},{l}"
    return line


def summarize(samples: list[tuple[int,int]]) -> dict[str,int | float]:
    values=[r for pair in samples for r in pair]
    scores=[0.5+sum(pair)/4 for pair in samples]
    return dict(pairs=len(samples),wins=values.count(1),losses=values.count(-1),ties=values.count(0),
                score=mean(scores),halfwidth=1.96*stdev(scores)/len(scores)**0.5,
                better=sum(a+b>0 for a,b in samples),worse=sum(a+b<0 for a,b in samples))


def compare(weights: list[int],support: list[int],start: int,pairs: int,round_delta: bool) -> dict[str,object]:
    if start<TEST or pairs<8 or pairs%4 or start%4:
        raise ValueError("expected balanced evaluation split")
    with TemporaryDirectory() as folder:
        script=Path(folder)/"rank.lua"
        script.write_text(lua_check(weights,support),encoding="utf8")
        batch: list[str]=[]
        checked=0
        def flush() -> None:
            nonlocal checked
            if not batch:
                return
            result=subprocess.run(["texlua",str(script)],input="\n".join(batch)+"\n",timeout=20,
                                  capture_output=True,text=True)
            if result.returncode or result.stdout.strip()!=str(len(batch)):
                raise ValueError(result.stdout[-300:]+result.stderr[-300:])
            checked+=len(batch)
            batch.clear()

        def trace(side: int,menu: list[Strike],pick: Strike | None,end: tuple[int,int] | None) -> None:
            if side==candidate:
                batch.append(encode(menu,pick))
                if len(batch)>=4096:
                    flush()

        output: dict[str,dict[str,dict[str,int | float]]]={}
        for opponent in (ORDER,GREEDY):
            scores: dict[str,list[tuple[int,int]]]={"all":[]}
            for seed in range(start,start+pairs):
                entry=arena(seed)
                candidate=0
                first=bout(entry,weights,opponent,trace,round_delta=round_delta)
                candidate=1
                second=-bout(entry,opponent,weights,trace,round_delta=round_delta)
                key=("wide" if seed%4<2 else "upper")+("_open" if seed%2==0 else "_partial")
                scores["all"].append((first,second))
                scores.setdefault(key,[]).append((first,second))
            output[opponent]={k:summarize(v) for k,v in scores.items()}
        flush()
    ok=all(t["all"]["score"]-t["all"]["halfwidth"]>0.5 for t in output.values())
    return dict(start=start,pairs=pairs,local_bouts=pairs*4,games=0,results=output,
                round_delta=round_delta,checked=checked,passed=ok)


def run(game: Path,model: Path,target: Path) -> None:
    if target.exists() or target.resolve().parent!=(ROOT/"runs").resolve() or target.suffix!=".json":
        raise ValueError("expected new runs/*.json")
    digest=hashlib.sha256(model.read_bytes()).hexdigest()
    weights=load_weights(game,model)
    support=json.loads((ROOT/"runs/strike-01.json").read_text())["support"]
    evaluation=compare(weights,support,TEST,8192,False)
    print(evaluation["results"],flush=True)
    repeat=compare(weights,support,REPEAT,16384,True) if evaluation["passed"] else None
    if repeat:
        print(repeat["results"],flush=True)
    if hashlib.sha256(model.read_bytes()).hexdigest()!=digest:
        raise ValueError("model changed")
    report=dict(model_sha256=digest,check_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                evaluation=evaluation,repeat=repeat,games=0)
    with target.open("x",encoding="utf8") as stream:
        json.dump(report,stream,indent=2)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("game","model","target"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    run(args.game,args.model,args.target)
