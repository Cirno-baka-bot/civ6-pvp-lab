"""逐题核对导出包的总督晋升分数。整个检查不运行游戏。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import zipfile

from client import train_governor
from governor_fit import examples

ROOT=train_governor.ROOT


def verify_order(archive: Path,w: list[int],cases: list[tuple[tuple[int,...],tuple[int,...]]]) -> dict[str,int]:
    with zipfile.ZipFile(archive) as z:
        header,_,body=z.read("PairTrial/PairTrial.lua").partition(b"\n")
        handoff=z.read("PairTrial/PairTrialChange.lua")
    digest=hashlib.sha256(body+b"\0"+handoff).hexdigest()
    if header!=f'local longTrial="{digest}"'.encode():
        raise ValueError("package changed")
    script=body.decode("utf8")
    start="local governors=(function()\n"
    end="\nend)()\n-- Only manage ordinary governors"
    if script.count(start)!=1 or script.count(end)!=1 or not cases:
        raise ValueError("missing packaged ranker or exam")
    code=script.split(start)[1].split(end)[0]
    expected=train_governor.literal(w)+"\nlocal orderScore=(function()\n"+(ROOT/"client/governor_order.lua").read_text(encoding="utf8")
    if code!=expected:
        raise ValueError("governor policy mismatch")
    program=code+"""
end)()
for line in io.lines() do
    local values={}
    for x in line:gmatch("%d+") do values[#values+1]=tonumber(x) end
    print(orderScore(table.unpack(values)))
end
"""
    with TemporaryDirectory() as directory:
        path=Path(directory)/"order.lua"
        path.write_bytes(program.encode())
        payload="".join(" ".join(map(str,case))+"\n" for case,_ in cases)
        result=subprocess.run(["texlua",str(path)],input=payload,capture_output=True,text=True,timeout=15)
    if result.returncode:
        raise ValueError(result.stdout[-300:]+result.stderr[-300:])
    ties=baseline=errors=penalty=0
    for line,(_,delta) in zip(result.stdout.splitlines(),cases,strict=True):
        proposal,total=map(int,line.split())
        if total!=sum(delta) or proposal!=sum(a*b for a,b in zip(w,delta[:4],strict=True)):
            raise ValueError("Lua score mismatch")
        if total==0:
            ties+=1
        else:
            baseline+=int((delta[3]>=0)!=(total>0))
            if (proposal>=0)!=(total>0):
                errors+=1
                penalty+=abs(total)
    return dict(checked=len(cases),ties=ties,baseline_misses=baseline,model_misses=errors,excess=penalty)


def run(game: Path,model: Path,archive: Path,target: Path) -> None:
    if target.exists() or target.resolve().parent!=(ROOT/"runs").resolve() or target.suffix!=".json":
        raise ValueError("new runs/ report required")
    w=train_governor.verified(game,model)
    pools,rates=train_governor.inputs(game)
    exam=examples(9391,2000,[p[::4] for p in pools],rates)
    summary=verify_order(archive,w,exam)
    result=json.loads(model.read_text(encoding="utf8"))
    if (summary["baseline_misses"]!=result["baseline"]["miss"]
            or summary["model_misses"]!=result["learned"]["miss"]
            or summary["excess"]!=result["learned"]["excess"] or summary["ties"]!=result["learned"]["ties"]):
        raise ValueError("guest metrics mismatch")
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (model,archive)}
    with target.open("x",encoding="utf8") as f:
        json.dump(dict(scope="governor-order",games=0,files=hashes,exam=summary),f,indent=2)
    print(summary)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("game","model","archive","target"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    run(args.game,args.model,args.archive,args.target)
