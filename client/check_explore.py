"""在未用于训练的地图上验收压缩包里的 Lua 探路模块。"""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import zipfile

from client.train_explore import HELD, ROOT, inputs, literal, verified
from explore_fit import Field

_BASE_HASH="5a88edd9120ce4c0388a39cb8f14174d8414ed1dabd171e0d0d0e29ec11cef6b"


def module(path: Path,weights: list[int] | None) -> str:
    with zipfile.ZipFile(path) as z:
        source=z.read("PairTrial/PairTrial.lua").decode()
    pieces=source.split("local scout,allowed,openLand=(function()\n")
    if len(pieces)!=2:
        raise ValueError("ambiguous search module")
    body=pieces[1].partition("\nend)()")[0]
    if weights is None:
        if hashlib.sha256(body.encode()).hexdigest()!=_BASE_HASH:
            raise ValueError("baseline changed")
    else:
        prefix="local exploreWeights="+literal(weights)+"\n"
        previous={"dc53e5883686449df97e4f62585c0171fcf617e579cdd1a39222406fca118c98",
                  "a28ed6291cbebebbd32c92f7a26b3a04cac3138735ed726ae0e16d324041a5ec"}
        code=body.removeprefix(prefix)
        if not body.startswith(prefix):
            raise ValueError("missing base weights")
        if hashlib.sha256(code.encode()).hexdigest() in previous:
            return body
        team,_,code=code.partition("\n")
        if team!="local teamWeights=nil":
            if not re.fullmatch(r"local teamWeights=\{-?[0-9]+(?:,-?[0-9]+){5}\}",team):
                raise ValueError("invalid team weights")
            literal(list(map(int,team.split("{")[1][:-1].split(","))))
        prior={"952900d431f015d4ad78b3bf5382ff3f2f84cfac92a241e484b1351e2260b943",
               "8593334154af4b3ce4a8c7332c33444228641a5c4e959f56626824963b9af52b"}
        if (code!=(ROOT/"client/duo_scout.lua").read_text(encoding="utf8")
                and hashlib.sha256(code.encode()).hexdigest() not in prior):
            raise ValueError("packaged model mismatch")
    return body


def check(field: Field,source: str,weights: list[int] | None) -> dict[str,dict[str,int]]:
    plans=[(start,r,sight) for sight in (2,1) for r in range(6) for start in field.starts]
    lines=source.splitlines()
    payload=[str(len(lines)),*lines,f"{field.width} {field.height}"," ".join(map(str,sorted(field.land)))]
    payload.extend(" ".join(map(str,row)) for row in field.near)
    payload.append(str(len(plans)))
    payload.extend(f"{i} {r} {d}" for i,r,d in plans)
    proc=subprocess.run(["texlua",str(ROOT/"client/check_explore.lua")],input="\n".join(payload)+"\n",
                        text=True,capture_output=True,timeout=45)
    if proc.returncode:
        raise ValueError(proc.stdout[-450:]+proc.stderr[-300:])
    summary: dict[str,dict[str,int]]={}
    for (start,r,sight),line in zip(plans,proc.stdout.splitlines(),strict=True):
        actual=list(map(int,line.split(",")))
        expected=field.path(start,weights,r,sight)
        if actual!=expected:
            raise ValueError(f"route mismatch at start {start} rotation {r} sight {sight}")
        pairs,found,cost,land,unique=field.result(actual,sight)
        labels=["normal"] if sight==2 else ["restricted"]
        if r==0 and sight==2:
            labels.append("first_order")
        for label in labels:
            row=summary.setdefault(label,dict(paths=0,pairs=0,found=0,cost=0,land=0,unique=0,steps=0))
            row["paths"]+=1
            row["pairs"]+=pairs
            row["found"]+=found
            row["cost"]+=cost
            row["land"]+=land
            row["unique"]+=unique
            row["steps"]+=len(actual)-1
    return summary


def run(game: Path,model: Path,baseline: Path,archive: Path,target: Path) -> None:
    if target.resolve().parent!=(ROOT/"runs").resolve() or target.exists() or target.suffix!=".json":
        raise ValueError("new report in runs required")
    w=verified(game,model)
    old,new=module(baseline,None),module(archive,w)
    data: dict[str,object]={}
    for name,args in inputs(game,HELD).items():
        field=Field(*args)
        data[name]=dict(before=check(field,old,None),after=check(field,new,w))
    files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (baseline,archive,model)}
    result=dict(scope="local-land-search-only",game_matches=0,files=files,steps_limit=64,held=data)
    with target.open("x",encoding="utf8") as out:
        json.dump(result,out,indent=2)
    print(json.dumps(result))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("game","model","baseline","archive","target"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    run(args.game,args.model,args.baseline,args.archive,args.target)
