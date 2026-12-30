"""双战士风险定价的对照组、概率、回合和可见信息回归。"""
import unittest
from unittest.mock import patch

import contact_fit as fit
import follow_fit as f
from test_precision_duel import precise


class FollowTests(unittest.TestCase):
    def test_should_agree_with_frozen_precision_control(self) -> None:
        w=[10,-5,0,-4,7,8,-4,0,0,-6]
        select=fit.select
        def current(rows: list[fit.Strike],policy: fit.Policy) -> fit.Strike | None:
            return select([fit.Strike(*r[:5],*precise(r.health,r.enemy)) for r in rows],policy)
        with patch.object(fit,"select",current):
            for seed in range(1024):
                s=fit.arena(seed)
                self.assertEqual(f.duel(s,w,f.OLD,f.OLD),fit.bout(s,w,w))
        with self.assertRaises(ValueError):
            f.stage(1,16,(w,w),4)

    def test_should_account_for_first_casualty_and_hold(self) -> None:
        for a,b in ((1,1),(37,51),(100,100),(100,1),(1,100),(60,60)):
            q=f.quote(a,b)
            self.assertEqual(q.kill+q.loss+sum(v for _,v in q.surviving),fit.SCALE)
            self.assertEqual((q.kill,q.loss),precise(a,b))
        self.assertEqual(f.continuation(100,1,100,50),0)
        self.assertEqual(f.continuation(1,100,100,50),0)
        with self.assertRaises(ValueError):
            f.quote(0,51)

    def test_should_price_second_strike_without_access_to_rolls(self) -> None:
        s=fit.arena(150000628)
        self.assertEqual(s.hp,(37,30,87,51))
        w=[0]*10
        rows=f.menu(s,list(s.hp),0,-1)
        self.assertIsNone(f.choose(rows,w,f.LOCK,True))
        self.assertIsNone(f.choose(rows,w,4,False))
        self.assertEqual(f.choose(rows,w,4,True),rows[1])
        alt=s._replace(rolls=(0,0,0,0))
        self.assertEqual(f.menu(alt,list(alt.hp),0,-1),rows)
        self.assertEqual(f.duel(s,w,4,f.OLD),1)
        self.assertEqual(f.duel(s,w,f.LOCK,f.OLD),-1)
        with self.assertRaises(ValueError):
            f.choose(rows,w,0,True)
