"""对照本机双战士接战训练的逐击结果和用时。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

from client.contact_pack import MODEL,REPORT,verified
from random import Random
from contact_fit import Setup,Strike,arena,bout,chances,WOUND,Q,SCALE,fit,_joint
from strike_fit import bins

ROOT=Path(__file__).resolve().parent


def compile_kernel(folder: Path) -> Path:
    target=folder/"fast_contact.exe"
    subprocess.run(["g++","-std=c++17","-O3","-Wall","-Wextra","-Werror",
                    str(ROOT/"fast_contact.cpp"),"-o",str(target)],check=True)
    return target


def tables() -> bytes:
    data=bytearray()
    for a in range(1,101):
        for b in range(1,101):
            d=(20*Q-WOUND[a]+128)//Q-(20*Q-WOUND[b]+128)//Q
            kill,loss=chances(a,b,d)
            hit,counter=bins(WOUND[b]-WOUND[a])
            data.extend(struct.pack("<28i",kill*1000//SCALE,loss*1000//SCALE,d,int(kill>=loss),*hit,*counter))
    return bytes(data)


def reference(cases: list[Setup],first: list[int],second: list[int]) -> bytes:
    result=bytearray()
    for case in cases:
        for p,q in ((first,second),(second,first)):
            steps=[0]*4
            used=[0,0]
            def trace(side: int,menu: list[Strike],pick: Strike | None,hp: tuple[int,int] | None) -> None:
                if pick is not None and hp is not None:
                    steps[2*side+used[side]]=(1+2*pick.actor+pick.target)*65536+hp[0]*256+hp[1]
                    used[side]+=1
            outcome=bout(case,p,q,trace)
            result.extend(struct.pack("<5I",*steps,outcome+1))
    return bytes(result)


def evaluate(exe: Path,lookup: bytes,cases: list[Setup],first: list[int],second: list[int]) -> tuple[bytes,float]:
    if len(lookup)!=1120000 or not 1<=len(cases)<=1000000:
        raise ValueError("invalid batch")
    for w in (first,second):
        if len(w)!=10 or any(type(x) is not int or abs(x)>2048 for x in w):
            raise ValueError("invalid policy")
    payload=bytearray(lookup)
    payload.extend(struct.pack("<20iI",*first,*second,len(cases)))
    for s in cases:
        if len(s.hp)!=4 or len(s.rolls)!=4 or not -1<=s.absent<=3 or not all(1<=h<=100 for h in s.hp):
            raise ValueError("invalid setup")
        payload.extend(struct.pack("<9I",*s.hp,s.absent+1,*s.rolls))
    result=subprocess.run([str(exe)],input=bytes(payload),capture_output=True,check=True)
    if len(result.stdout)!=40*len(cases):
        raise ValueError("incomplete native results")
    return result.stdout,int(result.stderr)/1e9


def train(exe: Path,lookup: bytes,epochs: int,batch: int) -> dict[str,object]:
    """保持原版样本顺序、两轮筛选和采样分布，每批复用对局数据。"""
    if not 1<=epochs<=64 or not 4<=batch<=512 or batch%4 or len(lookup)!=1120000:
        raise ValueError("bad training split")
    rng=Random(932117)
    parent=[0]*10
    history: list[dict[str,object]]=[]
    games=0

    def generate(start: int,size: int) -> bytes:
        rows=bytearray()
        for n in range(start,start+size):
            s=arena(n)
            rows.extend(struct.pack("<9I",*s.hp,s.absent+1,*s.rolls))
        return bytes(rows)

    with subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        stream,result=proc.stdin,proc.stdout
        assert stream and result
        stream.write(lookup)

        def margin(inputs: bytes,child: list[int]) -> int:
            nonlocal games
            n=len(inputs)//36
            # One batch fits completely in the worker before it starts writing back.
            if not 1<=n<=4096:
                raise ValueError("oversized request")
            stream.write(struct.pack("<20iI",*child,*parent,n)+inputs)
            stream.flush()
            buffer=result.read(40*n)
            if len(buffer)!=40*n:
                raise ValueError("incomplete training result")
            games+=2*n
            return sum(a-b for a,b in struct.iter_unpack("<16xI16xI",buffer))

        for epoch in range(epochs):
            start=2100000+4*epoch*batch
            inputs=generate(start,batch)
            scale=24 if epoch<epochs//2 else 8
            choices: list[list[int]]=[]
            for _ in range(3):
                shift=[rng.randint(-scale,scale) for _ in range(10)]
                choices.extend([[w+s*x for w,x in zip(parent,shift,strict=True)] for s in (-1,1)])
            margins=[margin(inputs,c) for c in choices]
            best=margins.index(max(margins))
            confirm=0
            if margins[best]>0:
                confirm=margin(generate(start+batch,3*batch),choices[best])
                if confirm>0:
                    parent=choices[best]
            history.append(dict(start=start,margins=margins,selected=best,rematch=confirm))
        stream.close()
        if proc.wait()!=0:
            raise ValueError("training worker failed")
    return dict(weights=parent,epochs=epochs,batch=batch,history=history,local_bouts=games,games=0)


def training_check(game: Path) -> dict[str,object]:
    weights=verified(game,MODEL,REPORT)
    baseline=json.loads(MODEL.read_bytes())
    def reset() -> None:
        chances.cache_clear()
        bins.cache_clear()
        _joint.cache_clear()
    with TemporaryDirectory() as tmp:
        exe=compile_kernel(Path(tmp))
        reset()
        start=perf_counter()
        original=fit()
        python_s=perf_counter()-start
        reset()
        start=perf_counter()
        lookup=tables()
        ready=perf_counter()
        native=train(exe,lookup,32,160)
        end=perf_counter()
    if native!=original or native["weights"]!=weights or any(v!=baseline[k] for k,v in native.items()):
        raise ValueError("training mismatch")
    return {"python_s":python_s,"native_cold_s":end-start,"native_warm_s":end-ready,
            "speedup_cold":python_s/(end-start),"speedup_warm":python_s/(end-ready),
            "local_bouts":native["local_bouts"],"full_games":0,"weights":weights,
            "epochs_verified":native["epochs"]}


def measure(game: Path,amount: int) -> dict[str,object]:
    if not 1<=amount<=1000000:
        raise ValueError("invalid size")
    weights=verified(game,MODEL,REPORT)
    base=[0]*10
    with TemporaryDirectory() as tmp:
        exe=compile_kernel(Path(tmp))
        start=perf_counter()
        lookup=tables()
        tab=perf_counter()-start
        start=perf_counter()
        cases=[arena(i) for i in range(94000000,94000000+amount)]
        generate=perf_counter()-start
        start=perf_counter()
        expected=reference(cases,weights,base)
        original=perf_counter()-start
        start=perf_counter()
        actual,inner=evaluate(exe,lookup,cases,weights,base)
        native=perf_counter()-start
    if expected!=actual:
        raise ValueError("changed contact trace")
    scores=Counter((row[-1]-1)*(1-2*(i%2)) for i,row in enumerate(struct.iter_unpack("<5I",actual)))
    return {"scope":"two warriors per seat, first casualty only","seed_start":94000000,
            "positions":amount,"bouts":2*amount,"full_games":0,
            "weights":weights,"opponent":base,"trace_sha256":hashlib.sha256(actual).hexdigest(),
            "wins":scores[1],"ties":scores[0],"losses":scores[-1],"lookup_s":tab,
            "generate_s":generate,"python_s":original,"native_with_io_s":native,"kernel_s":inner,
            "kernel_bouts_s":2*amount/inner,"native_with_io_bouts_s":2*amount/native,
            "speedup_with_io":original/native,"speedup_with_generation":(generate+original)/(generate+native),
            "cold_bouts_s":2*amount/(tab+generate+native)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("--count",type=int,default=32768)
    parser.add_argument("--train",action="store_true")
    args=parser.parse_args()
    print(json.dumps(training_check(args.game) if args.train else measure(args.game,args.count),indent=2))
