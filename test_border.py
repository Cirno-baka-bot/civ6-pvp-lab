"""核对边境寻城训练、隐藏信息与客户端决策。"""
import shutil
import unittest

from border_fit import Border, learn_border
from border_history_fit import border_cases,border_history_score,fit_history
from client.check_border import check, shortest
from client.train_border import HELD, ROOT, TRAIN, literal
from client.duo_pack import _scripts


class BorderSearch(unittest.TestCase):
    def test_should_measure_revisits_and_restore_sight_after_each_comparison(self) -> None:
        field=Border(10,6,[0,1,5],{1:1,5:1},{5:1},[0,1])
        views=field.views
        scores=border_cases(field,[1]*8)
        self.assertIs(field.views,views)
        self.assertEqual(len(scores),4)
        for result in scores.values():
            self.assertEqual(result,dict(tests=1,found=0,cost=13,returns=11))
        with self.assertRaises(ValueError):
            border_history_score(field,[0]*8,-1)

    def test_should_fit_only_visit_features_without_changing_public_inputs(self) -> None:
        data: dict[str,list[object]]={"tiny":[10,5,[0,1,2,3,4],{1:1,2:1,3:1,4:1},{4:1},[0,1]]}
        base=[11,38,2,5,23,-19,-16,39]
        result=fit_history(data,base)
        self.assertEqual(result,fit_history(data,base))
        self.assertEqual(result["candidates"],65)
        weights=result["weights"]
        assert isinstance(weights,list)
        self.assertEqual(weights[:3]+weights[5:],base[:3]+base[5:])
    def test_should_only_start_next_to_a_major_without_a_visible_city(self) -> None:
        b=Border(10,5,[0,1,2,3,4,5,6,7,8,9],{1:1,2:1,3:1,4:1,5:8,6:8,7:8,9:1},
                 {4:1,6:8,9:1},[0,1])
        self.assertEqual(b.tests,[(0,1)])
        self.assertEqual(shortest(b,0,1),2)
        self.assertEqual(b.route(0,1,[0,0,0,-1,0,0,1,1]),([0,1,2],True))

    def test_should_ignore_hidden_territory_and_city_position_in_first_decision(self) -> None:
        a=Border(10,6,list(range(60)),{21:0,22:1,25:1},{25:1},[0,1])
        b=Border(10,6,list(range(60)),{21:0,22:1,25:8,27:1},{27:1},[0,1])
        self.assertEqual(a.inputs(21,1,0,a.views[21],{}),b.inputs(21,1,0,b.views[21],{}))

    def test_should_count_unreachable_cases_as_misses(self) -> None:
        b=Border(10,6,[0,1,5],{1:1,5:1},{5:1},[0,1])
        self.assertIsNone(shortest(b,0,1))
        self.assertEqual(b.measure([0]*8),dict(tests=1,found=0,cost=13,steps=12))

    def test_should_keep_training_maps_separate_and_validate_profiles(self) -> None:
        self.assertFalse(set(TRAIN)&set(HELD))
        data: dict[str,list[object]]={"test":[10,5,[0,1,2,3,4],{1:1,2:1,3:1,4:1},{4:1},[0,1]]}
        self.assertEqual(learn_border(data,[1]*6),learn_border(data,[1]*6))
        for bad in ([1]*7,[True]*8,[0]*8,[1025]*8):
            with self.assertRaises(ValueError):
                literal(bad)
        with self.assertRaises(ValueError):
            _scripts({},{},[],1,2,10,[],None,border=[1]*8)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_verify_exported_choices_under_both_sight_conditions(self) -> None:
        script="local exploreWeights={1,1,1,1,1,1}\n"+(ROOT/"client/duo_scout.lua").read_text(encoding="utf8")
        w=[0,0,0,-2,0,0,1,2]
        b=Border(10,6,[0,1,2,3,4,5,6],{1:1,2:1,3:1,4:1,5:1,6:1},{6:1},[0,1])
        metrics=check(b,script,w)
        self.assertEqual(metrics["fixed"],b.measure(w))
        self.assertEqual(metrics["beyond_two"]["found"],1)
        self.assertEqual(metrics["restricted"]["steps"],30)
        self.assertEqual(metrics["normal"]["steps"],24)
