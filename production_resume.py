"""对照实机生产菜单，分别测试连续运行、按席恢复和遗忘随机数。"""
from collections import defaultdict
import json
from pathlib import Path
import subprocess
import zipfile

from client.train_economy import ROOT, Decision, _verified, decisions
from seat_archive import ARCHIVE, _Hand, _amounts, _audit, _collect


def _draws(lines: list[str]) -> list[int]:
    return [int(line.split("|")[6]) for line in lines if line.startswith("PairTrial: ECON1|")]


def _restart(session: str,previous: _Hand,turn: int,seat: int,
             menu: list[tuple[int,int,tuple[int,...]]]) -> tuple[dict[str,int],list[tuple[int,int,int]]]:
    """从本席上一手的记忆启动独立 Lua 进程，输入不含这一手的抽样和订单。"""
    chunks=[session,f"{turn} {seat} {previous.sequence} {len(previous.pages)}",*previous.pages]
    for cities,army,prices in menu:
        chunks.append(f"{cities} {army} {','.join(map(str,prices))}")
    result=subprocess.run(["texlua","client/test_production_resume.lua","memory"],cwd=ROOT,
                          input="\n".join(chunks)+"\n",text=True,capture_output=True,timeout=10)
    if result.returncode:
        raise ValueError(f"restart rejected at {turn}/{seat}: "+result.stdout[-300:]+result.stderr[-300:])
    last,*samples=result.stdout.splitlines()
    values: list[tuple[int,int,int]]=[]
    for sample in samples:
        seed,chosen,reset=map(int,sample.split())
        values.append((seed,chosen,reset))
    return _amounts(last),values


def _archive_replay(game: Path) -> dict[str,int]:
    """用第 57 版真实断点逐手重放第 58 版生产模块，对照本席资源变化。"""
    from client.first_trial import BODY,V58_HEADER,_reference
    folder=ROOT/"runs/local-57a/long"
    evidence=_audit(game,folder,94)
    lines=_verified(folder,ARCHIVE)
    session=str(evidence["session"])
    with zipfile.ZipFile(ARCHIVE) as z:
        before=z.read(BODY)
    after=_reference(V58_HEADER)[BODY]
    for name in ("duo_economy","seat_memory","resource_view"):
        module=(ROOT/"client"/f"{name}.lua").read_bytes()
        if not module or before.count(module)!=1 or after.count(module)!=1:
            raise ValueError(f"unverified module {name}")
    hands=_collect(lines,session,93)
    grouped: dict[tuple[int,int],list[tuple[Decision,int]]]=defaultdict(list)
    for row,expected in zip(decisions(lines),_draws(lines),strict=True):
        grouped[row.turn,row.seat].append((row,expected))
    matched=changed=changes=0
    for previous,current in zip(hands[:-2],hands[2:],strict=True):
        orders=grouped.pop((current.turn,current.seat),[])
        last,draws=_restart(session,previous,current.turn,current.seat,
                            [(r.cities,r.army,r.prices) for r,_ in orders])
        if last!=_amounts(previous.report[3]):
            raise ValueError("wrong previous panel")
        visible=_amounts(current.report[3])
        delta={k:v-last[k] for k,v in visible.items() if k in last}
        if delta!=_amounts(current.report[4]):
            raise ValueError("wrong resource delta after resume")
        changes+=len(delta)
        for (order,expected),(seed,picked,reset) in zip(orders,draws,strict=True):
            if seed!=expected or picked!=order.selected+1:
                raise ValueError(f"resumed choice differs at {current.turn}/{current.seat}")
            matched+=1
            changed+=int(picked!=reset)
    if grouped or not matched:
        raise ValueError("unreplayed decisions")
    return dict(restarts=len(hands)-2,matched=matched,changed_without_memory=changed,resource_deltas=changes)


def _replay(lines: list[str]) -> dict[str,object]:
    rows=decisions(lines)
    observed=_draws(lines)
    inputs="".join(f"{r.turn} {r.seat} {r.cities} {r.army} {','.join(map(str,r.prices))}\n" for r in rows)
    result=subprocess.run(["texlua","client/test_production_resume.lua"],cwd=ROOT,input=inputs,
                          capture_output=True,text=True,timeout=20)
    if result.returncode:
        raise ValueError(result.stdout[-500:]+result.stderr[-500:])
    changed: list[dict[str,int]]=[]
    hands: set[tuple[int,int]]=set()
    for r,expected,line in zip(rows,observed,result.stdout.splitlines(),strict=True):
        turn,seat,seed,picked,reset=map(int,line.split())
        if (turn,seat,seed,picked)!=(r.turn,r.seat,expected,r.selected+1):
            raise ValueError("restored sampler differs from observed order")
        hands.add((turn,seat))
        if picked!=reset:
            changed.append(dict(turn=turn,seat=seat,city=int(r.key.split(",")[0]),
                                recorded=picked,reset=reset))
    return dict(matched=len(rows),hands_with_draws=len(hands),different_after_reset=len(changed),
                first_changes=changed[:5],last_turn=rows[-1].turn)


def _report(folder: Path,archive: Path) -> dict[str,object]:
    return _replay(_verified(folder,archive))


if __name__=="__main__":
    print(json.dumps(_report(ROOT/"runs/local-55a/long",ROOT/"runs/PairDuel-55.zip"),indent=2))
