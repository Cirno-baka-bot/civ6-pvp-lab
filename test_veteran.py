"""战士晋升的可见输入与固定样本。"""
import unittest
from client.train_veteran import Situation,cases,evaluate,fit,index,score


class Veteran(unittest.TestCase):
    def test_should_use_kill_survival_and_no_future_shots_in_features(self) -> None:
        sample=Situation(35,10,3,(),0)
        volley=sample._replace(shots=(65535,65535,65535))
        self.assertEqual(index(*sample[:3]),index(*volley[:3]))
        self.assertEqual(score(sample,False),1)
        self.assertEqual(score(volley,False),-1)
        self.assertEqual(index(99,100,3),199)
        for args in ((0,10,2),(100,10,3),(1,0,0),(5,4,4)):
            with self.assertRaises(ValueError):
                index(*args)

    def test_should_reproduce_balanced_training_and_reject_constant_baseline(self) -> None:
        self.assertEqual(fit(1,256),fit(1,256))
        for model in ("0"*200,"1"*200):
            self.assertFalse(evaluate(model,2,256,50)["passed"])
        with self.assertRaises(ValueError):
            list(cases(3,37,50))
        with self.assertRaises(ValueError):
            evaluate("0"*199,3,256,50)
