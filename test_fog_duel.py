"""验证观测隔离、可重放训练和冻结评估。"""

import unittest

from fog_duel import _Agent, _evaluate, _observe, _train


class FogDuelTests(unittest.TestCase):
    def test_hidden_route_never_changes_observation(self) -> None:
        for turns in (1, 2):
            self.assertEqual(_observe(turns, 0, False), _observe(turns, 1, False))
        self.assertNotEqual(_observe(2, 0, True), _observe(2, 1, True))
        with self.assertRaises(ValueError):
            _observe(1, 0, True)

    def test_exact_initial_and_blind_baselines(self) -> None:
        self.assertAlmostEqual(_evaluate(_Agent(True))[0], 5 / 12)
        for agent in _train(17, 1000, False):
            self.assertEqual(_evaluate(agent), (0.5, 0.0, 0.0))

    def test_both_agents_learn_and_evaluation_is_frozen(self) -> None:
        a, b = _train(17, 15000, True)
        self.assertIsNot(a.weights, b.weights)
        for agent in (a, b):
            before = {key: list(row) for key, row in agent.weights.items()}
            win, late, early = _evaluate(agent)
            self.assertTrue(0.70 < win <= 0.75)
            self.assertLess(late, 0.1)
            self.assertGreater(early, 0.9)
            self.assertEqual(before, agent.weights)
            self.assertEqual(agent.trace, [])

    def test_training_is_reproducible(self) -> None:
        self.assertEqual(_train(101, 300, True)[0].weights, _train(101, 300, True)[0].weights)
        with self.assertRaises(ValueError):
            _train(0, -1, True)
