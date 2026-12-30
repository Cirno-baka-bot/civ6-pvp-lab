"""从固定阵地留出集生成可离线查看的局部对射对照。"""
import argparse
from pathlib import Path
import json
from typing import TypedDict
import zipfile

from client.check_exchange import verified
from client.volley_pack import ROOT,lua_rank
from exchange_fit import arena,exchange


class Fight(TypedDict):
    shots: list[list[int]]
    winner: int


class Example(TypedDict):
    seed: int
    initial: list[list[int]]
    fights: list[Fight]


def record(seed: int,weights: list[float]) -> Example:
    if seed%4!=1 or not 1100000<=seed<1132768:
        raise ValueError("expected a three-on-three full-visibility repeat case")
    fights: list[Fight]=[]
    for first,second in ((weights[:15],weights),(weights,weights[:15])):
        shots: list[list[int]]=[]
        def shot(turn: int,seat: int,rows: list[tuple[int,int,int,int]],pick: int,hit: int) -> None:
            i,j,h,d=rows[pick]
            shots.append([turn+1,seat,i,j,h,max(0,h-hit),d])
        result=exchange(seed,3,False,first,second,shot)
        if result==0:
            raise ValueError("unexpected stalemate in fully connected scenario")
        fights.append(Fight(shots=shots,winner=0 if result==1 else 1))
    return Example(seed=seed,initial=arena(seed,3,False)[0],fights=fights)


def build(game: Path,target: Path) -> None:
    r=ROOT/"runs"
    if target.resolve().parent!=r.resolve() or target.suffix!=".html":
        raise ValueError("expected runs/*.html")
    w=verified(game,r/"volley-refined-01.json",r/"exchange-single-01.json")
    with zipfile.ZipFile(r/"PairLong-14.zip") as archive:
        if lua_rank(w) not in archive.read("PairTrial/PairTrial.lua").decode():
            raise ValueError("deployed selector differs")
    examples=[record(seed,w) for seed in (1100845,1100061)]
    for i,example in enumerate(examples):
        a,b=example["fights"]
        if ([a["winner"],b["winner"]]!=[1-i,i] or a["shots"][:4]!=b["shots"][:4]
                or a["shots"][4][3]==b["shots"][4][3]):
            raise ValueError("shot comparison changed")
    template=(ROOT/"client/exchange.template.html").read_text(encoding="utf8")
    if template.count("__EXAMPLES__")!=1:
        raise ValueError("invalid template")
    with target.open("x",encoding="utf8") as out:
        out.write(template.replace("__EXAMPLES__",json.dumps(examples,separators=(",",":"))))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    build(args.game,args.target)
