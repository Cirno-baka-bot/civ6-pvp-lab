"""让导出的 Lua 在留出地形上逐步选格，核对两个权重方案。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

from border_fit import Border
from client import check_explore, train_border, train_explore
from client.train_border import HELD, ROOT


def shortest(field: Border,start: int,rival: int) -> int | None:
    """只供考后分析。已知目标位置时到首次可见的最短路。"""
    home=field.owners.get(start,-1)
    queue=[(start,0)]
    visited={start}
    for i,depth in queue:
        if any(field.cities.get(p)==rival for p in field.views[i]):
            return depth
        for j in field.field.routes[i]:
            if (j not in visited and j not in field.cities
                    and field.owners.get(j,-1) in (-1,home,rival)):
                queue.append((j,depth+1))
                visited.add(j)
    return None


def check(field: Border,script: str,weights: list[int]) -> dict[str,dict[str,int]]:
    """同一通行条件。地图数据只供假接口按当前可见性作答。"""
    train_border.literal(weights)
    f=field.field
    lines=script.splitlines()
    payload=[str(len(lines)),*lines,f"{f.width} {f.height}"," ".join(map(str,weights))]
    for items in (field.owners,field.cities):
        payload.append(" ".join(f"{key} {value}" for key,value in items.items()))
    payload.append(" ".join(map(str,sorted(f.land))))
    payload.extend(" ".join(map(str,row)) for row in f.near)
    plans=[(i,rival,radius,rotation) for i,rival in field.tests
           for radius in (2,1) for rotation in range(6)]
    payload.append(str(len(plans)))
    payload.extend(f"{i} {rotation} {radius} {rival} {index%2}"
                   for index,(i,rival,radius,rotation) in enumerate(plans))
    proc=subprocess.run(["texlua",str(ROOT/"client/check_explore.lua"),"border"],
                        input="\n".join(payload)+"\n",text=True,capture_output=True,timeout=30)
    if proc.returncode:
        raise ValueError(proc.stdout[-450:]+proc.stderr[-300:])
    summary={k:dict(tests=0,found=0,cost=0,steps=0) for k in ("fixed","normal","restricted","beyond_two")}
    for (start,other,radius,rotation),line in zip(plans,proc.stdout.splitlines(),strict=True):
        actual=list(map(int,line.split(",")))
        if not actual or actual[0]!=start or len(actual)>13:
            raise ValueError("invalid search trace")
        home=field.owners.get(start,-1)
        for j,pos in enumerate(actual):
            if j and (pos not in f.routes[actual[j-1]] or pos in field.cities
                      or field.owners.get(pos,-1) not in (-1,home,other)):
                raise ValueError("unavailable movement")
            view=field.views[pos] if radius==2 else {pos,*f.near[pos]}
            hit=any(field.cities.get(p)==other for p in view)
            if hit and j!=len(actual)-1:
                raise ValueError("search continued after sighting")
        labels=["normal" if radius==2 else "restricted"]
        if radius==2 and rotation==0:
            expected,observed=field.route(start,other,weights)
            if actual!=expected or hit!=observed:
                raise ValueError(f"border route mismatch at {start} against {other}")
            labels.append("fixed")
            distance=shortest(field,start,other)
            if distance is not None and distance>2:
                labels.append("beyond_two")
        for label in labels:
            row=summary[label]
            row["tests"]+=1
            row["found"]+=int(hit)
            row["steps"]+=len(actual)-1
            row["cost"]+=len(actual)-1 if hit else 13
    return summary


def run(game: Path,explore: Path,border: Path,archive: Path,target: Path) -> None:
    if target.resolve().parent!=(ROOT/"runs").resolve() or target.exists() or target.suffix!=".json":
        raise ValueError("new report in runs required")
    base=train_explore.verified(game,explore)
    trained=train_border.verified(game,border,explore)
    script=check_explore.module(archive,base)
    with zipfile.ZipFile(archive) as z:
        body=z.read("PairTrial/PairTrial.lua").decode()
    if body.count("local borderWeights=")!=1 or "\nlocal borderWeights="+train_border.literal(trained)+"\n" not in body:
        raise ValueError("border profile mismatch")
    data: dict[str,dict[str,dict[str,dict[str,int]]]]={}
    for name,args in train_border.fields(game,HELD).items():
        field=Border(*args)
        data[name]=dict(before=check(field,script,base+[0,0]),after=check(field,script,trained))
    files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (archive,border,explore)}
    result=dict(scope="border-search-only",game_matches=0,files=files,steps_limit=12,held=data)
    with target.open("x",encoding="utf8") as out:
        json.dump(result,out,indent=2)
    print(json.dumps({case:{model:{key:sum(m[model][case][key] for m in data.values())
                      for key in ("tests","found","steps","cost")} for model in ("before","after")}
                      for case in ("fixed","normal","restricted","beyond_two")}))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("game","explore","border","archive","target"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    run(args.game,args.explore,args.border,args.archive,args.target)
