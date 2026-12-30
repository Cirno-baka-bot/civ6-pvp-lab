"""在相同观察和移动菜单下对照双兵路径，先评估再决定是否录用权重。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from client import check_explore,train_team,train_explore
from team_fit import TeamField

ROOT=train_team.ROOT
EXTRA=("DLC/Expansion2/Maps/EarthMaps/TSLMediterraneanLarge_XP2.Civ6Map",)


def _distant(field: TeamField,trace: list[int],radius: int) -> tuple[int,int]:
    """事后按双方初始位置的最短可见路径统计，两个起点属于同一方。"""
    # A target is distant only if neither friendly unit can reveal it within 16 steps.
    reached=set(trace[:2])
    frontier=reached.copy()
    for _ in range(16):
        frontier={j for i in frontier for j in field.routes[i]}-reached
        reached.update(frontier)
    distance_group=field.targets[trace[0]]-{j for i in reached for j in field.view[radius][i]}
    seen={j for i in trace for j in field.view[radius][i]}
    return len(distance_group),len(distance_group&seen)


def compare(field: TeamField,weights: list[int],source: str) -> dict[str,dict[str,int]]:
    plans=[(i,r,s,field.partner(i,r),b) for s in (1,2) for i in field.starts if field.targets[i]
           for r in range(6) for b in (1,2)]
    if not plans:
        raise ValueError("no reachable pairs")
    lines=source.splitlines()
    payload=[str(len(lines)),*lines,f"{field.width} {field.height}"," ".join(map(str,sorted(field.land)))]
    payload.extend(" ".join(map(str,row)) for row in field.near)
    payload.append(str(len(plans)))
    payload.extend(" ".join(map(str,p)) for p in plans)
    args=["texlua",str(ROOT/"client/check_explore.lua"),"team"]
    if "\nlocal teamWeights={" in source:
        args.append("packed")
    proc=subprocess.run(args,input="\n".join(payload)+"\n",
                        text=True,capture_output=True,timeout=90)
    if proc.returncode:
        raise ValueError(proc.stdout[-450:]+proc.stderr[-300:])
    groups: dict[str,Counter[str]]={"normal":Counter(),"restricted":Counter()}
    for (i,r,s,_,b),line in zip(plans,proc.stdout.splitlines(),strict=True):
        actual=list(map(int,line.split(",")))
        if actual!=field.walk(i,weights,r,s,b):
            raise ValueError(f"team route mismatch at {i} rotation {r} sight {s} group {b}")
        pairs,hits,cost,land=field.assess(actual,s,b)
        distant,located=_distant(field,actual,s)
        groups["normal" if s==2 else "restricted"].update(
            paths=1,pairs=pairs,hits=hits,cost=cost,land=land,unique=len(set(actual)),
            distant=distant,located=located,repeats=len(actual)-len(set(actual)))
    return {key:dict(value) for key,value in groups.items()}


def evaluate(game: Path,explore: Path,archive: Path,model: Path,target: Path,dispersed: bool,extra: bool) -> None:
    if target.resolve().parent!=(ROOT/"runs").resolve() or target.exists() or target.suffix!=".json":
        raise ValueError("new runs/ report required")
    before=train_explore.verified(game,explore)
    after=train_team.verified(game,model,explore,dispersed)
    installed=check_explore.module(archive,before)
    prefix="local exploreWeights="+train_explore.literal(before)+"\n"
    if not installed.startswith(prefix):
        raise ValueError("unexpected source")
    embedded="\nlocal teamWeights={" in installed
    if embedded:
        marker="local teamWeights="+train_explore.literal(after)+"\n"
        if not installed.startswith(prefix+marker):
            raise ValueError("unexpected packaged team weights")
        candidate=installed
        installed=prefix+"local teamWeights=nil\n"+candidate[len(prefix+marker):]
    else:
        candidate="local exploreWeights="+train_explore.literal(after)+"\n"+installed[len(prefix):]
    totals: dict[str,dict[str,Counter[str]]]={key:{"normal":Counter(),"restricted":Counter()}
                                             for key in ("baseline","candidate")}
    results: dict[str,dict[str,dict[str,dict[str,int]]]]={}
    for name,args in train_explore.inputs(game,EXTRA if extra else train_explore.HELD).items():
        field=TeamField(*args)
        results[name]=dict(baseline=compare(field,before,installed),candidate=compare(field,after,candidate))
        for mode,rows in results[name].items():
            for sight,values in rows.items():
                totals[mode][sight].update(values)
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (explore,archive,model)}
    report=dict(scope="team-search-offline",games=0,candidate_in_memory=not embedded,files=hashes,dispersed=dispersed,
                totals=totals,by_map=results)
    with target.open("x",encoding="utf8") as out:
        json.dump(report,out,indent=2)
    print(json.dumps(totals))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("game","explore","archive","model","target"):
        parser.add_argument(key,type=Path)
    parser.add_argument("--dispersed",action="store_true")
    parser.add_argument("--extra",action="store_true")
    args=parser.parse_args()
    evaluate(args.game,args.explore,args.archive,args.model,args.target,args.dispersed,args.extra)
