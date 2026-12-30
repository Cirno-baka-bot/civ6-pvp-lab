"""在计算虚拟机中训练普通远程与近战的联合选择。"""
import argparse
import hashlib
import json
import math
from pathlib import Path

from client import vm_check
from client.train_volley import _train
from client.combat_table import LIMIT,STEPS
from code_probe import DLL_SHA256,MOD_DIGESTS,verify_inputs,wound_q8

ROOT=vm_check.ROOT


def source(game: Path) -> bytes:
    verify_inputs(game)
    ui=(game/"Base/Assets/UI/WorldInput.lua").read_bytes()
    if b"UnitManager.GetMoveToPathEx" not in ui or b"MODIFIER_IS_TARGET" not in ui:
        raise ValueError("unexpected targeting interface")
    finish="""
model=train_support()
model["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""
    return "\n".join([vm_check._SETUP,"world_input="+repr(hashlib.sha256(ui).hexdigest()),
                      *((ROOT/name).read_text(encoding="utf8") for name in
                        ("code_probe.py","volley_fit.py","support_fit.py")),finish]).encode()


def _combat_bins(limit: int,steps: tuple[tuple[int,tuple[int,...]],...]) -> str:
    lines=["local combatLimit="+str(limit),"local bins={"]
    for q,current in steps:
        lines.append("{"+str(q)+",{"+",".join(map(str,current))+"}},")
    return "\n".join([*lines,"}"])


def module(weights: list[float]) -> str:
    if (not isinstance(weights,list) or len(weights)!=9 or not any(weights) or
            any(type(w) not in (int,float) or not math.isfinite(w) or abs(w)>100 for w in weights)):
        raise ValueError("invalid support model")
    lines=["local weights={"+",".join(map(str,weights))+"}",
           "local wound={"+",".join(str(wound_q8(i)) for i in range(1,101))+"}",
           _combat_bins(LIMIT,STEPS),(ROOT/"client/support_rank.lua").read_text(encoding="utf8")]
    return "\n".join(lines)


def verified(game: Path,path: Path) -> list[float]:
    data=json.loads(path.read_text(encoding="utf8"))
    if (data.get("scope")!="one-shot-one-melee" or data.get("dll")!=DLL_SHA256
            or data.get("mods")!=MOD_DIGESTS or data.get("source_sha256")!=hashlib.sha256(source(game)).hexdigest()):
        raise ValueError("support inputs changed")
    weights: list[float]=data["weights"]
    module(weights)
    return weights


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    _train(source(args.game),args.target)
