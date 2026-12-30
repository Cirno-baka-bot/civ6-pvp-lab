import unittest
from random import Random

from damage import distribution, integer_alternative, report, sample, strengths


class DamageTests(unittest.TestCase):
    def test_defender_only_gets_river_bonus(self) -> None:
        self.assertEqual(strengths(True), (20, 23))
        self.assertEqual(strengths(False), (20, 18))

    def test_equal_strength_and_endpoint(self) -> None:
        self.assertEqual(distribution(0), {n: 1 / 12 for n in range(24, 36)})
        self.assertEqual(integer_alternative(0), {n: 1 / 13 for n in range(24, 37)})

    def test_probability_and_threshold(self) -> None:
        for delta in range(-10, 11):
            for pmf in (distribution(delta), integer_alternative(delta)):
                self.assertAlmostEqual(sum(pmf.values()), 1.0)
                self.assertTrue(all(p > 0 for p in pmf.values()))
        self.assertEqual((min(distribution(-3)), max(distribution(-3))), (21, 31))
        self.assertEqual((min(distribution(3)), max(distribution(3))), (27, 40))
        self.assertNotIn(35, integer_alternative(3))
        self.assertAlmostEqual(distribution(3)[35], 0.073910, places=6)

    def test_threshold_by_direction_and_scenario(self) -> None:
        output = report(17, 100)
        self.assertIn("|渡河|20|23|守方|连续解析|26.1011|18.1258%|", output)
        self.assertIn("|无河|20|18|攻方|连续解析|27.1956|29.1782%|", output)

    def test_repeatability_and_near_theory(self) -> None:
        freq = sample(-3, Random(17), 100_000)
        self.assertEqual(freq, sample(-3, Random(17), 100_000))
        for n, prob in distribution(-3).items():
            self.assertAlmostEqual(freq[n], prob, delta=0.005)

    def test_invalid_trial_count_and_unsupported_extremes(self) -> None:
        with self.assertRaises(ValueError):
            sample(0, Random(0), 0)
        for delta in (-100, 100):
            with self.assertRaises(ValueError):
                distribution(delta)
