"""独立双席实验的状态、可见信息和回放一致性测试。"""

import unittest
from random import Random

from frontier import Match, Town, TROOPS, WIDTH, W, DIST, NEAR, SUPPLY
from campaign import replay

ZERO = (0.0,)*WIDTH


class FrontierTests(unittest.TestCase):
    def test_legal_grid_and_initial_settlers(self) -> None:
        self.assertEqual(len(NEAR[4*W+5]),6)
        for j,near in enumerate(NEAR):
            self.assertTrue(all(j in NEAR[k] and DIST[k][j]==1 for k in near))
        match=Match(9000,(ZERO,ZERO))
        self.assertFalse(match.towns)
        self.assertEqual([u.kind for u in match.units.values()],["开拓者"]*2)
        for u in list(match.units.values()):
            match.found(u)
        self.assertEqual(len(match.towns),2)
        self.assertEqual(match.winner,-1)
        self.assertFalse(match.units)

    def test_fog_memory_and_never_seen_changes(self) -> None:
        left=Match(16,(ZERO,ZERO))
        right=Match(16,(ZERO,ZERO))
        right.spawn(1,"弓手",14)
        right.towns[14]=Town(10,1,14)
        self.assertEqual(left.observe(0),right.observe(0))
        for m in (left,right):
            m.found(next(iter(m.units.values())))
            m.plan(0)
        decisions=[[(c.at,c.item,c.progress) for c in m.towns.values() if c.side==0]
                   for m in (left,right)]
        self.assertEqual(decisions[0],decisions[1])
        self.assertEqual(left.realms[0],right.realms[0])
        right.spawn(0,"盾卫",13)
        # 侦察也能看到原有的敌方开拓者，按实际视野核对可见集合。
        enemies, cities=right.observe(0)
        self.assertIn(14,enemies)
        self.assertEqual(set(enemies),{j for j,u in right.units.items()
                                      if u.side==1 and DIST[13][j]<=2})
        self.assertEqual(cities,[14])
        del right.units[13]
        self.assertEqual(right.observe(0),([],[14]))

    def test_nonfinal_capture_and_complete_conquest(self) -> None:
        m=Match(3,(ZERO,ZERO))
        m.towns={0:Town(1,0,0),5:Town(2,1,5),10:Town(3,1,10)}
        m.capture(0,m.towns[5])
        self.assertEqual(m.winner,-1)
        self.assertEqual(m.towns[5].hp,60)
        m.capture(0,m.towns[10])
        self.assertEqual(m.winner,0)
        self.assertTrue(all(c.side==0 for c in m.towns.values()))

    def test_population_cap_and_depleted_reserve(self) -> None:
        m=Match(88,(ZERO,ZERO))
        m.towns[0]=Town(1,0,0)
        for i in range(1,SUPPLY):
            m.spawn(0,"弓手",i)
        m.towns[0].item="盾卫"
        m.plan(0)
        self.assertFalse(m.towns[0].item)
        m.realms[0].recruits=0
        del m.units[1]
        m.towns[0].item="骑兵"
        m.plan(0)
        self.assertEqual(sum(u.side==0 for u in m.units.values()),SUPPLY-1)
        self.assertEqual(m.realms[0].recruits,0)

    def test_tracing_has_no_effect_on_choices_or_results(self) -> None:
        rng=Random(1337)
        for k in range(3):
            a,b=(tuple(rng.uniform(-1,1) for _ in range(WIDTH)) for _ in range(2))
            recorded=Match(k,(a,b),lambda m,s,e:None)
            plain=Match(k,(a,b))
            self.assertEqual(recorded.play(),plain.play())
            self.assertEqual((recorded.units,recorded.towns,recorded.realms),
                             (plain.units,plain.towns,plain.realms))
            for u in plain.units.values():
                self.assertTrue(0<u.hp<=TROOPS[u.kind][3])
            for side,r in enumerate(plain.realms):
                self.assertLessEqual(sum(u.side==side for u in plain.units.values()),SUPPLY)
                self.assertGreaterEqual(r.recruits,0)

    def test_invalid_weights_and_draw_excluded(self) -> None:
        with self.assertRaises(ValueError):
            Match(1,(ZERO,()))
        from unittest.mock import patch
        with patch("frontier.LIMIT",1):
            with self.assertRaisesRegex(ValueError,"未全占"):
                replay(2,(ZERO,ZERO))
