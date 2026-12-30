"""分组近战仅在本席实际有三种起手选项时切换。"""
import unittest

from client.check_formation import play_side,stage
from contact_fit import Setup,arena,bout


class Formation(unittest.TestCase):
    def test_should_match_independent_paired_outcomes(self) -> None:
        old=[0]*10
        new=[0,0,0,-1,0,0,0,0,0,0]
        sizes: set[int]=set()
        for seed in range(2900000,2900256):
            case=arena(seed)
            chosen=old if case.absent==-1 else new
            for rounded in (False,True):
                first,n=play_side(case,0,old,new,rounded)
                second,m=play_side(case,1,old,new,rounded)
                sizes.update((n,m))
                self.assertEqual(first,bout(case,chosen,old,round_delta=rounded))
                self.assertEqual(second,-bout(case,old,chosen,round_delta=rounded))
        self.assertEqual(sizes,{0,3,4})

    def test_should_not_call_candidate_when_battle_ends_before_turn(self) -> None:
        case=Setup((100,100,1,1),1,(0,0,0,0))
        self.assertEqual(play_side(case,1,[0]*10,[],False),(-1,0))

    def test_should_reject_reused_seeds_and_no_improvement(self) -> None:
        weights=[1]*10
        for start,pairs in ((2500000,8),(2700000,9)):
            with self.assertRaises(ValueError):
                stage(weights,weights,start,pairs,False)
        self.assertFalse(stage(weights,weights,2900000,16,True)["passed"])
