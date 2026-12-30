"""局部行动实验的确定性对照。"""
import unittest

from client.lab_walk import _DEPTHS, _scores, _trial, _walk
from client.train_explore import HELD, inputs
from test_duel import GAME


class WalkTest(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir(),"needs game maps")
    def test_should_reproduce_turnaround_on_balanced4(self) -> None:
        field=inputs(GAME,HELD[:1])["Balanced4"]
        rows=_trial(field,71000,(0,2))
        self.assertEqual((rows[0][136],rows[2][136]),((0,24,8),(1,21,0)))
        self.assertEqual((_scores(rows)[0]["hits"],_scores(rows)[2]["hits"]),(432,472))

    def test_should_keep_direct_route_and_respect_wrap(self) -> None:
        for wrap,goal in ((True,9),(False,7)):
            rows=_walk(16,4,wrap,list(range(16)),[(goal,0)],_DEPTHS)
            self.assertEqual(rows,{d:[(1,4,0)] for d in _DEPTHS})

    def test_should_backtrack_when_only_exit_is_behind(self) -> None:
        rows=_walk(8,4,False,[0,1,7],[(7,0)],_DEPTHS)
        self.assertEqual(rows,{d:[(0,24,23)] for d in _DEPTHS})
        self.assertEqual(_walk(8,4,False,[0,7],[(7,0)],(0,)),{0:[(0,0,0)]})

    def test_should_compare_steps_only_on_shared_successes(self) -> None:
        scores=_scores({0:[(1,4,0),(0,24,11),(1,9,1)],1:[(1,5,0),(1,15,3),(0,24,9)]})
        self.assertEqual(scores[1],dict(total=3,hits=2,steps=44,backs=12,gained=1,lost=1,
                                       common_old_steps=4,common_steps=5))

    def test_should_reject_invalid_inputs(self) -> None:
        with self.assertRaises(ValueError):
            _trial([8,4,False,[0,"7"],[]],1,(0,))
        for land in ([0,0,7],[0,7,32],[0]):
            with self.assertRaises(ValueError):
                _walk(8,4,False,land,[(7,0)],(0,1))
