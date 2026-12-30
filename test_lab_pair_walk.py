"""用两个单位复验堵路、往返与同一批起点的得失。"""
import unittest

from client.lab_pair_walk import _scores, _trial
from client.lab_walk import _run
from client.train_explore import HELD, inputs
from test_duel import GAME


class PairWalkTest(unittest.TestCase):
    def test_should_leave_dead_ends_without_permitting_same_turn_reversal(self) -> None:
        rows=_run(10,4,False,[0,1,3,4,9],["9 0 3"],(0,2),team=True)
        self.assertEqual(rows,["0 0 24 22 0","0 0 24 22 22"])

    def test_should_block_the_rear_unit_in_a_single_lane_even_when_swapping(self) -> None:
        rows=_run(10,4,False,list(range(10)),["9 0 1","9 1 0"],(0,2),team=True)
        self.assertEqual(rows,["0 1 28 9 0","0 1 25 3 3","1 0 28 9 0","1 0 25 3 3"])
        self.assertEqual(_run(10,4,False,list(range(40)),["9 0 1"],(0,8),team=True),
                         ["1 1 12 0 0","1 1 12 0 0"])

    def test_should_not_hide_losses_when_total_is_unchanged(self) -> None:
        a,b=(1,1,8,0,0),(1,0,12,1,1)
        scores=_scores({0:[a,b,a],8:[b,a,a]})
        self.assertEqual((scores[8]["gained"],scores[8]["lost"],scores[8]["common_steps"]),(1,1,8))
        with self.assertRaises(ValueError):
            _trial([8,4,False,[0,1,1],[]],1,(0,2))

    @unittest.skipUnless(GAME.is_dir(),"local maps required")
    def test_should_reproduce_the_held_balanced4_results(self) -> None:
        losses: list[dict[str,object]]=[]
        scores=_scores(_trial(inputs(GAME,HELD[:1])["Balanced4"],75000,(0,8),losses=losses))
        self.assertEqual(len(losses),15)
        self.assertEqual((scores[0]["both"],scores[8]["both"]),(171,180))
        self.assertEqual((scores[8]["gained"],scores[8]["lost"]),(24,15))
