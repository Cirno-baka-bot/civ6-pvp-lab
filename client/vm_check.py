"""在指定的 WSL2 计算环境中一次性复核局部数值，不运行游戏。"""
from pathlib import Path
import argparse
import ctypes
import json
import subprocess
import time


DISTRO = "PvPLab-Calc"
ROOT = Path(__file__).resolve().parents[1]
_COMMAND = (
    "wsl.exe", "--distribution", DISTRO, "--user", "nobody", "--cd", "/", "--exec",
    "/usr/bin/nice", "-n", "15", "/usr/bin/timeout", "-k", "1", "10",
    "/usr/bin/prlimit", "--as=134217728", "--cpu=5", "/usr/bin/python3", "-I", "-B", "-S", "-"
)

# A controlled source bundle is delivered over stdin. No save files or user logs.
_SETUP = """
from __future__ import annotations
import os, resource, json, time
start = time.monotonic()
if os.getuid() != 65534 or os.environ.get('WSL_INTEROP') or os.environ.get('WSL_DISTRO_NAME') != 'PvPLab-Calc':
    raise SystemExit('unexpected guest or interop')
with open('/proc/mounts', encoding='utf8') as mounts:
    if any(line.split()[1] in ('/mnt/c','/mnt/d','/mnt/e') or 'aname=drvfs' in line for line in mounts):
        raise SystemExit('Windows drives mounted')
if 'microsoft-standard-WSL2' not in os.uname().release:
    raise SystemExit('requires WSL2')
os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
if os.nice(0)<15 or resource.getrlimit(resource.RLIMIT_AS)[0]!=134217728:
    raise SystemExit('resource limits not active')
__name__='code_probe'
"""
_WORK = """
pairs = _equal_strength_pairs()
examples = {
    'growth': [growth_food(p) for p in range(1,5)],
    'district': [district_cost(4,3,k,10) for k in (1,2)],
    'production_q8': _production_q8(2560,1024,3840,3072),
    'research_q8': _research_q8(2560,1024,2048),
    'food_q8': _food_q8(769,128),
    'damage_bins': len(pairs),
    'paired_states': sum(pairs.values()),
    'equal_damage': sum(n for (a,b),n in pairs.items() if a==b),
    'attacker_survives': sum(n for (a,b),n in pairs.items() if _surviving_hp(20,20,a,b)[0]),
}
print(json.dumps(dict(kernel=os.uname().release, uid=os.getuid(),
    cpu_count=len(os.sched_getaffinity(0)), nice=os.nice(0),
    maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    seconds=round(time.monotonic()-start,4), examples=examples)))
"""
_EXPECTED = {
    "growth": [7, 12, 16, 22], "district": [30, 51], "production_q8": [0, 512],
    "research_q8": [0, 512], "food_q8": 384, "damage_bins": 144,
    "paired_states": 4294967296, "equal_damage": 357913968, "attacker_survives": 2326440635,
}


def _check_memory() -> None:
    """用 Windows 内存状态在启动前检查物理内存与提交余量。"""
    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                    ("total", ctypes.c_uint64), ("free", ctypes.c_uint64),
                    ("commit", ctypes.c_uint64), ("available", ctypes.c_uint64),
                    ("rest", ctypes.c_uint64 * 3)]

    state = MemoryStatus()
    state.length = ctypes.sizeof(state)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
        raise ctypes.WinError()
    if min(state.free, state.available) < 2 * 1024**3:
        raise RuntimeError("宿主机物理内存或提交余量不足 2 GiB，跳过启动")


def run() -> dict[str, object]:
    """执行固定自检，拒绝缺失或不相符的结果。"""
    _check_memory()
    script = _SETUP + (ROOT / "code_probe.py").read_text(encoding="utf8") + "\n" + _WORK
    start = time.monotonic()
    result = subprocess.run(_COMMAND, input=script.encode(), capture_output=True, timeout=30)
    if result.returncode:
        error = result.stderr or result.stdout
        encoding = "utf-16le" if b"\0" in error else "utf8"
        raise RuntimeError(f"WSL {result.returncode} {error.decode(encoding, 'replace')[:400]}")
    data: dict[str, object] = json.loads(result.stdout)
    if (data.get("uid") != 65534 or data.get("cpu_count") != 1
            or data.get("nice") != 15 or data.get("examples") != _EXPECTED):
        raise ValueError(f"计算或进程限制不符 {data}")
    data["wall_seconds"] = round(time.monotonic() - start, 4)
    data["scope"] = "synthetic regression only"
    data["guest"] = DISTRO
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        output = json.dumps(run(), indent=2)
        if args.out:
            with args.out.open("x", encoding="utf8") as file:
                file.write(output+"\n")
        print(output)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
