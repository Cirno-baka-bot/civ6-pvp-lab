"""按真实交接顺序核对情报。"""
import json
import unittest

from resource_signal import _signals,_evaluate,_orders,_learn,_score
from seat_archive import ROOT

REAL=ROOT/"runs/local-57a/long"


class SignalTests(unittest.TestCase):
    @unittest.skipUnless((REAL/"signal.json").is_file(),"requires trial 57 reports")
    def test_frozen_threshold_recovers_the_late_report_without_future_turns(self) -> None:
        lines=(REAL/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        session=json.loads((REAL/"seats.json").read_bytes())["session"]
        prefix=lines[:next(i for i,v in enumerate(lines) if "|94|0|start" in v)]
        result=_score(prefix,session,93)
        self.assertEqual(result,json.loads((REAL/"signal.json").read_bytes()))
        self.assertEqual(result["trained"]["later"],result["later"])
        self.assertEqual(result["later"]["counts"],dict(hit=17,false_alarm=0,miss=0,quiet=155,
                                                       unseen_order=0,unseen=0))
        self.assertFalse(result["trained"]["deployed"])

    def test_training_aligns_own_orders_with_next_turn_and_ignores_future_outcomes(self) -> None:
        lines=["PairTrial: PAIR5|1|48|0|observed|build|44,UNIT_HORSEMAN",
               "PairTrial: PAIR5|2|49|1|observed|build|55,UNIT_HORSEMAN",
               "PairTrial: PAIR5|3|50|0|observed|build|44,UNIT_HORSEMAN"]
        labels=_orders(lines,{"UNIT_HORSEMAN":"RESOURCE_HORSES"},50,own=True)
        self.assertEqual(set(labels),{(49,0,"RESOURCE_HORSES"),(50,1,"RESOURCE_HORSES")})
        features={k:-8 for k in labels}
        features[50,0,"RESOURCE_IRON"]=0
        features[51,1,"RESOURCE_IRON"]=-15
        self.assertEqual(_learn(features,labels),(0,2,1))
        with self.assertRaises(ValueError):
            _learn(features,{})

    def test_reports_from_one_seat_do_not_mix_with_the_other_or_cross_gaps(self) -> None:
        reports=[(49,{"RESOURCE_IRON":21}),(50,{"RESOURCE_IRON":13}),(51,{}),
                 (52,{"RESOURCE_IRON":3}),(54,{"RESOURCE_IRON":1})]
        result=_signals(reports)
        self.assertEqual(result,{(50,"RESOURCE_IRON"):-8})
        with self.assertRaises(ValueError):
            _signals(reports+[(54,{})])

    def test_initiative_changes_which_enemy_order_could_be_seen(self) -> None:
        names={"UNIT_KNIGHT":"RESOURCE_IRON","UNIT_HORSEMAN":"RESOURCE_HORSES"}
        lines=["PairTrial: PAIR5|1|50|1|observed|build|24,UNIT_KNIGHT",
               "PairTrial: PAIR5|2|51|0|observed|build|28,UNIT_HORSEMAN",
               "PairTrial: PAIR5|3|51|0|observed|build|29,UNIT_HORSEMAN",
               "PairTrial: PAIR5|4|51|1|sent|build|44,UNIT_HORSEMAN|-"]
        orders=_orders(lines,names,51)
        self.assertEqual(orders,{(51,0,"RESOURCE_IRON"):["UNIT_KNIGHT"],
                                 (51,1,"RESOURCE_HORSES"):["UNIT_HORSEMAN"]*2})
        readings={(51,0,"RESOURCE_IRON"):-8,(51,1,"RESOURCE_IRON"):-8,(51,1,"RESOURCE_HORSES"):0}
        score=_evaluate(readings,orders,51,51)
        self.assertEqual(score["counts"],dict(hit=1,false_alarm=1,miss=1,quiet=0,unseen_order=0,unseen=1))
        self.assertEqual(_evaluate({},orders,51,51)["counts"]["unseen_order"],2)
