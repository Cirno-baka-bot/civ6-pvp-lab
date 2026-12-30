"""每一项必须可达并且仅出现一次，包含没有边的节点。"""
import shutil
import unittest

from client.check_routes import execute, reference, verify_trace
from research_path import Research

TREE=Research({"TECH_ASTROLOGY":frozenset(), "TECH_SAILING":frozenset(),
               "TECH_CELESTIAL_NAVIGATION":frozenset({"TECH_SAILING"})},frozenset())


class RouteTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"), "requires texlua")
    def test_isolated_and_final(self) -> None:
        goals=["TECH_ASTROLOGY","TECH_CELESTIAL_NAVIGATION"]
        rows=execute([goals],sorted(TREE.parents),["TECH_CELESTIAL_NAVIGATION>TECH_SAILING"],
                     [-1.0]+[0.0]*7)
        self.assertEqual(rows,[["TECH_ASTROLOGY","TECH_SAILING","TECH_CELESTIAL_NAVIGATION"]])
        self.assertEqual(verify_trace(TREE,goals,rows[0]),reference(TREE,goals))

    def test_invalid(self) -> None:
        goals=["TECH_CELESTIAL_NAVIGATION"]
        for route in ([],["TECH_SAILING"],["TECH_CELESTIAL_NAVIGATION","TECH_SAILING"],
                      ["TECH_SAILING","TECH_SAILING","TECH_CELESTIAL_NAVIGATION"],["TECH_ASTROLOGY"]):
            with self.assertRaises(ValueError):
                verify_trace(TREE,goals,route)
