"""在计算客机用两张训练图选择接近目标的权重，保留独立地图检查。"""
from pathlib import Path
import argparse
import hashlib
import json

from client import train_explore, vm_check
from client.train_volley import _train
from code_probe import DLL_SHA256,MOD_DIGESTS,verify_inputs
from explore_fit import adjacent
from rally_fit import rally_scores


def source(game: Path) -> bytes:
    verify_inputs(game)
    fields=train_explore.inputs(game,train_explore.TRAIN)
    code="""
weights=[(0,0)]+[(a,b) for a in range(-3,4) for b in range(-3,4) if a or b]
results={name:rally_scores(*args[:4],adjacent,weights,9241+i)[1] for i,(name,args) in enumerate(fields.items())}
scores=[sum(group) for group in zip(*results.values())]
best=max(range(len(weights)),key=lambda i:(scores[i],-sum(map(abs,weights[i]))))
model=dict(scope="visible-rally",weights=weights[best],candidates=len(weights),pairs_per_map=48*48,
           training={name:[counts[0],counts[best]] for name,counts in results.items()},
           guest=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
                      peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      seconds=round(time.monotonic()-start,4)))
print(json.dumps(model))
"""
    return "\n".join([vm_check._SETUP,(vm_check.ROOT/"explore_fit.py").read_text(encoding="utf8"),
                      (vm_check.ROOT/"rally_fit.py").read_text(encoding="utf8"),"fields="+repr(fields),code]).encode()


def _weights(game: Path,path: Path) -> tuple[int,int]:
    model=json.loads(path.read_bytes())
    if (model["scope"]!="visible-rally" or model["source_sha256"]!=hashlib.sha256(source(game)).hexdigest()
            or model["dll"]!=DLL_SHA256 or model["mods"]!=MOD_DIGESTS):
        raise ValueError("rally source changed")
    a,b=model["weights"]
    if any(type(i) is not int or abs(i)>3 for i in (a,b)):
        raise ValueError("invalid weights")
    return a,b


def review(game: Path,path: Path) -> dict[str,tuple[int,list[int]]]:
    a,b=_weights(game,path)
    maps=train_explore.inputs(game,train_explore.HELD)
    return {name:rally_scores(*args[:4],adjacent,[(0,0),(a,b)],50111+i,sources=None)
            for i,(name,args) in enumerate(maps.items())}


def verified(game: Path) -> tuple[int,int]:
    path=vm_check.ROOT/"runs/rally-02.json"
    if hashlib.sha256(path.read_bytes()).hexdigest()!="5b683455d9b7a61950aec9f6a63011dd47f47c580be8c876d5229b608cea3920":
        raise ValueError("unknown rally model")
    return _weights(game,path)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    _train(source(args.game),args.target)
    print(json.dumps(review(args.game,args.target)))
