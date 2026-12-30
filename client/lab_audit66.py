"""核验第 151 回合分支的逐步移动、交接记忆与真实结局。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from client.lab_audit117 import _audit_branch
from client.lab_branch66 import CLIENT, _capture, _resume66b


def _walks(lines: list[str],*,prior: dict[tuple[int,int],tuple[int,int,int]] | None=None) -> dict[str,int]:
    """用前一条指令和后一条回执绑定每个距离读数。"""
    rows=[r.removeprefix("PairTrial: ").split("|") for r in lines
          if r.startswith(("PairTrial: PAIR5|","PairTrial: Walk66|"))]
    totals: Counter[str]=Counter()
    seen: set[tuple[int,int]]=set()
    arrivals: set[tuple[int,int]]=set()
    last: dict[tuple[int,int],tuple[int,int,int]]=dict(prior or {})
    for i,r in enumerate(rows):
        if r[0]=="PAIR5":
            if (r[4:6]==["sent","move"] and i>0 and i+1<len(rows)
                    and rows[i-1][4] in ("advance","explore","search","team")
                    and rows[i+1][0]!="Walk66" and rows[i+1][4]=="observed"):
                raise ValueError("missing move history")
            continue
        if i<2 or i+1>=len(rows):
            raise ValueError("orphan movement data")
        decision,order,receipt=rows[i-2],rows[i-1],rows[i+1]
        t,seat,uid,start,end,n,before,after,escape=map(int,r[1:])
        unit,x,y,a,b=map(int,order[6].split(","))
        if (decision[4] not in ("advance","explore","search","team")
                or order[2:6]!=[str(t),str(seat),"sent","move"]
                or receipt[2:]!=[str(t),str(seat),"observed","move",order[6]]
                or (unit,y*40+x,b*40+a)!=(uid,start,end) or start==end
                or not 0<=n<=8 or escape not in (0,1)
                or (before,after)!=(-1,-1) and (min(before,after)<0 or abs(before-after)>1)):
            raise ValueError("unbound movement data")
        key=seat,uid
        previous=last.get(key)
        if n and (not previous or previous[1]!=start or n!=min(8,previous[2]+1)):
            raise ValueError("history discontinuity")
        last[key]=t,end,n
        totals["recorded"]+=1
        totals["escape"]+=escape
        if before>3:
            seen.add(key)
            totals["approach_steps"]+=1
            totals["closer"]+=int(after<before)
            totals["farther"]+=int(after>before)
            totals["with_history"]+=int(n>0)
            if after<=3:
                arrivals.add(key)
    return dict(**totals,units=len(seen),arrived=len(arrivals))


def _hands(lines: list[str],session: str,*,seeds: tuple[int,int]=(362022477,2032604699)) -> dict[str,int]:
    pages: list[str]=[]
    data: list[str]=[]
    expected: list[list[int]]=[]
    draws=list(seeds)
    for line in lines:
        fields=line.removeprefix("PairTrial: ").split("|")
        if fields[0]=="ECON1":
            draws[int(fields[2])]=int(fields[6])
        if fields[0]=="SeatMemory1":
            pages.append(line.removeprefix("PairTrial: "))
        elif fields[0]=="PAIR5" and fields[4]=="end_requested":
            seq,turn,seat=map(int,fields[1:4])
            if not pages:
                raise ValueError("missing hand")
            data.append(f"{session} {turn} {seat} {seq} {len(pages)}")
            data.extend(pages)
            expected.append([turn,seat,seq,draws[seat]])
            pages=[]
    if pages or not expected:
        raise ValueError("incomplete hands")
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"capture.lua"
        path.write_bytes(_capture())
        result=subprocess.run(["texlua","client/lab_read66.lua",str(path)],capture_output=True,
                              cwd=CLIENT.parent,input=("\n".join(data)+"\n").encode("ascii"),timeout=30)
    if result.returncode:
        raise ValueError((result.stdout+result.stderr).decode("utf8",errors="replace"))
    counts: list[int]=[]
    for row,hand in zip(result.stdout.splitlines(),expected,strict=True):
        *header,count=map(int,row.split())
        if header!=hand:
            raise ValueError("wrong seat or draw")
        counts.append(count)
    return dict(decoded=len(counts),with_routes=sum(n>0 for n in counts),largest=max(counts))


def _audit66(game: Path,folder: Path) -> dict[str,object]:
    script=_resume66b(game)["PairTrial.lua"]
    summary=_audit_branch(game,folder,151,script)
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    session=hashlib.sha256(script.partition(b"\n")[2]).hexdigest()
    summary["routes"]=_walks(lines)
    summary["memory"]=_hands(lines,session)
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_audit66(args.game,args.folder),indent=2))
