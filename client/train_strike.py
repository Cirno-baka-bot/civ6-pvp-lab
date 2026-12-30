"""核对本地版本后，将固定训练程序通过标准输入交给计算虚拟机。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from client import vm_check
from code_probe import DLL_SHA256, MOD_DIGESTS, verify_inputs

ROOT = vm_check.ROOT
FINISH = """
model = train()
model['guest'] = dict(kernel=os.uname().release, uid=os.getuid(),
    cpu_count=len(os.sched_getaffinity(0)), nice=os.nice(0),
    maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""


def run(game: Path, target: Path) -> None:
    verify_inputs(game)
    if target.exists() or target.resolve().parent != (ROOT / "runs").resolve():
        raise ValueError("需使用 runs 内的新文件名")
    vm_check._check_memory()
    source = "\n".join([vm_check._SETUP, (ROOT / "code_probe.py").read_text(encoding="utf8"),
                        (ROOT / "strike_fit.py").read_text(encoding="utf8"), FINISH]).encode()
    command = tuple({"10": "45", "--cpu=5": "--cpu=30"}.get(token, token)
                    for token in vm_check._COMMAND)
    result = subprocess.run(command, input=source, capture_output=True, timeout=60)
    if result.returncode:
        raise RuntimeError(f"guest exit {result.returncode}: {result.stderr[:500]!r}")
    data = json.loads(result.stdout)
    guest = data["guest"]
    if (guest["uid"], guest["cpu_count"], guest["nice"]) != (65534, 1, 15):
        raise ValueError("guest resource constraints failed")
    data.update(dll=DLL_SHA256, mods=MOD_DIGESTS, source_sha256=hashlib.sha256(source).hexdigest())
    with target.open("x", encoding="utf8") as stream:
        json.dump(data, stream, indent=2)
    print(json.dumps([guest, data["report"], data["support"]]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    run(args.game, args.target)
