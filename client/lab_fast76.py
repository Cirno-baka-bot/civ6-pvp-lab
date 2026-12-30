"""批量计算 81 个参数组合，逐回合核对 Python 与本机多线程结果。"""
import hashlib
import json
from pathlib import Path
from statistics import median
import struct
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from client.lab_growth76 import _Case, _Plan, _View, _choices, _load, _plan, _predict, _score
from code_probe import Q, growth_food

_ROOT=Path(__file__).resolve().parent
_CPP=_ROOT/"growth76.cpp"
_TRACE=struct.Struct("<20i")


def _compile(folder: Path) -> Path:
    target=folder/"growth76.exe"
    subprocess.run(["g++","-O3","-std=c++17","-pthread","-Wall","-Wextra","-Werror",
                    str(_CPP),"-o",str(target)],check=True,timeout=60)
    return target


def _pack(views: list[_View]) -> bytes:
    return _pack_plans(views,[_plan(v,"steady") for v in views])


def _pack_plans(views: list[_View],plans: list[_Plan]) -> bytes:
    if not 1<=len(views)<=8192:
        raise ValueError("invalid city batch")
    raw=bytearray(struct.pack("<76i",0,*(growth_food(p)*Q for p in range(1,76))))
    for v,p in zip(views,plans,strict=True):
        raw.extend(struct.pack("<48i",p.pop,p.stock,p.when,p.settler,p.bonus,v.city.net,*p.before,*p.after))
        for plots in (v.vacant,v.worked):
            raw.extend(struct.pack("<i",len(plots)))
            for food,hammers in plots:
                raw.extend(struct.pack("<ii",food,hammers))
    return bytes(raw)


def _reference(views: list[_View]) -> bytes:
    result=bytearray()
    for v in views:
        for w in _choices():
            trace=_predict(_plan(v,"rank",w))
            result.extend(_TRACE.pack(*(n for pair in trace for n in pair)))
    return bytes(result)


def _run(exe: Path,views: list[_View],workers: int,repeats: int) -> tuple[bytes,list[int]]:
    if not 1<=workers<=min(32,len(views)) or not 1<=repeats<=100:
        raise ValueError("unsupported workers or repeats")
    data=struct.pack("<3i",len(views),workers,repeats)+_pack(views)
    return _execute(exe,data,repeats,False,len(views)*len(_choices())*_TRACE.size)


def _execute(exe: Path,data: bytes,repeats: int,score: bool,size: int) -> tuple[bytes,list[int]]:
    command=[str(exe),"--scores"] if score else [str(exe)]
    result=subprocess.run(command,input=data,capture_output=True,timeout=60)
    if result.returncode:
        raise ValueError(f"native forecast failed at stage {result.returncode}")
    times=[int(line) for line in result.stderr.splitlines()]
    if len(times)!=repeats or min(times)<=0 or len(result.stdout)!=size:
        raise ValueError("incomplete native batch")
    return result.stdout,times


def _ratings(rows: list[_Case],raw: bytes) -> list[tuple[int,int,int]]:
    """同一批量训练数据按十回合终点的三项误差排序。"""
    choices=_choices()
    if not rows or len(raw)!=len(rows)*len(choices)*_TRACE.size:
        raise ValueError("unexpected training trace size")
    ranking: list[tuple[int,int,int]]=[]
    terminal=[_Case(r.key,r.view,(r.actual[-1],)) for r in rows]
    for k in range(len(choices)):
        paths: list[tuple[tuple[int,int],...]]=[]
        for i in range(len(rows)):
            offset=_TRACE.size*(i*len(choices)+k)
            paths.append((struct.unpack_from("<ii",raw,offset+_TRACE.size-8),))
        score=_score(terminal,paths,1)
        ranking.append((score["pop_error"],score["both"],score["stock_error_q8"]))
    return ranking


def _compact(exe: Path,rows: list[_Case],workers: int) -> list[tuple[int,int,int]]:
    if not 1<=workers<=min(32,len(rows)):
        raise ValueError("invalid pool")
    payload=struct.pack("<3i",len(rows),workers,1)+_pack([r.view for r in rows])
    labels=b"".join(struct.pack("<ii",*r.actual[-1]) for r in rows)
    raw,_=_execute(exe,payload+labels,1,True,24*len(_choices()))
    return list(struct.iter_unpack("<qqq",raw))


def _winner(metrics: list[tuple[int,int,int]]) -> tuple[int,int,int]:
    return min((err,-both,food,w) for (err,both,food),w in zip(metrics,_choices(),strict=True))[-1]


def _fit_fast(game: Path) -> dict[str,object]:
    """仅用前期数据训练，不需要读取后期测试集或跑全轨迹测速。"""
    rows,_=_load(game,"55a")
    with TemporaryDirectory() as temp:
        exe=_compile(Path(temp))
        metrics=_compact(exe,rows,8)
    return dict(starts=len(rows),weights=_winner(metrics),
                scores=[dict(weights=w,pop_error=a,both=b,stock_error_q8=c)
                        for w,(a,b,c) in zip(_choices(),metrics,strict=True)])


def _benchmark(game: Path) -> dict[str,object]:
    groups={name:_load(game,name)[0] for name in ("55a","61c","70c")}
    views=[r.view for batch in groups.values() for r in batch]
    count=len(views)*len(_choices())
    start=perf_counter_ns()
    reference=_reference(views)
    python_ns=perf_counter_ns()-start
    measurements: dict[int,dict[str,object]]={}
    with TemporaryDirectory() as temp:
        exe=_compile(Path(temp))
        for workers in (1,4,8,16):
            output,times=_run(exe,views,workers,21)
            if output!=reference:
                raise ValueError("trajectory mismatch")
            wall: list[int]=[]
            for _ in range(5):
                start=perf_counter_ns()
                raw,_=_run(exe,views,workers,1)
                wall.append(perf_counter_ns()-start)
                if raw!=reference:
                    raise ValueError("fresh process mismatch")
            measurements[workers]=dict(kernel_ns=times,wall_ns=wall,
                kernel_per_second=round(count*1e9/median(times)),
                wall_per_second=round(count*1e9/median(wall)))
        trained=groups["55a"]
        workers=min(measurements,key=lambda k:median(measurements[k]["wall_ns"]))
        expected=_ratings(trained,reference[:len(trained)*len(_choices())*_TRACE.size])
        full_ns: list[int]=[]
        compact_ns: list[int]=[]
        for _ in range(5):
            start=perf_counter_ns()
            raw,_=_run(exe,[r.view for r in trained],workers,1)
            full=_ratings(trained,raw)
            weights=_winner(full)
            full_ns.append(perf_counter_ns()-start)
            start=perf_counter_ns()
            compact=_compact(exe,trained,workers)
            choice=_winner(compact)
            compact_ns.append(perf_counter_ns()-start)
            if (weights!=(5,0,1) or raw!=reference[:len(raw)] or choice!=weights
                    or compact!=expected or full!=expected):
                raise ValueError("training result changed")
    return dict(cities=len(views),trajectories=count,states=count*10,
                digest=hashlib.sha256(reference).hexdigest(),kernel=hashlib.sha256(_CPP.read_bytes()).hexdigest(),
                python_ns=python_ns,python_per_second=round(count*1e9/python_ns),workers=measurements,
                training=dict(workers=workers,starts=len(trained),weights=weights,
                              full_ns=full_ns,compact_ns=compact_ns))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("--fit",action="store_true",help="只训练 55a，不读取复验数据")
    args=parser.parse_args()
    print(json.dumps(_fit_fast(args.game) if args.fit else _benchmark(args.game),indent=2))
