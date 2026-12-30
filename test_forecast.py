import unittest

from forecast import evaluate, features
from saves import METRICS, Series


class ForecastTests(unittest.TestCase):
    def test_cutoff_and_ended_seat(self) -> None:
        history: Series = {(s, k): tuple(range(n)) for s, n in [(1, 22), (2, 20)] for k in METRICS}
        model = evaluate(history, 12)
        self.assertEqual((model.train_count, model.test_count), (4, 8))
        self.assertEqual((model.previous_mae, model.mean_mae), (0, 0))
        changed = {k: v[:12] + tuple(z + 5 for z in v[12:]) for k, v in history.items()}
        self.assertEqual(evaluate(changed, 12).weights, model.weights)
        self.assertEqual(features(history, 1, 12), features(changed, 1, 12))
        for cutoff in (10, 17):
            with self.assertRaises(ValueError):
                evaluate(history, cutoff)

    def test_no_negative_index_for_early_turn(self) -> None:
        with self.assertRaises(ValueError):
            features({}, 1, 5)
