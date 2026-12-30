"""核验第 241 回合续局、歧义菜单以及前一版冻结的驻军恢复量。"""
import argparse
import hashlib
import json
from pathlib import Path

from client.combat_table import _battle_rolls, _weighted
from client.lab_audit66 import _hands, _walks
from client.lab_audit68 import _owners, _prior_steps
from client.lab_audit69 import _research
from client.lab_audit70 import _exits
from client.lab_audit117 import _audit_branch, _exit_kind
from client.lab_branch241 import PREVIOUS, _memory240, _resume71
from client.lab_pressure70 import _estimate, _pressure, _settings

_SEEDS=(465265090,2001562383)


def _score(hp: int,q: int) -> tuple[int,int]:
    """单发优先击杀，其次有效伤害。分母均为 65536。"""
    counts=_weighted(_battle_rolls(q))
    kill=sum(n for hit,n in counts.items() if hit>=hp)
    return kill,sum(n*min(hp,hit) for hit,n in counts.items())


def _intervals(lines: list[str]) -> list[dict[str,object]]:
    """仅在原始菜单已由 mixed_audit 核实后，检验改用上界能否改变赢家。"""
    menus: dict[str,list[list[str]]]={}
    evidence: list[list[str]]=[]
    selected: list[list[str]]=[]
    output: list[dict[str,object]]=[]
    for line in lines:
        if not line.startswith("PairTrial: "):
            continue
        r=line.removeprefix("PairTrial: ").split("|")
        if r[0]=="Interval71":
            evidence.append(r[1:])
        elif r[0]=="ShotOption59":
            menus.setdefault(r[1],[]).append(r)
        elif r[0]=="PAIR5" and r[4]=="shot":
            options=menus.pop(r[1],[])
            if not any(o[16]!="-" and int(o[15])<100 for o in options):
                continue
            scores=[(_score(int(o[8]),int(o[14])),_score(int(o[8]),int(o[16] if o[16]!="-" else o[14])))
                    for o in options]
            i=max(range(len(options)),key=lambda j:scores[j][0])
            winner=options[i]
            if winner[3:5]!=r[5:7] or r[-1]!="single":
                raise ValueError("not the conservative choice")
            if winner[16]!="-" and int(winner[15])<100:
                selected.append(r[2:4]+r[5:7]+[winner[14],winner[16]])
            # For each rival, take its best possible score and the winner's worst.
            rivals=[o[3:5] for j,o in enumerate(options) if i!=j
                    and (scores[j][1],-j)>(scores[i][0],-i)]
            output.append(dict(turn=int(r[2]),seat=int(r[3]),seq=int(r[1]),choice=r[5:7],
                               ambiguous=[o[3:5] for o in options if o[16]!="-"],rivals=rivals))
    if evidence!=selected or menus:
        raise ValueError("unbound interval evidence")
    return output


def _holdout(lines: list[str]) -> list[dict[str,object]]:
    raw=(PREVIOUS/"pressure.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!="a86a1289531c08b236b8f0fd348fdc3f6e8ac4ffdb4bf344a5a85a216544dec4":
        raise ValueError("changed recovery experiment")
    frozen=json.loads(raw)
    cap,heal=_settings()
    current=_pressure(lines)
    if ((cap,heal)!=(frozen["cap"],frozen["heal"]) or any(r["turn"]<241 for r in current)
            or any(r["turn"]>=240 for r in frozen["pairs"])):
        raise ValueError("wrong recovery sequence or inputs")
    estimates=[_estimate(frozen["pairs"]+current,s,cap,heal) for s in (0,1)]
    for prior,now in zip(frozen["models"],estimates,strict=True):
        if any(now[key]!=prior[key] for key in ("seat","train","amount","best","train_error")):
            raise ValueError("recovery fit changed")
    return estimates


def _audit71(game: Path,folder: Path) -> dict[str,object]:
    script=_resume71(game)["PairTrial.lua"]
    result=_audit_branch(game,folder,241,script)
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    session=hashlib.sha256(script.partition(b"\n")[2]).hexdigest()
    result["exit_kind"]=_exit_kind(lines,result["stop"])
    result["memory"]=_hands(lines,session,seeds=_SEEDS)
    result["routes"]=_walks(lines,prior=_prior_steps(_memory240(),240,_SEEDS))
    result["owner_changes"]=_owners(game,folder)
    result["exits"]=_exits(lines)
    result["research"]=_research(lines) if any(s.startswith("PairTrial: Quote69|") for s in lines) else []
    result["intervals"]=_intervals(lines)
    result["recovery"]=_holdout(lines)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_audit71(args.game,args.folder),indent=2))
