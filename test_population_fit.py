"""确认训练只用当时自己的信息和按时间前推的结果。"""
import unittest

from code_probe import Q
from population_fit import _Example,_View,_estimate,_fit,_gain,_score


class PopulationTests(unittest.TestCase):
    def test_should_carry_surplus_after_crossing_a_growth_boundary(self) -> None:
        self.assertEqual(_gain((1,6*Q),(2,Q)),2*Q)
        view=_View((1,4*Q),(1,6*Q),(2,Q),False,Q,Q)
        self.assertEqual(_estimate(view,(4,4,4)),2)

    def test_should_charge_only_one_settler_within_the_horizon(self) -> None:
        def forecast(remaining: int) -> int:
            view=_View((3,Q),(3,Q),(3,Q),True,remaining,Q)
            return _estimate(view,(4,4,4))
        self.assertEqual([forecast(r) for r in (1,Q,4*Q,4*Q+1)],[2,2,2,3])

    def test_should_select_using_training_examples_alone(self) -> None:
        view=_View((1,0),(1,0),(1,2*Q),False,10*Q,2*Q)
        train=[_Example(view,2,5,0,65536)]
        self.assertEqual(_estimate(view,_fit(train)),2)
        self.assertEqual(_score(train,None)["absolute_error"],1)
        self.assertEqual(_score(train,_fit(train))["correct_change"],1)
        with self.assertRaises(ValueError):
            _fit([])
