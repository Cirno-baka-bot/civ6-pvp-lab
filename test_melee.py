"""局部交战与可见候选的确定性检查。"""

from collections import Counter
from random import Random
import unittest

from code_probe import Q, _damage_rolls, damage_counts
from melee import Preview, _Case, _ZERO, _encode, _exchange, _fight, _sample, _scenario, choose


class MeleeTests(unittest.TestCase):
    def test_damage_bins_and_lethal(self) -> None:
        for delta in (-20*Q, -1, 0, 154, 20*Q):
            rolls = _damage_rolls(delta)
            self.assertEqual(Counter(rolls[h * 12 >> 16] for h in range(65536)), damage_counts(delta))
        self.assertEqual(_exchange(100, 100, 0, None), (70, 70))
        self.assertEqual(_exchange(20, 20, 0, None), (1, 0))
        self.assertEqual(_exchange(100, 100, 0, 0), (76, 76))
        self.assertEqual(_exchange(100, 100, 0, 0xFFFFFFFF)[1], 65)

    def test_visible_candidates_only(self) -> None:
        a = Preview(0, 1, 52, 35, 30, 30)
        b = Preview(0, 2, 52, 30, 30, 30)
        model = (*_ZERO[:13], 1.0, *_ZERO[14:])
        self.assertEqual(choose([a, b], model), b)
        self.assertEqual(choose([b, a], model), b)
        self.assertIsNone(choose([], model))
        self.assertEqual(_encode([a, b]), _encode([Preview(4, 5, 52, 35, 30, 30),
                                                  Preview(4, 6, 52, 30, 30, 30)]))
        with self.assertRaises(ValueError):
            choose([a, a], model)
        with self.assertRaises(ValueError):
            choose([a, Preview(0, 2, 2, 30, 30, 30)], model)
        with self.assertRaises(ValueError):
            choose([a], (float("nan"), *_ZERO[1:]))
        with self.assertRaises(ValueError):
            Preview(0, 1, 0, 100, 30, 30)

    def test_two_seats_deaths_and_replay(self) -> None:
        for k in range(50):
            self.assertEqual(_fight(_Case((((100, 20),), ((1, 20),)), .5, k), (None, None)), 0)
            self.assertEqual(_fight(_Case((((1, 20),), ((100, 20),)), .5, k), (None, None)), 1)
            case = _scenario(k, k % 2 == 0)
            self.assertEqual(_fight(case, (None, _ZERO)), _fight(case, (None, _ZERO)))

    def test_gradient_direction(self) -> None:
        rows = _encode([Preview(0, 1, 52, 35, 30, 30), Preview(0, 2, 52, 30, 30, 30)])
        grad = list(_ZERO)
        index = _sample(rows, _ZERO, Random(3), grad)
        self.assertEqual(grad[13], index - 0.5)
