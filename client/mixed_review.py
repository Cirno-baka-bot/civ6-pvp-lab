"""用不同伤势与兵种复验冻结权重，从旧局菜单规模估计适用上限。"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from client.field_audit import report
from client.mixed_pack import _module
from client.train_mixed import _evaluate,_program,_RUNS,_TYPES
from client.train_economy import _verified


def _repeat(source: str,weights: list[int],seed: int,n: int) -> dict[str,object]:
    """固定兵力与可攻击关系，只换双方伤害抽样。只比较先手，后手固定为旧策略。"""
    point="local size,hp,kind,links,words=generate(seed)"
    if source.count(point)!=1 or seed not in (310000310,310000379) or not 1<=n<=65536:
        raise ValueError("unexpected replay case")
    prefix=source.split("local function policy(text)",1)[0]
    fixed=f"local size,hp,kind,links=generate({seed})"
    # Both cases have two shooters and a front. Every generated table has at least three words per seat.
    prefix=prefix.replace(point,fixed+"\n    assert(size==2)\n    local _,_,_,_,words=generate(seed)")
    program=prefix+"\nlocal w={"+",".join(map(str,weights))+"}\n"+"""
for _,model in ipairs({false,w}) do
    local wins,ties,losses=0,0,0
    for i=1,tonumber(arg[1]) do
        local score=duel(360000000+i,model,false)
        if score>0 then wins=wins+1 elseif score<0 then losses=losses+1 else ties=ties+1 end
    end
    print(wins,ties,losses)
end
"""
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"repeat.lua"
        path.write_text(program,encoding="utf8")
        run=subprocess.run(["texlua",str(path),str(n)],text=True,capture_output=True,check=True,timeout=60)
    result: dict[str,object]={}
    for label,line in zip(("original","candidate"),run.stdout.splitlines(),strict=True):
        wins,ties,losses=map(int,line.split())
        if min(wins,ties,losses)<0 or wins+ties+losses!=n:
            raise ValueError("bad repeat result")
        result[label]=dict(wins=wins,ties=ties,losses=losses,score=(wins+ties/2)/n)
    return result


def _coverage() -> dict[str,int]:
    folder=_RUNS/"local-57a/long"
    logs=_verified(folder,_RUNS/"PairDuel-57.zip")
    field=report(folder)
    with (folder/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
        battles={(r[0],r[1],r[4]):r[5:7] for r in csv.reader(stream,skipinitialspace=True)
                 if r[3]=="1:1" and r[1:3] in (["0","1"],["1","0"])}
    shots: set[tuple[str,str]]=set()
    melee: set[tuple[str,str]]=set()
    total=size=possible=certain=0
    for line in logs:
        if not line.startswith("PairTrial: PAIR5|"):
            continue
        row=line.split("|")
        hand=row[2],row[3]
        if row[4]=="preview":
            melee.add(hand)
        if row[4]!="shot":
            continue
        shots.add(hand)
        total+=1
        if row[-1]!="single" or not 2<=int(row[-3])<=5 or not 2<=int(row[-2])<=6:
            continue
        size+=1
        shooter,victim=battles[*hand,row[5]+":"+row[6]]
        if shooter in _TYPES[:2] and victim in _TYPES:
            possible+=1
            certain+=int(row[9]=="65536")
    if total!=field["actions"]["ranged"]:
        raise ValueError("unmatched shots")
    return dict(shots=total,with_melee_hands=len(shots&melee),shape=size,
                at_most=possible,certain_in_subset=certain)


def _stress(game: Path) -> dict[str,object]:
    _module(game)
    raw=(_RUNS/"mixed-59.json").read_bytes()
    model=json.loads(raw)
    source=_program(game)
    if hashlib.sha256(source.encode()).hexdigest()!=model["source_sha256"]:
        raise ValueError("changed test inputs")
    # Only change the initial state. Preserve the two seats' legal masks and damage draws.
    point="local size,hp,kind,links,words=generate(seed)"
    if source.count(point)!=1:
        raise ValueError("changed exercise entry")
    interventions={
        "archers":"for i=1,size do kind[s][i]='UNIT_ARCHER' end",
        "crossbows":"for i=1,size do kind[s][i]='UNIT_CROSSBOWMAN' end",
        "hurt":"for i=1,size+1 do hp[s][i]=1+math.floor((hp[s][i]-15)*35/86) end",
        "full":"for i=1,size+1 do hp[s][i]=100 end",
    }
    outcomes: dict[str,object]={}
    with TemporaryDirectory() as tmp:
        for label,change in interventions.items():
            path=Path(tmp)/(label+".lua")
            path.write_text(source.replace(point,point+"\n    for s=1,2 do "+change+" end"),encoding="utf8")
            score,=_evaluate(path,350000000,8192,[tuple(model["weights"])],None)
            outcomes[label]=dict(wins=score.wins,ties=score.ties,losses=score.losses,
                                 eligible=score.eligible,changed=score.changed,shots=score.shots,**score.metrics())
    repeats={str(seed):_repeat(source,model["weights"],seed,65536) for seed in (310000310,310000379)}
    return dict(source=hashlib.sha256(raw).hexdigest(),start=350000000,pairs_per_condition=8192,
                coverage=_coverage(),conditions=outcomes,repeats=repeats)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    if args.output.exists() or args.output.resolve().parent!=_RUNS or args.output.suffix!=".json":
        parser.error("expected new runs/*.json")
    result=_stress(args.game)
    with args.output.open("x",encoding="utf8") as out:
        json.dump(result,out,indent=2,allow_nan=False)
    print(result)
