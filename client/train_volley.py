"""核对本机 XP2 和 PVP 文件，在 PvPLab-Calc 中一次性训练远程首击排序。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

from client import vm_check
from code_probe import DLL_SHA256, MOD_DIGESTS, verify_inputs

ROOT=vm_check.ROOT


def source(game: Path) -> bytes:
    return _source(game,None)


def _source(game: Path,extra: str | None) -> bytes:
    verify_inputs(game)
    data=game/"Base/Assets/Gameplay/Data/Units.xml"
    row=ET.parse(data).find("./Units/Row[@UnitType='UNIT_ARCHER']")
    if row is None or tuple(row.get(name) for name in ("RangedCombat","Combat","Range"))!=("25","15","2"):
        raise ValueError("base archer changed")
    call="model=train_volley()" if extra is None else "model=train_refined()"
    finish="\n"+call+"""
model["guest"]=dict(kernel=os.uname().release,uid=os.getuid(),cores=len(os.sched_getaffinity(0)),
   nice=os.nice(0),peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
   seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""
    parts=[vm_check._SETUP,(ROOT/"code_probe.py").read_text(encoding="utf8"),
           (ROOT/"volley_fit.py").read_text(encoding="utf8")]
    if extra is not None:
        parts.append(extra)
    return "\n".join([*parts,finish]).encode()


def run(game: Path,target: Path) -> None:
    _train(source(game),target)


def _train(script: bytes,target: Path) -> None:
    if target.exists() or target.resolve().parent!=(ROOT/"runs").resolve():
        raise ValueError("new file in runs/ required")
    vm_check._check_memory()
    command=list(vm_check._COMMAND)
    command[command.index("--cpu=5")]="--cpu=60"
    command[command.index("10")]="75"
    result=subprocess.run(command,input=script,capture_output=True,timeout=90)
    if result.returncode:
        raise RuntimeError(f"guest exit {result.returncode} {result.stderr[-600:]!r}")
    data=json.loads(result.stdout)
    guest=data["guest"]
    if (guest["uid"],guest["cores"],guest["nice"])!=(65534,1,15):
        raise ValueError("guest resource check")
    print(json.dumps(data))
    data.update(source_sha256=hashlib.sha256(script).hexdigest(),dll=DLL_SHA256,mods=MOD_DIGESTS)
    with target.open("x",encoding="utf8") as stream:
        json.dump(data,stream,indent=2)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    run(args.game,args.target)
