"""在固定有效战力差的额外留出集，逐箭重排并累加期望击杀。"""
import argparse
import json
from pathlib import Path
from random import Random
import subprocess
from tempfile import TemporaryDirectory

from client.volley_pack import ROOT, lua_rank, verified_weights
from volley_fit import options, sample

Menu=tuple[tuple[int,...],tuple[tuple[int | None,...],...]]


def fresh(count: int) -> list[Menu]:
    seen: set[str]=set()
    selected: list[Menu]=[]
    for seed,size,shooters in ((617201,6000,0),(617202,1200,2),(617203,1200,3),(617204,count,0)):
        rng=Random(seed)
        for index in range(size):
            while True:
                menu=sample(rng,shooters or 2+index%2)
                if repr(menu) not in seen:
                    break
            seen.add(repr(menu))
            if seed==617204:
                selected.append(menu)
    return selected


def play(menus: list[Menu],weights: list[float]) -> list[tuple[float,float]]:
    rows: list[str]=[]
    for hp,grid in menus:
        items=[f"{{unit={i},target={j},hp={hp[j]},delta={d}}}" for i,j,d in options(hp,grid)]
        rows.append("{"+",".join(items)+"}")
    script="\n".join((lua_rank(weights),"local menus={",",\n".join(rows),"}",
                       (ROOT/"client/eval_volley.lua").read_text(encoding="utf8")))
    with TemporaryDirectory() as folder:
        path=Path(folder)/"full.lua"
        path.write_text(script,encoding="utf8")
        result=subprocess.run(["texlua",str(path)],timeout=45,capture_output=True,text=True)
        if result.returncode:
            raise ValueError(f"Lua failure {result.stdout[-300:]} {result.stderr[-300:]}")
    values: list[tuple[float,float]]=[]
    for i,(line,menu) in enumerate(zip(result.stdout.splitlines(),menus,strict=True),1):
        row,x,y=line.split()
        a,b=float(x),float(y)
        if int(row)!=i or not 0<=a<=len(menu[1]) or not 0<=b<=len(menu[1]):
            raise ValueError("bad expectation")
        values.append((a,b))
    return values


def summarize(values: list[tuple[float,float]]) -> dict[str,int | float]:
    gains=[b-a for a,b in values]
    return dict(count=len(values),greedy=sum(a for a,_ in values)/len(values),
                trained=sum(b for _,b in values)/len(values),better=sum(x>1e-8 for x in gains),
                worse=sum(x< -1e-8 for x in gains),tied=sum(abs(x)<=1e-8 for x in gains))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("model",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    if args.target.exists() or args.target.resolve().parent!=(ROOT/"runs").resolve():
        parser.error("new output in runs/ required")
    weights=verified_weights(args.game,args.model)
    menus=fresh(2048)
    values=play(menus,weights)
    report=dict(scope="fixed strength and reachability only",games=0,
                two=summarize(values[::2]),three=summarize(values[1::2]))
    print(json.dumps(report))
    with args.target.open("x",encoding="utf8") as out:
        json.dump(dict(report=report,cases=list(zip(menus,values,strict=True))),out)
