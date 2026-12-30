"""换边评估新旧策略，用导出的 Lua 逐步核对菜单选择。"""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean,stdev
import subprocess
from tempfile import TemporaryDirectory

from client.train_exchange import ROOT,source
from client.volley_pack import lua_rank,verified_weights
from code_probe import DLL_SHA256,MOD_DIGESTS
from exchange_fit import exchange


def compare(old: list[float],new: list[float],start: int=900000,pairs: int=8192) -> dict[str,object]:
    if start<900000 or pairs<8 or pairs%4:
        raise ValueError("use balanced holdout blocks")
    policies=[old,new]
    script="local model={}\n"+"\n".join(
        f"model[{i}]=(function()\n"+lua_rank(w)+"\nreturn selectShot end)()" for i,w in enumerate(policies))
    script+="""
local count=0
for line in io.lines() do
    local m,i,j=line:match("^(%d+) (%d+) (%d+) ")
    local rows={}
    for a,b,h,d in line:gmatch(":(%d+),(%d+),(%d+),(%-?%d+)") do
        rows[#rows+1]={unit=tonumber(a),target=tonumber(b),hp=tonumber(h),delta=tonumber(d)}
    end
    local selected=model[tonumber(m)](rows)
    assert(selected.unit==tonumber(i) and selected.target==tonumber(j),line)
    count=count+1
end
print(count)
"""
    with TemporaryDirectory() as tmp:
        code=Path(tmp)/"probe.lua"
        code.write_text(script,encoding="utf8")
        batch: list[str]=[]
        checked=0
        def flush() -> None:
            nonlocal checked
            result=subprocess.run(["texlua",str(code)],input="\n".join(batch)+"\n",text=True,
                                  timeout=30,capture_output=True)
            if result.returncode or result.stdout.strip()!=str(len(batch)):
                raise ValueError(result.stdout[-400:]+result.stderr[-250:])
            checked+=len(batch)
            batch.clear()

        def trace(turn: int,seat: int,rows: list[tuple[int,int,int,int]],pick: int,hit: int) -> None:
            i,j=rows[pick][:2]
            batch.append(f"{int(seat==challenger)} {i} {j} "+"".join(f":{a},{b},{h},{d}" for a,b,h,d in rows))
            if len(batch)>=10000:
                flush()

        results: dict[str,list[tuple[int,int]]]={"all":[]}
        for seed in range(start,start+pairs):
            n,sparse=2+seed%2,seed%4>=2
            name=str(n)+("_partial" if sparse else "_full")
            challenger=0
            first=exchange(seed,n,sparse,new,old,trace)
            challenger=1
            second=-exchange(seed,n,sparse,old,new,trace)
            results.setdefault(name,[]).append((first,second))
            results["all"].append((first,second))
        if batch:
            flush()

    summary: dict[str,dict[str,object]]={}
    for label,items in results.items():
        values=[v for pair in items for v in pair]
        scores=[0.5+(x+y)/4 for x,y in items]
        width=1.96*stdev(scores)/len(scores)**0.5
        summary[label]=dict(pairs=len(items),wins=values.count(1),losses=values.count(-1),
                            draws=values.count(0),score=mean(scores),paired_halfwidth=width,
                            improves=sum(x+y>0 for x,y in items),regresses=sum(x+y<0 for x,y in items))
    return dict(games=0,start=start,checked=checked,local_duels=pairs*2,results=summary)


def verified(game: Path,baseline: Path,model: Path) -> list[float]:
    data=json.loads(model.read_text(encoding="utf8"))
    single=data.get("single")
    base=verified_weights(game,baseline)
    if (data.get("scope")!="fixed-ranged-exchange" or data.get("games")!=0
            or type(single) is not bool or len(data["weights"])!=(19 if single else 15)
            or (single and data["weights"][:15]!=base)
            or data.get("source_sha256")!=hashlib.sha256(source(game,baseline,single=single)).hexdigest()
            or data.get("baseline_sha256")!=hashlib.sha256(baseline.read_bytes()).hexdigest()
            or data.get("dll")!=DLL_SHA256 or data.get("mods")!=MOD_DIGESTS):
        raise ValueError("exchange training inputs changed")
    weights: list[float]=data["weights"]
    lua_rank(weights)
    return weights


def run(game: Path,baseline: Path,model: Path,target: Path,*,repeat: bool=False) -> None:
    if target.resolve().parent!=(ROOT/"runs").resolve() or target.exists():
        raise ValueError("new report in runs/ required")
    weights=verified(game,baseline,model)
    data=json.loads(model.read_text(encoding="utf8"))
    base=verified_weights(game,baseline)
    report=compare(base,weights,1100000,32768) if repeat else compare(
        base,weights,start=1000000 if len(weights)==19 else 900000)
    report.update(baseline_sha256=data["baseline_sha256"],model_sha256=hashlib.sha256(model.read_bytes()).hexdigest())
    with target.open("x",encoding="utf8") as stream:
        json.dump(report,stream,indent=2)
    print(json.dumps(report))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("game","baseline","model","target"):
        parser.add_argument(arg,type=Path)
    parser.add_argument("--repeat",action="store_true")
    args=parser.parse_args()
    run(args.game,args.baseline,args.model,args.target,repeat=args.repeat)
