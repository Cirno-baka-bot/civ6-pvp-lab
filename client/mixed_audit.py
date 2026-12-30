"""核对第 59 版射击菜单。只读本机日志，不运行日志或实验包提供的代码。"""
import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from client import combat_table,volley_pack
from client.check_duo import _shot_checks,_shot_differences
from client.first_trial import BODY,ROOT,_reference
from client.mixed_pack import _module


def _replay(game: Path,lines: list[str]) -> dict[str,int]:
    checks=_shot_checks(lines,True)
    header: list[str]=[]
    menus: list[str]=[]
    rows: list[str]=[]
    keys: list[tuple[int,int]]=[]
    targets: dict[str,tuple[str,...]]={}
    shooters: dict[str,tuple[str,...]]={}
    used=changed=shots=0
    interval=False
    matched=False
    for line in lines:
        fields=line.removeprefix("PairTrial: ").split("|")
        if fields[0]=="ShotMenu59":
            if header or len(fields)!=10 or not all(re.fullmatch("[0-9]{1,10}",v) for v in fields[1:]):
                raise ValueError("unexpected shot menu")
            header=fields
        elif fields[0]=="ShotOption59":
            if (not header or len(fields)!=17 or fields[1:3]!=[header[1],str(len(rows)+1)]
                    or not all(re.fullmatch("[0-9]{1,10}",x) for x in fields[3:6]+fields[8:9])
                    or not all(re.fullmatch("UNIT_[A-Za-z0-9_]+",x) for x in fields[6:8])):
                raise ValueError("malformed or missing shot option")
            unit,target,plot,ours,theirs,hp=fields[3:9]
            key=int(unit),int(target)
            if (keys and key<=keys[-1]) or not 1<=int(hp)<=100:
                raise ValueError("invalid order or health")
            keys.append(key)
            if (shooters.setdefault(unit,(ours,fields[9]))!=(ours,fields[9])
                    or targets.setdefault(target,(theirs,plot,hp))!=(theirs,plot,hp)):
                raise ValueError("inconsistent visible units")
            details=fields[9:16]
            delta=str(int(details[1])-int(details[2]))
            possible=_shot_differences(hp,delta,"single",details)
            if fields[16]!=(str(possible[1]) if len(possible)==2 else "-"):
                raise ValueError("wrong damage bounds")
            interval=interval or len(possible)==2
            if [unit,target]==header[8:10]:
                matched=checks.get(int(header[1]))==details
            rolls=map(str,combat_table._battle_rolls(possible[0]))
            rows.append(" ".join([unit,target,hp,details[5],fields[16],ours,theirs,*rolls]))
        elif fields[0]=="PAIR5":
            if fields[4:5]!=["shot"]:
                if header:
                    raise ValueError("menu detached from order")
                continue
            if (not header or header[1:4]!=fields[1:4] or header[4]!=str(len(rows)) or not matched
                    or header[8:]!=fields[5:7] or targets[fields[6]][2]!=fields[7]
                    or fields[10:12]!=[str(len(shooters)),str(len(targets))]
                    or header[7] not in ("0","1")):
                raise ValueError("menu and shot disagree")
            shots+=1
            if interval and (fields[-1]!="single" or header[7]!="0"):
                raise ValueError("uncertain menu used a learned selector")
            interval=False
            used+=int(header[7])
            changed+=int(header[5:7]!=header[8:])
            if fields[-1] in ("support","support_checked"):
                if header[7]!="0" or header[5:7]!=header[8:] or fields[10:12]!=["1","2"]:
                    raise ValueError("unexpected mixed support")
            else:
                menus.extend([" ".join(header[4:]+[fields[-1]]),*rows])
            header,rows,keys,targets,shooters,matched=[],[],[],{},{},False
    if header or shots!=len(checks):
        raise ValueError("incomplete menus")
    if menus:
        weights=json.loads((ROOT/"runs/exchange-single-01.json").read_bytes())["weights"]
        code=_module(game)+volley_pack.lua_rank(weights)
        if _reference()[BODY].count(code.encode())!=1:
            raise ValueError("selector differs from verified archive")
        code=volley_pack._interval_rank(code.encode()).decode()
        with TemporaryDirectory() as tmp:
            script=Path(tmp)/"check.lua"
            script.write_text(code+"\n"+(ROOT/"client/replay_mixed.lua").read_text(encoding="utf8"),
                              encoding="utf8")
            result=subprocess.run(["texlua",str(script)],input="\n".join(menus)+"\n",text=True,
                                  timeout=30,capture_output=True)
            if result.returncode:
                raise ValueError(result.stderr[-300:]+result.stdout[-300:])
    return dict(shots=shots,eligible=used,changed=changed)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("log",type=Path)
    args=parser.parse_args()
    print(json.dumps(_replay(args.game,args.log.read_text(encoding="utf8",errors="replace").splitlines())))
