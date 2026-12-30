"""本席宜居度观察、误差分解与重放核对。"""
import hashlib
from pathlib import Path
import subprocess
import unittest

from client.lab_amenities79 import _Panel, _changes, _extra, _package, _paired, _read, _risk, _signed, _tier
from food_probe import Q, _City
from test_duel import GAME

_RECORD="PlayerChange: Amenity79|136|1|6|3|5|4|0|0|0|0|0|0|0|0|1|0|0|0|0|0|-15|0.25|0|-0.00390625|0.2109375"


class AmenityTest(unittest.TestCase):
    def test_should_check_own_government_and_legacy_card_before_applying_bonus(self) -> None:
        item="BUILDING_CHANCERY"
        rules={item:Q}
        self.assertEqual(_extra(item,["GOVERNMENT_AUTOCRACY"],rules),Q)
        self.assertEqual(_extra(item,["GOVERNMENT_CLASSICAL_REPUBLIC"],rules),0)
        self.assertEqual(_extra(item,["GOVERNMENT_CLASSICAL_REPUBLIC","POLICY_GOV_AUTOCRACY"],rules),Q)
        self.assertEqual(_extra("BUILDING_LIBRARY",["GOVERNMENT_AUTOCRACY"],rules),0)
        with self.assertRaises(ValueError):
            _extra(item,["GOVERNMENT_AUTOCRACY","POLICY_GOV_AUTOCRACY"],rules)

    def test_should_require_unique_growth_tier_and_reject_ambiguous_zero(self) -> None:
        rates=(0,64,192,256)
        p=_read([_RECORD])[135,1,6]
        self.assertEqual(_tier(p,rates),256)
        self.assertEqual(_tier(p._replace(factors=(0,64,0,0,16)),rates),64)
        self.assertIsNone(_tier(p._replace(factors=(-100*Q,64,0,0,0)),rates))
        self.assertIsNone(_tier(p._replace(factors=(0,64,1,0,16)),rates))

    def test_should_only_replace_current_bankruptcy_and_hold_food_fixed(self) -> None:
        city=_City(9,0,25*Q,7*Q,54,9,4,5,19*Q,())
        panel=_Panel(4,5,(5,0,0,0,0,0,0,0,0,0,1,0,0,0,0),(-15*Q,64,0,-1,54))
        result=_risk({4:city},{4:panel})
        self.assertEqual([result[i]["net_q8"] for i in (0,1,5)],[441,378,0])
        self.assertEqual(result[5]["positive_stalled"],1)
        with self.assertRaises(ValueError):
            _risk({4:city},{5:panel})
        with self.assertRaises(ValueError):
            _risk({4:city},{4:panel._replace(factors=(0,64,1,0,54))})

    def test_should_sum_losses_and_report_only_changed_sources(self) -> None:
        p=_read([_RECORD])[135,1,6]
        self.assertEqual(p.factors,(-3840,64,0,-1,54))
        self.assertEqual(_signed(p)["weariness"],-1)
        later=_Panel(-1,5,(*p.parts[:10],4,*p.parts[11:]),p.factors)
        self.assertEqual(_changes(p,later),{"bankruptcy":-4})
        with self.assertRaises(ValueError):
            _signed(later._replace(total=0))

    def test_should_reject_missing_or_ambiguous_observations(self) -> None:
        for bad in ([],[_RECORD,_RECORD],[_RECORD.rsplit("|",1)[0]],
                    [_RECORD.replace("|136|1","|136|2")],["PlayerChange: Amenity79|refuse|seat"]):
            with self.assertRaises(ValueError):
                _read(bad)

    def test_should_require_identical_replay_and_handoff(self) -> None:
        prior=["PairTrial: PAIR5|1","PlayerChange: Food55|1"]
        self.assertEqual(sum(_paired([*prior,_RECORD],prior).values()),2)
        for changed in (prior[:1],prior[1:],prior*2,["PairTrial: PAIR5|2",prior[1]]):
            with self.assertRaises(ValueError):
                _paired(changed,prior)

    def test_should_observe_only_the_same_local_seat(self) -> None:
        for script in ("client/test_lab_food.lua","client/test_lab_amenities79.lua"):
            result=subprocess.run(["texlua",script],capture_output=True,check=True,timeout=10)
            self.assertEqual(result.stdout.strip(),b"ok")

    @unittest.skipUnless(GAME.is_dir() and Path("runs/local-64b/long/PairTrial.lua").is_file(),"local game")
    def test_should_preserve_policy_and_only_extend_observed_city_panel(self) -> None:
        files=_package(GAME)
        self.assertEqual(files["PairTrial.lua"],Path("runs/local-64b/long/PairTrial.lua").read_bytes())
        panel=files["PlayerChange.lua"]
        marker=b"-- Private observation in the one-off hotseat shell."
        self.assertEqual(panel.count(marker),1)
        original=Path("client/lab_food.lua").read_bytes().replace(
            b"or GameConfiguration.IsSavedGame()",b"or GameConfiguration.IsSavedGame()~=true")
        self.assertEqual(hashlib.sha256(panel.partition(marker)[0]+original).hexdigest(),
                         "ddba2d23343baf73c1a8cefa2be48c924008941bc5f92d66b8b27017b4f74788")


if __name__=="__main__":
    unittest.main()
