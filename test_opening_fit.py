"""用独立枚举和 Lua 对照检验多目标研究排序。"""
from itertools import permutations
import json
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from opening_fit import costs, features, fit_rank, score

ROOT = Path(__file__).resolve().parent


def enumerate_first(paths: list[int], first: int) -> int:
    """独立尝试目标的全部排列，累加每个目标解锁时的累计项目数。"""
    others = [p for j,p in enumerate(paths) if j!=first]
    if any((p & paths[first])==p for p in others):
        return -1
    values: list[int] = []
    for order in permutations(others):
        done = paths[first]
        total = done.bit_count()
        for item in order:
            done |= item
            total += done.bit_count()
        values.append(total)
    return min(values)


def lua_consistency(weights: list[float]) -> None:
    rng = Random(441)
    rank = (ROOT / "client/opening_rank.lua").read_text(encoding="utf8")
    script = ["local rank=(function()", rank, "end)()",
              "local w=" + json.dumps(weights).replace("[","{").replace("]","}")]
    for _ in range(300):
        paths = rng.sample(range(1, 1024), 6)
        values = costs(paths)
        valid = [i for i,v in enumerate(values) if v>=0]
        scores = {j: score(features(paths,j),weights) for j in valid}
        expected = max(valid, key=scores.get)
        sets = [[i for i in range(10) if p>>i & 1] for p in paths]
        table = json.dumps(sets).replace("[", "{").replace("]", "}")
        script.append(f"do local best,s=rank({table},w); assert(best=={expected+1})")
        for j in range(6):
            if j in scores:
                script.append(f"assert(math.abs(s[{j+1}]-({scores[j]}))<1e-8)")
            else:
                script.append(f"assert(s[{j+1}]==nil)")
        script.append("end")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "check.lua"
        path.write_text("\n".join(script),encoding="utf8")
        subprocess.run(["texlua",str(path)],timeout=15,check=True)


class Ordering(unittest.TestCase):
    def test_enumerate(self) -> None:
        rng = Random(9951)
        for _ in range(100):
            paths = rng.sample(range(1, 256), 6)
            self.assertEqual(costs(paths), [enumerate_first(paths,j) for j in range(6)])

    def test_invalid_and_empty(self) -> None:
        for item in ([], [1,1], [0,1], [-1]):
            with self.assertRaises(ValueError):
                costs(item)
        with self.assertRaises(ValueError):
            fit_rank([])

    def test_nested_and_shared(self) -> None:
        self.assertEqual(costs([1,3,4,12]), [10,-1,10,-1])
        self.assertEqual(costs([1,2,6]), [6,6,-1])
        self.assertEqual(costs([3,5,24]), [10,10,11])

    @unittest.skipUnless(shutil.which("texlua"), "requires texlua")
    def test_lua(self) -> None:
        lua_consistency([0.18,0.35,0.69,-0.18,-0.9,0.2,0.35,-0.18])
