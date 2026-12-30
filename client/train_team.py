"""从已有探路模型起步，训练同一方两支部队轮流选格。"""
import argparse
import hashlib
import json
from pathlib import Path
from random import Random

from client import train_explore, vm_check
from client.train_volley import _train
from code_probe import DLL_SHA256, MOD_DIGESTS
from explore_fit import adjacent

ROOT=vm_check.ROOT


def dispersed_starts(width: int,height: int,wrap: bool,land: list[int],starts: list[int]) -> list[int]:
    """只从训练图补充落点，模拟训练用地形，实际起点不受影响。"""
    rng=Random(440911)
    tiles=set(land)
    choices=[i for i in sorted(tiles-set(starts)) if len(tiles.intersection(adjacent(width,height,wrap,i)))>=2]
    return sorted(starts+rng.sample(choices,32))


def source(game: Path,explore: Path,dispersed: bool=False) -> bytes:
    weights=train_explore.verified(game,explore)
    maps=train_explore.inputs(game,train_explore.TRAIN)
    if dispersed:
        for args in maps.values():
            args[-1]=dispersed_starts(*args)
    finish="""
model=fit_team([TeamField(*args) for args in maps.values()],base)
model["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""
    return "\n".join([vm_check._SETUP,(ROOT/"explore_fit.py").read_text(encoding="utf8"),
                      (ROOT/"team_fit.py").read_text(encoding="utf8"),"maps="+repr(maps),
                      "base="+repr(weights),finish]).encode()


def verified(game: Path,model: Path,explore: Path,dispersed: bool=False) -> list[int]:
    data=json.loads(model.read_text(encoding="utf8"))
    if (data.get("scope")!="two-unit-land-search" or data.get("dll")!=DLL_SHA256 or data.get("mods")!=MOD_DIGESTS
            or data.get("source_sha256")!=hashlib.sha256(source(game,explore,dispersed)).hexdigest()):
        raise ValueError("team search sources changed")
    weights: list[int]=data["weights"]
    train_explore.literal(weights)
    return weights


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("game","explore","target"):
        parser.add_argument(key,type=Path)
    parser.add_argument("--dispersed",action="store_true")
    args=parser.parse_args()
    _train(source(args.game,args.explore,args.dispersed),args.target)
