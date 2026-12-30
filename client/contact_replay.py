"""从冻结模型重放换边接战，逐组收录，不写入任何游戏文件。"""
import argparse
from base64 import b64encode
import hashlib
import json
from pathlib import Path
import zipfile

from client.check_contact import REPEAT,summarize
from client.contact_pack import embedded,verified
from client.vm_check import ROOT
from contact_fit import ORDER,Strike,arena,bout

COUNT=16384


def record(seed: int,weights: list[int]) -> tuple[bytes,tuple[int,int]]:
    """保存初始血量、缺失对位及三局各至多四条事件。"""
    if not REPEAT<=seed<REPEAT+COUNT:
        raise ValueError("outside repeat split")
    setup=arena(seed)
    raw=bytearray((*setup.hp,setup.absent+1))
    results: list[int]=[]
    for first,second in ((weights,ORDER),(ORDER,weights),(ORDER,ORDER)):
        events=bytearray()
        def trace(side: int,menu: list[Strike],pick: Strike | None,end: tuple[int,int] | None) -> None:
            if pick is None:
                events.extend((8+side,0,0))
            elif end is not None:
                events.extend((side*4+pick.actor*2+pick.target,*end))
            else:
                raise ValueError("missing strike result")
        results.append(bout(setup,first,second,trace,round_delta=True))
        if not 3<=len(events)<=12:
            raise ValueError("bad event count")
        raw.extend(events.ljust(12,b"\xff"))
    return bytes(raw),(results[0],-results[1])


def build(game: Path,target: Path) -> None:
    r=ROOT/"runs"
    if target.resolve().parent!=r.resolve() or target.suffix!=".html" or target.exists():
        raise ValueError("expected new runs/*.html")
    review=r/"contact-review-02.json"
    weights=verified(game,r/"contact-02.json",review)
    archive=r/"PairLong-18.zip"
    package=json.loads((r/"long-18-review.json").read_bytes())
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=package["sha256"]:
        raise ValueError("wrong controller")
    with zipfile.ZipFile(archive) as bundle:
        if embedded(bundle.read("PairTrial/PairTrial.lua"))!=weights:
            raise ValueError("controller mismatch")
    data=bytearray()
    pairs: list[tuple[int,int]]=[]
    for seed in range(REPEAT,REPEAT+COUNT):
        blob,pair=record(seed,weights)
        data.extend(blob)
        pairs.append(pair)
    result=summarize(pairs)
    if result!=json.loads(review.read_bytes())["repeat"]["results"]["unit"]["all"]:
        raise ValueError("replay differs from evaluation")
    template=(ROOT/"client/contact.template.html").read_text(encoding="utf8")
    if template.count("__EVENTS__")!=1:
        raise ValueError("missing replay data slot")
    with target.open("x",encoding="utf8") as out:
        out.write(template.replace("__EVENTS__",b64encode(data).decode("ascii")))
    print(result,target.stat().st_size)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    build(args.game,args.target)
