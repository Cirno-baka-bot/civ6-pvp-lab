"""静态前置及其与当前席位候选交集的确定性检查。"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from client.research_check import options
from client.strike_pack import module
from research_path import Research, audit

ROOT = Path(__file__).resolve().parent
MINE = "TECH_MINING"
BRONZE = "TECH_BRONZE_WORKING"
LAW = "CIVIC_CODE_OF_LAWS"
CRAFT = "CIVIC_CRAFTSMANSHIP"
DYNAMIC = "TECH_FUTURE_TECH"
TREE = Research({MINE: frozenset(), BRONZE: frozenset({MINE}), LAW: frozenset(),
                 CRAFT: frozenset({LAW}), DYNAMIC: frozenset()}, frozenset({DYNAMIC}))
LOG = "STRIKE1|snapshot|3|0|D:TECH_MINING;T:TECH_BRONZE_WORKING:0:1:0:10;TQ:;VQ:|end"


class PathTests(unittest.TestCase):
    def test_allowed_and_needed(self) -> None:
        self.assertEqual(TREE.next_options({BRONZE}, set(), {BRONZE, LAW}), [])
        self.assertEqual(TREE.next_options({BRONZE}, set(), {BRONZE, MINE, LAW}), [MINE])
        self.assertEqual(TREE.needed({BRONZE}, {BRONZE}), set())
        self.assertEqual(TREE.needed({BRONZE, MINE}, set()), {BRONZE, MINE})
        self.assertEqual(audit(TREE), dict(fixed=4, dynamic=1, edges=2, steps=6))

    def test_dynamic_and_unknown(self) -> None:
        for goal in (DYNAMIC, "UNKNOWN"):
            with self.assertRaises(ValueError):
                TREE.next_options({goal}, set(), set())
        with self.assertRaises(ValueError):
            TREE.next_options({MINE}, set(), {"UNKNOWN"})

    def test_research_log(self) -> None:
        self.assertEqual(options(TREE, LOG, {BRONZE})["candidates"], [BRONZE])
        disabled = LOG.replace(":0:1:0:", ":1:0:0:")
        self.assertEqual(options(TREE, disabled, {BRONZE})["candidates"], [])
        self.assertEqual(options(TREE, disabled, {BRONZE})["current"], {"T": BRONZE})

    def test_reject_bad_log(self) -> None:
        for bad in ("", LOG[:-1], LOG+"\n"+LOG, LOG.replace("TQ:", "VQ:"),
                    LOG.replace("TECH_MINING", BRONZE), LOG.replace("D:", "Z:"),
                    "STRIKE1|refuse|rules", LOG.replace(":0:1:0:", ":0:1:nan:")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                options(TREE, bad, {BRONZE})

    @unittest.skipUnless(shutil.which("texlua"), "requires texlua")
    def test_snapshot_to_planner(self) -> None:
        probe = (ROOT / "seat_probe.lua").read_text(encoding="utf8")
        sample = (ROOT / "client/strike_sample.lua").read_text(encoding="utf8")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "main.lua"
            path.write_text("local probe=(function()\n" + probe + "\nend)()\nlocal strike=(function()\n"
                            + module(list(range(24))) + "\nend)()\n" + sample, encoding="utf8")
            log = subprocess.check_output(["texlua", str(ROOT / "client/test_strike.lua"), str(path)],
                                          text=True, timeout=15)
        self.assertEqual(options(TREE, log, {BRONZE, CRAFT})["candidates"], [LAW, MINE])
