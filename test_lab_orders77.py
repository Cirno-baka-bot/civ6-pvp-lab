"""生产预测的输入隔离、回执匹配与历史复验。"""
from pathlib import Path
import unittest

from client.lab_orders77 import (_Options, _Panel, _Receipt, _align, _forecast, _horizon, _mark,
                                 _policy, _read, _timing, _train)
from client.lab_throne77 import _apply, _compare, _inferred
from code_probe import Q
from test_duel import GAME

_ON=_Options(True,True,0)
_A=_Panel("UNIT_ARCHER",0,30*Q,10*Q,50,True)


class OrderTest(unittest.TestCase):
    def test_should_carry_only_base_overflow_on_new_order(self) -> None:
        panels={(1,0,4):_A._replace(progress=19*Q,fresh=False),
                (2,0,4):_A,(3,0,4):_A._replace(progress=15*Q,fresh=False)}
        result=_forecast(panels,_ON)
        self.assertEqual(result[1,0,4],(34*Q,15*Q,0))
        self.assertEqual(result[2,0,4].total,15*Q)
        self.assertEqual(result[3,0,4].total,30*Q)
        panels[1,0,4]=_A._replace(progress=23*Q,fresh=False)
        self.assertEqual(_forecast(panels,_ON)[2,0,4].total,19*Q+Q//2)

    def test_should_ignore_other_seats_later_turns_and_gaps(self) -> None:
        panels={(1,0,1):_A._replace(rate=33*Q,bonus=0),(2,1,1):_A,(3,0,1):_A}
        initial=_forecast(panels,_ON)
        self.assertEqual(initial[2,1,1].total,15*Q)
        self.assertEqual(initial[3,0,1].total,15*Q)
        panels[4,0,1]=_A._replace(rate=0)
        self.assertEqual(_forecast(panels,_ON)[1,0,1],initial[1,0,1])
        self.assertEqual(_horizon(panels[4,0,1],_forecast(panels,_ON)[4,0,1]),11)

    def test_should_reconcile_fraction_and_reset_after_mismatch(self) -> None:
        first=_A._replace(rate=7*Q+Q//2,bonus=0)
        panels={(1,0,1):first,(2,0,1):first._replace(progress=7*Q,fresh=False)}
        self.assertEqual(_forecast(panels,_ON)[2,0,1].total,15*Q)
        panels[2,0,1]=first._replace(progress=8*Q,fresh=False)
        self.assertEqual(_forecast(panels,_ON)[2,0,1].total,15*Q+Q//2)

    def test_should_separate_replacement_and_rounded_total_from_completion(self) -> None:
        p={(1,0,1):_A,(2,0,1):_A}
        r=[_Receipt(2,"A",100,_A.item,100,30),_Receipt(3,"A",300,_A.item,300,30)]
        labels,audit=_align(p,r)
        self.assertEqual(audit["switch_disagreements"],[(1,0,1)])
        self.assertEqual(audit["excluded"],[((2,0,1),"rounded_boundary")])
        self.assertEqual(_timing(p,labels,_forecast(p,_ON))["n"],0)
        with self.assertRaises(ValueError):
            _align(p,r+[v._replace(name="B") for v in r])

    def test_should_apply_building_only_after_own_evidence(self) -> None:
        first=_A._replace(item="BUILDING_GOV_CONQUEST",rate=31*Q,bonus=0)
        prior=_inferred({(1,0,1):first,(2,0,1):_A},_ON)
        self.assertEqual(prior,[(1,0,1)])
        self.assertFalse(_inferred({(1,0,1):first,(2,1,1):_A},_ON))
        barracks=_A._replace(item="BUILDING_BARRACKS",bonus=0)
        targets={barracks.item:30}
        out=_apply({(3,0,5):barracks,(3,1,5):barracks},prior,targets)
        self.assertEqual(out[3,0,5].bonus,30)
        self.assertEqual(out[3,1,5].bonus,0)
        with self.assertRaises(ValueError):
            _apply({(2,0,5):barracks},prior,targets)

    @unittest.skipUnless(GAME.is_dir() and Path("runs/local-57a/long/Lua.log").exists(),"local AI logs")
    def test_should_reproduce_frozen_production_scores(self) -> None:
        rules=_policy()
        self.assertEqual(rules["UNIT_ARCHER"],50)
        self.assertNotIn("UNIT_CROSSBOWMAN",rules)
        self.assertNotIn("UNIT_HORSEMAN",rules)
        start,truth,_=_read("55a",rules)
        opts,history=_train(start,truth)
        self.assertEqual((opts,len(history)),(_ON,16))
        self.assertGreaterEqual(_forecast(start,opts)[37,1,131073].total,32*Q)
        for name,n,hits,errors in (("55a",570,466,0),("61c",304,217,3),("70c",674,532,6)):
            p,r,a=_read(name,rules)
            est=_forecast(p,opts)
            stats=_mark(p,r,est)
            self.assertEqual((stats["n"],stats["late"]+stats["early"]),(n,errors))
            self.assertEqual(_timing(p,r,est)["hits"],hits)
            self.assertEqual(a["switch_disagreements"],[(216,0,589830)] if name=="70c" else [])
        self.assertEqual(_compare(GAME)["prior"],[(62,1,65536)])


if __name__=="__main__":
    unittest.main()
