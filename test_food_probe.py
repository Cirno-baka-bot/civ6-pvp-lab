"""人口升降、溢出、隔离观测和历史档对照。"""
from pathlib import Path
import shutil
import struct
import subprocess
import unittest

from code_probe import Q
from food_probe import _step, _stock, _history, _opening, _observe, _modifier, _forecast, _congress, _verify_costs
from test_duel import GAME

ROOT = Path(__file__).resolve().parent


class FoodTests(unittest.TestCase):
    def test_migration_uses_decision_and_expires_at_next_session(self) -> None:
        call="61, WORLD CONGRESS, CALLED TO SESSION"
        vote="61, OPTIONS, WC_RES_MIGRATION_TREATY, 1, 2, 0"
        decided="61, RESOLUTION DECIDED, WC_RES_MIGRATION_TREATY, , 1, 1"
        rows=["PlayerChange: Food55|62|1|7|1|0|7|4|2|0.59765625|2|1|1|5|689,1,2,2",
              "PlayerChange: Food55|82|1|7|1|0|7|4|2|0.5|2|1|1|5|689,1,2,2"]
        cities=_observe(rows,{(61,1,7):(1,0),(81,1,7):(1,0)})
        self.assertEqual(_congress(cities,[call,vote,decided,call.replace("61","81")]),
                         {"affected":1,"hits":2,"errors":[]})
        for invalid in ([decided],[call,call],[call,decided,decided],[call,decided[:-1]+"9"]):
            with self.assertRaises(ValueError):
                _congress(cities,invalid)

    @unittest.skipUnless(GAME.is_dir() and (ROOT/"runs/local-55a/long/auto").is_dir(),"local trial 55")
    def test_observed_55_cities_match_saves_and_preserve_post_congress_residuals(self) -> None:
        _verify_costs()
        folder=ROOT/"runs/local-55a/long"
        lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        cities=_observe(lines,_history(GAME,folder))
        score=_forecast(cities,lines)
        self.assertEqual([score[k] for k in ("observed","modifier_hits","required_hits","surplus_hits",
                         "compared","frozen_exact","exact_both","exact_pop")],[574,453,574,574,563,534,546,562])
        report=_congress(cities,(folder/"World_Congress.csv").read_text(encoding="utf-8-sig").splitlines())
        self.assertEqual((report["affected"],report["hits"]),(109,562))
        self.assertEqual({(r["turn"],r["seat"],r["expected"]-r["observed"]) for r in report["errors"]},
                         {(81,1,1),(82,1,1)})

    def test_should_truncate_negative_amenity_penalty_before_housing(self) -> None:
        self.assertEqual([_modifier(-1,free) for free in (-5,-4,0,1,2)],[0,54,54,109,218])
        self.assertEqual([_modifier(n,2) for n in (-6,-3,0,3,5)],[0,180,256,281,307])

    def test_completed_granary_should_change_current_food_and_housing(self) -> None:
        lines=["PlayerChange: Food55|38|0|131073|3|3.25|16|7|1|0.25|3|2|2|9|891,1,2,2",
               "PlayerChange: Food55|39|0|131073|3|5.25|16|9|3|1|5|2|2|7|891,1,2,2",
               "PairTrial: PAIR5|1936|37|0|snapshot|131073|3|TECH_A|0|100|1|CIVIC_A|0|100|1|BUILDING_GRANARY|27|32|9"]
        cities=_observe(lines,{(37,0,131073):(3,832),(38,0,131073):(3,1344)})
        result=_forecast(cities,lines)
        self.assertEqual((result["frozen_exact"],result["exact_both"]),(0,1))
        result=_forecast(cities,lines[:-1]+[lines[-1].replace("|27|32|","|12|32|")])
        self.assertEqual(result["exact_both"],0)

    def test_settler_releases_housing_and_an_amenity_before_growth(self) -> None:
        lines=["PlayerChange: Food55|52|0|65536|9|7|50|27|9|0.42578125|10|4|5|20.703125|730,1,3,0",
               "PlayerChange: Food55|53|0|65536|8|16|44|25|9|1|10|4|4|21|730,0,3,0",
               "PairTrial: PAIR5|3441|51|0|snapshot|65536|9|TECH_A|0|100|1|CIVIC_A|0|100|1|UNIT_SETTLER|73|85|20.703125"]
        cities=_observe(lines,{(51,0,65536):(9,7*Q),(52,0,65536):(8,16*Q)})
        result=_forecast(cities,lines)
        self.assertEqual((result["frozen_exact"],result["exact_both"]),(0,1))

    def test_observations_require_complete_matching_snapshots(self) -> None:
        rows=["PlayerChange: Food55|2|0|65536|1|0|7|4|2|1|6|3|1|5|689,1,2,2/688,0,2,1",
              "PlayerChange: Food55|3|0|65536|1|2|7|4|2|1|6|3|1|5|689,1,2,2/688,0,2,1"]
        history={(1,0,65536):(1,0),(2,0,65536):(1,2*Q)}
        cities=_observe(rows,history)
        self.assertEqual(cities[1,0,65536].worked,(689,))
        self.assertEqual(cities[1,0,65536].net,2*Q)
        for bad in (rows[:1],rows+rows[:1],rows+["PlayerChange: Food55|refuse|2|0|error"],
                    [rows[0],rows[1].replace("|2|7|","|3|7|")],
                    [rows[0],rows[1].replace("688,0","689,1")],
                    [rows[0],rows[1].replace("|7|4|","|8|4|")]):
            with self.assertRaises(ValueError):
                _observe(bad,history)

    @unittest.skipUnless(shutil.which("texlua"), "requires texlua")
    def test_should_sample_only_the_opening_seat_and_visible_plots(self) -> None:
        result = subprocess.run(["texlua","client/test_lab_food.lua"],cwd=ROOT,text=True,
                                capture_output=True,check=True)
        self.assertEqual(result.stdout.strip(),"ok")

    def test_growth_threshold_equality_and_strict_carry_cap(self) -> None:
        self.assertEqual(_step(1,5*Q,2*Q,Q),(2,0))
        self.assertEqual(_step(1,5*Q,3*Q,128),(1,6*Q+128))
        self.assertEqual(_step(1,0,19*Q,Q),(2,12*Q))
        self.assertEqual(_step(1,0,19*Q+1,Q),(2,11*Q))
        self.assertEqual(_step(1,11*Q,2*Q,Q),(2,6*Q))

    def test_negative_surplus_uses_delta_without_growth_bonus(self) -> None:
        self.assertEqual(_step(2,Q,-Q,128),(2,0))
        self.assertEqual(_step(2,Q,-2*Q,128),(1,5*Q))
        self.assertEqual(_step(2,0,-9*Q,Q),(1,0))
        self.assertEqual(_step(1,0,-Q,0),(1,0))
        for args in ((0,0,0,Q),(1,-1,0,Q),(1,0,0,-1)):
            with self.assertRaises(ValueError):
                _step(*args)

    def test_stock_requires_unique_complete_segment(self) -> None:
        tag=bytes.fromhex("515decc0000000006de4f45600000000000200000017000000")
        good=tag+struct.pack("<i",1256)
        self.assertEqual(_stock(good),1256)
        for raw in (good+good,good[:-1],tag+struct.pack("<i",-1),good[1:]):
            with self.assertRaises(ValueError):
                _stock(raw)

    @unittest.skipUnless(GAME.is_dir() and (ROOT/"runs/local-54b/long/auto").is_dir(),"local trial 54")
    def test_capital_settler_and_growth_are_processed_in_the_same_interval(self) -> None:
        history=_history(GAME,ROOT/"runs/local-54b/long")
        self.assertEqual(len(history),530)
        self.assertEqual(history[10,0,65536],(2,11*Q))
        self.assertEqual(history[11,0,65536],(2,6*Q))
        self.assertEqual(history[78,0,65536],(9,7884))
        summary=_opening(ROOT/"runs/local-54b/long",history)
        self.assertEqual((summary["comparisons"],summary["production_first"],summary["growth_first"]),(25,25,23))
        self.assertEqual(summary["differing"],[dict(turn=10,seat=seat,spent=1,actual=(2,6*Q),
                         production_first=(2,6*Q),growth_first=(2,Q)) for seat in (0,1)])
