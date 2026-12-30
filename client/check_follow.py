"""核对冻结的双战士补刀策略，独立导出无下令能力的 Lua 函数。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile,ZIP_DEFLATED

import contact_fit as fit
import follow_fit as f
from client import formation_pack
from client.contact_pack import MODEL,REPORT,embedded,verified
from client.check_contact import summarize
from client.train_contact import ROOT
from gpu_contact import Journal

FROZEN="23f0c4e0fc84b76ecc14fb108cb5e676c49bb05efe1d5e11c1ae382b0d015282"


def verified_price(game: Path) -> tuple[int,tuple[list[int],list[int]]]:
    raw=(ROOT/"runs/follow-01.log").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=FROZEN:
        raise ValueError("unknown run")
    records=[json.loads(line) for line in raw.splitlines()]
    if (records[-1]["event"]!="finished" or not records[-2]["passed"]
            or records[1]["sha256"]!=hashlib.sha256(Path(f.__file__).read_bytes()).hexdigest()):
        raise ValueError("invalid follow training")
    models=verified(game,MODEL,REPORT),formation_pack.verified(game)
    script=(ROOT/"runs/local-51a/long/PairTrial.lua").read_bytes()
    if (embedded(script),formation_pack.embedded(script))!=models:
        raise ValueError("unexpected in-game contact models")
    row,=[r for r in records if r["event"]=="frozen"]
    if row["weights"]!=list(models) or row["price"] not in f.GRID:
        raise ValueError("invalid frozen weights")
    return int(row["price"]),models


def module(price: int,models: tuple[list[int],list[int]]) -> str:
    if price not in f.GRID or len(models)!=2 or any(len(w)!=10 or any(
            type(x) is not int or abs(x)>2048 for x in w) for w in models):
        raise ValueError("invalid policy")
    def array(values: tuple[int,...] | list[int]) -> str:
        return "{"+",".join(map(str,values))+"}"
    differences={x-y for x in fit.WOUND[1:] for y in fit.WOUND[1:]}
    return "\n".join([f"local price={price}","local four="+array(models[0]),"local three="+array(models[1]),
                      "local frequency="+array(f.JOINT),"local wound="+array(fit.WOUND[1:]),"local damage={",
                      *(f"[{d}]="+array(fit.bins(d)[0])+"," for d in sorted(differences)),"}",
                      (ROOT/"client/follow_rank.lua").read_text(encoding="utf8")])


CHECK="""
local n=0
local _,why=rank({},true,false)
assert(why=="unsupported")
for line in io.lines() do
    local v={}
    for x in line:gmatch("%-?%d+") do v[#v+1]=tonumber(x) end
    local rows={}
    for i=6,#v,5 do
        rows[#rows+1]={actor=v[i],enemy=v[i+1],health=v[i+2],hp=v[i+3],delta=v[i+4]}
    end
    local choice,reason,kill,loss=rank(rows,v[1]==1,v[2]==1)
    assert(not reason and (choice and 1+choice.actor*2+choice.enemy or 0)==v[3]
        and kill==v[4] and loss==v[5],line)
    n=n+1
end
print(n)
"""


def evaluate(script: Path,price: int,models: tuple[list[int],list[int]],start: int,size: int) -> dict[str,object]:
    """独立测试进程内保留原版 bout 的动作顺序，原版对手仍使用整数概率。"""
    if size<8 or size%4 or start<174000000 or start%4:
        raise ValueError("invalid holdout")
    payload: list[str]=[]
    checked=holds=0
    results: list[tuple[int,int]]=[]
    selector=fit.select
    challenger: list[int]=[]
    partial=False

    def flush() -> None:
        nonlocal checked
        if not payload:
            return
        run=subprocess.run(["texlua",str(script)],input="\n".join(payload)+"\n",text=True,
                           timeout=60,capture_output=True)
        if run.returncode or run.stdout.strip()!=str(len(payload)):
            raise ValueError("Lua mismatch "+run.stdout[-400:]+run.stderr[-400:])
        checked+=len(payload)
        payload.clear()

    def validate(rows: list[fit.Strike],policy: fit.Policy) -> fit.Strike | None:
        nonlocal holds
        if policy is not challenger:
            return selector(rows,policy)
        adjusted: list[fit.Strike]=[]
        for row in rows:
            q=f.quote(row.health,row.enemy)
            adjusted.append(row._replace(kill=q.kill,loss=q.loss))
        first=len(rows)>=3
        pick=f.choose(adjusted,models[int(partial)],price,first)
        if pick:
            action,kill,loss=1+pick.actor*2+pick.target,pick.kill,pick.loss
        else:
            action=kill=loss=0
            holds+=1
        fields=[int(first),int(partial),action,kill,loss]
        for r in rows:
            fields.extend(r[:5])
        payload.append(" ".join(map(str,fields)))
        if len(payload)>=8192:
            flush()
        return pick

    with patch.object(fit,"select",validate):
        for i in range(start,start+size):
            case=fit.arena(i)
            partial=case.absent!=-1
            results.append(fit.paired(case,challenger,models[int(partial)]))
    flush()
    stats={"all":summarize(results),"four":summarize(results[::2]),"three":summarize(results[1::2])}
    return dict(start=start,checked=checked,holds=holds,report=stats,passed=f.passed(stats))


def export(game: Path,journal: Path) -> None:
    output=journal.with_suffix(".zip")
    if journal.resolve().parent!=(ROOT/"runs").resolve() or journal.suffix!=".log" or output.exists():
        raise ValueError("expected unused runs/*.log and .zip")
    with Journal(journal) as log:
        price,models=verified_price(game)
        source=module(price,models)
        log.record("policy",price=price,training=FROZEN,lua_sha256=hashlib.sha256(source.encode()).hexdigest(),
                   check_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        passed=True
        with TemporaryDirectory() as temp:
            script=Path(temp)/"check.lua"
            script.write_text("local rank=(function()\n"+source+"\nend)()\n"+CHECK,encoding="utf8")
            for start in (174000000,175000000):
                result=evaluate(script,price,models,start,32768)
                log.record("opponent51",**result)
                passed=passed and bool(result["passed"])
        if passed:
            with ZipFile(output,"x",compression=ZIP_DEFLATED) as pack:
                pack.writestr("Follow.lua",source.encode())
        log.record("decision",exported=passed,deployed=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("journal",type=Path)
    args=parser.parse_args()
    export(args.game,args.journal)
