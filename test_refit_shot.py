"""二次自对抗的拆分、晋级条件与复现。"""
import unittest
from unittest.mock import patch

from client.refit_shot import TRAIN,TEST,REPEAT,fit,passed


class RefitTest(unittest.TestCase):
    def test_should_keep_parent_frozen_and_reproduce_selection(self) -> None:
        base=[1.0]*19
        trial=fit(base,2,12)
        self.assertEqual(trial,fit(base,2,12))
        self.assertEqual(base,[1.0]*19)
        self.assertEqual(trial["weights"][:15],base[:15])
        self.assertEqual(trial["games"],0)
        self.assertEqual(trial["local_duels"],sum(240+72*(max(r["margins"])>0) for r in trial["history"]))

    def test_should_stop_on_failed_rematch_and_keep_holdout_unseen(self) -> None:
        base=[1.0]*19
        seeds: set[int]=set()
        def draw(seed: int,a: list[float],b: list[float]) -> tuple[int,int]:
            seeds.add(seed)
            self.assertEqual(b,base)
            return (1,1) if (seed-TRAIN)%16<4 else (-1,1)
        with patch("client.refit_shot.duel_pair",side_effect=draw):
            trial=fit(base,3,4)
        self.assertEqual(seeds,set(range(TRAIN,TRAIN+48)))
        self.assertLess(max(seeds),TEST)
        self.assertLessEqual(TEST+8192,REPEAT)
        self.assertEqual(trial["weights"],base)
        self.assertEqual(trial["local_duels"],312)

    def test_should_promote_only_on_two_wins_and_use_strict_interval(self) -> None:
        base=[1.0]*19
        with patch("client.refit_shot.duel_pair",return_value=(1,0)):
            trial=fit(base,1,4)
        self.assertNotEqual(trial["weights"],base)
        for score,ok in [(0.5,False),(0.625,False),(0.626,True)]:
            self.assertEqual(passed(dict(results=dict(all=dict(score=score,paired_halfwidth=0.125)))),ok)

    def test_should_reject_bad_training_ranges(self) -> None:
        for n,epochs,size in [(15,1,8),(19,1,7),(19,0,8),(19,100,512)]:
            with self.assertRaises(ValueError):
                fit([0.0]*n,epochs,size)
