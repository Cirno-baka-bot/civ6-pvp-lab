"""本机 XP2 代码路径的合成边界用例，不读取人类对局。"""

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from code_probe import (
    _equal_strength_pairs, _food_q8, _production_q8, _research_q8, _surviving_hp,
    damage_counts, district_cost, growth_food, mod_digest, verify_build, wound_q8,
)


class CodeProbeTests(unittest.TestCase):
    def test_production_limit_excludes_carried_amount(self) -> None:
        self.assertEqual(_production_q8(2560, 1024, 2048, 2048), (0, 0))
        self.assertEqual(_production_q8(2560, 1024, 3840, 3072), (0, 512))
        self.assertEqual(_production_q8(2560, 1024, 2561, 3072), (0, 1))
        self.assertEqual(_production_q8(2560, 0, 2559, 3072), (1, 0))
        self.assertEqual(_production_q8(2560, 0, 2560, 2560), (0, 0))
        with self.assertRaises(ValueError):
            _production_q8(1, -1, 2, 2)

    def test_research_conserves_income_across_empty_then_valid_queue(self) -> None:
        empty = _research_q8(None, 768, 256)
        self.assertEqual(empty, (None, 1024))
        self.assertEqual(_research_q8(2560, empty[1], 2048), (0, 512))
        self.assertEqual(_research_q8(2560, 1024, 1536), (0, 0))
        self.assertEqual(_research_q8(2560, 1024, 1535), (1, 0))
        with self.assertRaises(ValueError):
            _research_q8(0, 0, 256)

    def test_growth_multiplier_only_changes_positive_food(self) -> None:
        self.assertEqual(_food_q8(769, 128), 384)
        self.assertEqual(_food_q8(-769, 128), -769)
        self.assertEqual(_food_q8(0, 0), 0)
        self.assertEqual(_food_q8(256, 0), 0)
        with self.assertRaises(ValueError):
            _food_q8(256, -1)

    def test_consecutive_equal_strength_hits_match_exhaustive_counts(self) -> None:
        pairs = _equal_strength_pairs()
        self.assertEqual(pairs.total(), 2**32)
        self.assertEqual(len(pairs), 144)
        for damage, count in damage_counts(0).items():
            self.assertEqual(sum(n for (x, _), n in pairs.items() if x == damage), count * 65536)
            self.assertEqual(sum(n for (_, y), n in pairs.items() if y == damage), count * 65536)
        # 独立 C 循环逐个计数全部 2**32 个状态。
        self.assertEqual(pairs[24, 24], 29_833_446)
        self.assertEqual(sum(n for (x, y), n in pairs.items() if x == y), 357_913_968)
        wins = sum(n for (x, y), n in pairs.items() if _surviving_hp(20, 20, x, y)[0])
        self.assertEqual(wins, 2_326_440_635)

    def test_double_lethal_uses_excess_damage_and_favors_attacker_on_ties(self) -> None:
        self.assertEqual(_surviving_hp(17, 20, 20, 17), (1, 0))
        self.assertEqual(_surviving_hp(17, 20, 26, 23), (1, 0))
        self.assertEqual(_surviving_hp(17, 20, 26, 24), (0, 1))
        self.assertEqual(_surviving_hp(17, 20, 26, 22), (1, 0))
        self.assertEqual(_surviving_hp(17, 20, 26, 0), (17, 0))
        self.assertEqual(_surviving_hp(17, 20, 12, 18), (0, 8))
        self.assertEqual(_surviving_hp(100, 80, 27, 33), (67, 53))
        with self.assertRaises(ValueError):
            _surviving_hp(0, 20, 26, 23)

    def test_code_changes_invalidate_mod_digest(self) -> None:
        with TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(ValueError):
                mod_digest(root)
            script = root / "rule.sql"
            script.write_bytes(b"1")
            digest = mod_digest(root)
            (root / "icon.dds").write_bytes(b"2")
            self.assertEqual(mod_digest(root), digest)
            script.write_bytes(b"2")
            self.assertNotEqual(mod_digest(root), digest)

    def test_build_mismatch_is_rejected(self) -> None:
        with TemporaryDirectory() as folder:
            binary = Path(folder) / "different.dll"
            binary.write_bytes(b"not the audited build")
            with self.assertRaisesRegex(ValueError, "DLL"):
                verify_build(binary)

    def test_all_high_words_cover_twelve_buckets_not_thirteen(self) -> None:
        observed = damage_counts(0)
        self.assertEqual(observed, Counter(24 + (x * 12 >> 16) for x in range(65536)))
        self.assertEqual(set(observed), set(range(24, 36)))
        self.assertEqual(observed[24], 5462)
        self.assertEqual(sum(observed.values()), 65536)

    def test_fixed_point_delta_and_rounding(self) -> None:
        self.assertEqual(wound_q8(80), 510)
        self.assertEqual(wound_q8(91), 230)
        self.assertEqual(wound_q8(89), 280)
        incoming = damage_counts(5 * 256 - wound_q8(80))
        outgoing = damage_counts(wound_q8(80) - 5 * 256)
        self.assertEqual((min(incoming), max(incoming)), (27, 39))
        self.assertNotIn(32, incoming)
        self.assertEqual(outgoing[27], 10923)
        self.assertEqual(sum(n for d, n in incoming.items() if d >= 30), 49152)
        for hp in (0, 101):
            with self.assertRaises(ValueError):
                wound_q8(hp)

    def test_campus_threshold_and_truncation_order(self) -> None:
        self.assertEqual(district_cost(2, 3, 0, 0), 27)
        self.assertEqual(district_cost(3, 3, 1, 0), 27)
        self.assertEqual(district_cost(3, 3, 0, 0), 16)
        self.assertEqual(district_cost(4, 3, 1, 10), 30)
        self.assertEqual(district_cost(4, 3, 2, 10), 51)
        self.assertEqual(district_cost(0, 0, 0, 0), 27)
        with self.assertRaises(ValueError):
            district_cost(-1, 2, 0, 0)

    def test_online_growth(self) -> None:
        self.assertEqual([growth_food(n) for n in (1, 2, 3, 4)], [7, 12, 16, 22])
        with self.assertRaises(ValueError):
            growth_food(0)
