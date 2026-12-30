"""训练、选模、模型复用及换边评估的隔离检查。"""

import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from melee import _ZERO
from refine_melee import _HOLDOUT, _START, _SELECT, _normalized
from train_melee import _SHIFT, _VALID, _TEST, _interval, _load, _paired, _save, _train


class TrainingTests(unittest.TestCase):
    def test_reproducible_updates_and_snapshots(self) -> None:
        history = _train(1, (32, 64))
        self.assertEqual(history, _train(1, (32, 64)))
        self.assertNotEqual(history[0], history[1])
        self.assertNotEqual(history[0][0], history[0][1])
        self.assertNotEqual(history[0][0], _ZERO)
        with self.assertRaises(ValueError):
            _train(0, (12,))

    def test_swapped_seats_no_side_advantage_for_same_policy(self) -> None:
        a, b = _train(0, (32,))[0]
        for k in (-1, 0, 1, 2):
            first, second, both = _paired((a, a, 76, 50, k))
            self.assertEqual(first+second, 50)
            self.assertEqual(both, 0)
            x, y, _ = _paired((a, b, 76, 50, k))
            u, v, _ = _paired((b, a, 76, 50, k))
            self.assertEqual((x+v, y+u), (50, 50))
        with self.assertRaises(ValueError):
            _paired((a, b, _TEST, 50, 9))

    def test_seed_blocks_and_pair_error(self) -> None:
        blocks = [8 << 30, _START, _SELECT, _VALID, _HOLDOUT, _TEST, _SHIFT]
        self.assertTrue(all(b-a > 2000000 for a,b in zip(blocks[:-1], blocks[1:], strict=True)))
        self.assertEqual(_interval(65, 35, 0, 100), (.5,.5,.5))
        rate, lo, hi = _interval(50, 50, 50, 100)
        self.assertAlmostEqual(rate, .5)
        self.assertLess(lo, .41)
        self.assertGreater(hi, .59)

    def test_model_roundtrip_and_invalid(self) -> None:
        with TemporaryDirectory() as folder:
            path = Path(folder) / "policy.json"
            w = _normalized(_train(0, (16,))[0][0])
            self.assertAlmostEqual(math.sumprod(w,w), len(w))
            self.assertEqual(_save(path, w), w)
            with self.assertRaises(FileExistsError):
                _save(path, w)
            bad = Path(folder) / "unknown.json"
            bad.write_text('{"format":"wrong","weights":[]}', encoding="utf8")
            with self.assertRaises(ValueError):
                _load(bad)
            with self.assertRaises(ValueError):
                _normalized(_ZERO)
