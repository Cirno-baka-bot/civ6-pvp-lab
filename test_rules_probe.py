"""只测证据边界，无需本机游戏文件。"""
import sqlite3
import unittest

from rules_probe import _leaders, _check, _Rule, _markers


class RulesTests(unittest.TestCase):
    def test_header_requires_unique_known_pairs(self) -> None:
        data = b"LOC_LEADER_X_NAME\0\0LOC_CIVILIZATION_A_DESCRIPTION\0"
        self.assertEqual(_leaders(data, {"CIVILIZATION_A"}), {"CIVILIZATION_A": "LEADER_X"})
        for raw in [data * 2, data[:-1], data.replace(b"_A_", b"_Z_"), b"LEADER_X"]:
            with self.assertRaises(ValueError):
                _leaders(raw, {"CIVILIZATION_A"})

    def test_static_checks_are_separate_from_unknown_city_conditions(self) -> None:
        rules = {"unit": _Rule(("a", "b"), "trait", 2, ("district", "resource"))}
        self.assertEqual(_check(rules, "unit", {"a","b"}, {"trait"}, 2), ())
        self.assertEqual(_check(rules, "unit", {"a"}, set(), 1), ("b", "trait", "人口<2"))
        with self.assertRaises(ValueError):
            _check(rules, "unknown", set(), set(), 1)

    def test_base_cavalry_bonus_is_rejected_for_pvp(self) -> None:
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE Buildings AS SELECT 'BUILDING_WALLS' BuildingType,80 Cost,
                50 OuterDefenseHitPoints,0 OuterDefenseStrength,NULL PrereqDistrict
                UNION ALL SELECT 'BUILDING_GILDED_Shipyard',250,NULL,NULL,'DISTRICT_HARBOR';
            CREATE TABLE Districts AS SELECT 'DISTRICT_DAM' DistrictType,54 Cost;
            CREATE TABLE Moments AS SELECT 'MOMENT_PLAYER_MET_ALL_MAJORS' MomentType,15 EraScore
                UNION ALL SELECT 'MOMENT_PLAYER_MET_ALL_MAJORS_FIRST_IN_WORLD',15;
            CREATE TABLE ModifierArguments AS SELECT 'TRAIT_EXTRALIGHTCAVALRY' ModifierId,
                'Amount' Name,'0' Value UNION ALL SELECT 'TRAIT_EXTRASAKAHORSEARCHER','Amount','0';
        """)
        _markers(db)
        db.execute("UPDATE ModifierArguments SET Value='1' WHERE ModifierId='TRAIT_EXTRALIGHTCAVALRY'")
        with self.assertRaises(ValueError):
            _markers(db)

    def test_research_requires_all_direct_parents(self) -> None:
        rules = {"t": _Rule(("a", "b"))}
        self.assertEqual(_check(rules, "t", {"a"}, set(), None), ("b",))
        self.assertEqual(_check(rules, "t", {"a","b"}, set(), None), ())
