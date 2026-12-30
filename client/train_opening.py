"""只把固定研究前置集合和排序代码传入 PvPLab-Calc。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from client import vm_check
from code_probe import DLL_SHA256, MOD_DIGESTS
from research_path import load

ROOT = vm_check.ROOT
FINISH = """
model=train_opening(graph)
model["guest"]=dict(kernel=os.uname().release, uid=os.getuid(), cores=len(os.sched_getaffinity(0)),
                    nice=os.nice(0), peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""


def inputs(game: Path) -> tuple[dict[str, list[str]], bytes]:
    tree = load(game)
    paths = {n: sorted(tree.needed({n}, set())) for n in sorted(tree.parents) if n not in tree.dynamic}
    source = "\n".join((vm_check._SETUP, (ROOT / "opening_fit.py").read_text(encoding="utf8"),
                        "graph=" + json.dumps(paths, sort_keys=True), FINISH)).encode()
    return paths, source


def run(game: Path, target: Path) -> None:
    if target.exists() or target.resolve().parent != (ROOT / "runs").resolve():
        raise ValueError("new runs/ file required")
    _, source = inputs(game)
    vm_check._check_memory()
    command = list(vm_check._COMMAND)
    command[command.index("--cpu=5")] = "--cpu=45"
    command[command.index("10")] = "60"
    result = subprocess.run(command, input=source, capture_output=True, timeout=80)
    if result.returncode:
        raise RuntimeError(f"guest failure {result.returncode} {result.stderr[:500]!r}")
    data = json.loads(result.stdout)
    guest = data["guest"]
    if (guest["uid"], guest["cores"], guest["nice"]) != (65534, 1, 15):
        raise ValueError("unexpected environment")
    print(json.dumps(data))
    data.update(source_sha256=hashlib.sha256(source).hexdigest(), dll=DLL_SHA256, mods=MOD_DIGESTS)
    with target.open("x", encoding="utf8") as out:
        json.dump(data, out, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    run(args.game, args.target)
