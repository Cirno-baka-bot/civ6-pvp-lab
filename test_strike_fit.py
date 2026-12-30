"""训练数据切分、支持点选择和 Lua 结果一致性。"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from client.strike_pack import module
from code_probe import Q, _surviving_hp
from strike_fit import bins, cases, evaluate, fit, outcomes, probability, reference, split


class StrikeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.train, cls.test = split()
        cls.weights = reference()
        cls.rows = cases(25, 128, cls.train)
        cls.points = fit(cls.rows, cls.weights, 24)

    def test_separate_damage_patterns(self) -> None:
        self.assertEqual(self.test, list(range(-20*Q, 20*Q+1, Q)))
        self.assertTrue(set(map(bins, self.train)).isdisjoint(map(bins, self.test)))

    def test_joint_frequency_and_survival(self) -> None:
        labels = outcomes(20, 20, 0)
        self.assertEqual(sum(w for w, label in zip(self.weights, labels) if label == 1), 2326440635)
        self.assertEqual(probability(outcomes(100, 100, 0), self.points), (1, 0, 0))
        self.assertEqual(probability(outcomes(1, 100, 0), self.points), (0, 0, 1))

    def test_fit_and_holdout(self) -> None:
        self.assertEqual(fit(self.rows, self.weights, 24), self.points)
        m = evaluate(self.weights, self.points, self.test, 64)["metrics"]
        self.assertLess(m["learned"]["mse_sum"], m["preview"]["mse_sum"])
        self.assertLess(m["learned"]["mean_regret"], m["preview"]["mean_regret"])

    def test_reject_invalid(self) -> None:
        with self.assertRaises(ValueError):
            fit([], self.weights, 24)
        with self.assertRaises(ValueError):
            module([0]*23 + [True])
        with self.assertRaises(ValueError):
            probability(outcomes(20, 20, 0), [-1])
        with self.assertRaises(ValueError):
            outcomes(100, 100, 21*Q)

    @unittest.skipUnless(shutil.which("texlua"), "requires texlua")
    def test_lua(self) -> None:
        check_lua(self.points, self.weights, self.test)


def check_lua(points: list[int], weights: list[int], test: list[int]) -> None:
    lines = ["local s=(function()", module(points), "end)()",
             "assert(not s.estimate(20,20,0,20,20))",
             "assert(not s.estimate(20,20,21,19,20))",
             "assert(not s.estimate(0,20,0,0,20))"]
    rows = [(20, 20, 0), (100, 100, 0)] + cases(1890, 512, test)
    for a, b, d in rows:
        hit, counter = bins(d)
        x, y = _surviving_hp(a, b, hit[6], counter[6])
        labels = outcomes(a, b, d)
        kills = sum(w for n, w in zip(labels, weights) if n == 1)
        losses = sum(w for n, w in zip(labels, weights) if n == 2)
        fast = sum((0, 1, -1)[labels[p]] for p in points)
        lines.append(f"do local r=assert(s.estimate({a},{b},{d//Q},{a-x},{b-y})) "
                     f"assert(r.kill=={kills} and r.loss=={losses} and r.fast=={fast}) end")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "cross.lua"
        path.write_text("\n".join(lines), encoding="utf8")
        subprocess.run(["texlua", str(path)], check=True, timeout=20)
