"""验证换边、轮流出手、部分可见的菜单和训练复现。"""
import unittest
from unittest.mock import patch

from code_probe import Q,wound_q8,damage_counts
from client.check_exchange import compare
from client.check_duo import _shot
from client.exchange_replay import record
from exchange_fit import arena,exchange,duel_pair,train_exchange,select


class ExchangeTests(unittest.TestCase):
    def test_should_replay_every_health_bar_and_winner(self) -> None:
        data=record(1100845,[0.0]*15+[1.0,0.5,-0.6,0.0])
        for fight in data["fights"]:
            hp=[row.copy() for row in data["initial"]]
            for _,side,i,j,before,after,_ in fight["shots"]:
                self.assertGreater(hp[side][i],0)
                self.assertEqual(hp[1-side][j],before)
                self.assertLess(after,before)
                hp[1-side][j]=after
            self.assertTrue(any(hp[fight["winner"]]))
            self.assertFalse(any(hp[1-fight["winner"]]))
        with self.assertRaises(ValueError):
            record(700001,[0.0]*19)

    def test_should_reject_mismatched_last_shot_logs(self) -> None:
        row="1 91 4 2 65536 1 2 last_shot".split()
        _shot(row,"1,1,0,3,0","vacant",True)
        with self.assertRaises(ValueError):
            _shot(row,"1,1,0,3,0","vacant")
        for i,value in ((5,"2"),(6,"4"),(3,"17")):
            wrong=row.copy()
            wrong[i]=value
            with self.assertRaises(ValueError):
                _shot(wrong,"1,1,0,3,0","vacant",True)

    def test_should_only_retrain_the_last_shooter(self) -> None:
        base=[0.0]*15
        fitted=train_exchange(base,3,16,True)
        self.assertEqual(fitted["weights"][:15],base)
        self.assertEqual(len(fitted["weights"]),19)
        self.assertGreater(compare(base,fitted["weights"],pairs=24)["checked"],48)
        menu=[(0,0,72,5),(0,1,60,0)]
        self.assertEqual(select(menu,base),0)
        self.assertEqual(select(menu,base+[0,0,-1,0]),1)

    def test_should_match_lua_and_cancel_first_shot_bias_when_policies_match(self) -> None:
        report=compare([1.0]*15,[1.0]*15,pairs=32)
        self.assertGreater(report["checked"],64)
        self.assertEqual(report["results"]["all"]["score"],0.5)
        self.assertEqual(report["results"]["all"]["paired_halfwidth"],0.0)
        with self.assertRaises(ValueError):
            compare([1.0]*15,[1.0]*15,start=500000,pairs=32)

    def test_should_replay_all_shots_from_public_menus(self) -> None:
        policy=[0.0]*15
        for seed in range(64):
            n,sparse=2+seed%2,seed%4>=2
            hp,skill,links=arena(seed,n,sparse)
            used: set[tuple[int,int,int]]=set()
            def record(turn: int,seat: int,rows: list[tuple[int,int,int,int]],pick: int,hit: int) -> None:
                for i,j,h,d in rows:
                    self.assertNotIn((turn,seat,i),used)
                    self.assertGreater(hp[seat][i],0)
                    self.assertEqual(h,hp[1-seat][j])
                    self.assertGreater(h,0)
                    self.assertTrue(links[i][j] if seat==0 else links[j][i])
                i,j,h,d=rows[pick]
                used.add((turn,seat,i))
                q=(skill[seat][i]-skill[1-seat][j])*Q-wound_q8(hp[seat][i])+wound_q8(h)
                self.assertLessEqual(abs(d*Q-q),Q//2)
                self.assertIn(hit,damage_counts(q))
                hp[1-seat][j]=max(0,h-hit)
            result=exchange(seed,n,sparse,policy,policy,record)
            self.assertEqual(result,int(any(hp[0]))-int(any(hp[1])))
            self.assertEqual((result,-result),duel_pair(seed,policy,policy))

    def test_should_stop_when_only_disconnected_survivors_remain(self) -> None:
        setup=([[100,1],[1,100]],[[0,0],[0,0]],[[True,False],[False,True]])
        with patch("exchange_fit.arena",return_value=setup):
            self.assertEqual(exchange(3,2,True,[0.0]*15,[0.0]*15),0)
        with self.assertRaises(ValueError):
            arena(0,4,True)

    def test_should_use_single_target_fallback_and_keep_training_repeatable(self) -> None:
        base=[1.0]*15
        self.assertEqual(select([(0,2,80,-2),(1,2,80,5)],base),1)
        a=train_exchange(base,3,8)
        self.assertEqual(a,train_exchange(base,3,8))
        self.assertEqual(a["games"],0)
        self.assertGreaterEqual(a["local_duels"],48)
