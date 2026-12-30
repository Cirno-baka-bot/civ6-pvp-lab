"""在隔离计算机训练进军顺序，校验本机规则与模型。"""
import argparse
import hashlib
import json
from pathlib import Path

from client import vm_check
from client.train_volley import _train
from code_probe import DLL_SHA256, MOD_DIGESTS, verify_inputs

ROOT=vm_check.ROOT


def source(game: Path) -> bytes:
    verify_inputs(game)
    path=game/"Base/Assets/UI/Panels/UnitPanel.lua"
    ui=path.read_bytes()
    for key in (b"CombatManager.SimulateAttackInto", b"DefenseTypes.DISTRICT_OUTER",
                b"ComponentType.DISTRICT"):
        if key not in ui:
            raise ValueError("unexpected combat interface")
    finish="""
model=train_advance()
model["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""
    return "\n".join([vm_check._SETUP,"panel="+repr(hashlib.sha256(ui).hexdigest()),
                      (ROOT/"advance_fit.py").read_text(encoding="utf8"),finish]).encode()


def rank(weights: list[int]) -> str:
    if (not isinstance(weights,list) or len(weights)!=5 or not any(weights)
            or any(type(w) is not int or abs(w)>10**9 for w in weights)):
        raise ValueError("invalid advance weights")
    return "local weights={"+",".join(map(str,weights))+"}\n"+(ROOT/"client/advance_rank.lua").read_text(encoding="utf8")


def verified(game: Path,path: Path) -> list[int]:
    data=json.loads(path.read_text(encoding="utf8"))
    if (data.get("scope")!="advance-matching" or data.get("dll")!=DLL_SHA256
            or data.get("mods")!=MOD_DIGESTS or data.get("source_sha256")!=hashlib.sha256(source(game)).hexdigest()):
        raise ValueError("advance inputs changed")
    weights: list[int]=data["weights"]
    rank(weights)
    return weights


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    _train(source(args.game),args.target)
