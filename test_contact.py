"""接战的伤势、先后手、视野输入与死亡停止条件。"""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.train_contact import module
from client.contact_pack import verified
from client.contact_replay import record
from client.check_contact import compare,TEST
from client.strike_pack import module as strike_module
from client.train_support import module as support_module
from code_probe import Q,_damage_rolls,_surviving_hp,wound_q8
from contact_fit import ORDER,GREEDY,Setup,Strike,arena,bout,chances,fit,paired,resolve,select


class ContactTest(unittest.TestCase):
    def test_should_encode_the_scored_pair_separately_from_the_fixed_opponent(self) -> None:
        weights=[14,-2,-14,-67,74,75,-36,1,-1,-40]
        raw,result=record(2400072,weights)
        self.assertEqual(result,(1,1))
        self.assertEqual(len(raw),41)
        self.assertEqual(list(raw[:11]),[63,66,80,59,0,3,32,33,1,37,0])
        self.assertEqual(list(raw[23:26]),[6,36,0])
        self.assertEqual(list(raw[35:38]),[4,1,0])
        for seed in (2399999,2416384):
            with self.assertRaises(ValueError):
                record(seed,weights)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_validate_wounded_previews_and_preserve_original_strict_comparison(self) -> None:
        source=("local strike=(function()\n"+strike_module([0]*24)+"\nend)()\n"+
                "local joint=(function()\n"+support_module([1]*9)+"\nend)()\n"+"""
local exact,changed=0,0
for line in io.lines() do
    local v={}
    for n in line:gmatch("%d+") do v[#v+1]=tonumber(n) end
    local a,b,ap,bp,taken,dealt,kill,loss=table.unpack(v)
    local r=assert(joint.warriorPreview(a,b,ap,bp,taken,dealt),line)
    assert(r.kill==kill and r.loss==loss)
    if not strike.estimate(a,b,ap-bp,taken,dealt) then changed=changed+1 end
    assert(not joint.warriorPreview(a,b,ap+1,bp,taken,dealt))
    assert(not joint.warriorPreview(a,b,ap,bp,taken,101))
    exact=exact+1
end
print(exact,changed)
""")
        lines: list[str]=[]
        for a in range(1,101):
            for b in range(1,101):
                ap,bp=((20*Q-wound_q8(h)+128)//Q for h in (a,b))
                q=wound_q8(b)-wound_q8(a)
                x,y=_surviving_hp(a,b,_damage_rolls(q)[6],_damage_rolls(-q)[6])
                k,l=chances(a,b,ap-bp)
                lines.append(f"{a} {b} {ap} {bp} {a-x} {b-y} {k} {l}")
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/"test.lua"
            f.write_text(source,encoding="utf8")
            result=subprocess.run(["texlua",str(f)],input="\n".join(lines)+"\n",text=True,
                                  capture_output=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        total,changed=map(int,result.stdout.split())
        self.assertEqual(total,10000)
        self.assertEqual(changed,3772)

    def test_should_reject_changed_evaluation_before_reading_game_data(self) -> None:
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            report=folder/"report.json"
            report.write_text('{"repeat":{"passed":true}}',encoding="utf8")
            with self.assertRaisesRegex(ValueError,"unknown contact evaluation"):
                verified(folder,folder/"missing.json",report)

    def test_should_reproduce_the_two_orders_in_the_guest_example(self) -> None:
        case=arena(2400072)
        self.assertEqual((case.hp,case.absent),((63,66,80,59),-1))
        weights=[14,-2,-14,-67,74,75,-36,1,-1,-40]
        events: list[tuple[int,int,int,int,int,int,int]]=[]
        def trace(side: int,menu: list[Strike],pick: Strike | None,end: tuple[int,int] | None) -> None:
            assert pick and end
            events.append((side,pick.actor,pick.target,pick.health,pick.enemy,*end))
        for rounded in (False,True):
            events.clear()
            self.assertEqual(bout(case,weights,ORDER,trace,round_delta=rounded),1)
            self.assertEqual(events,[(0,1,1,66,59,32,33),(0,0,1,63,33,37,0)])
            events.clear()
            self.assertEqual(bout(case,ORDER,ORDER,trace,round_delta=rounded),-1)
            self.assertEqual(events,[(0,0,0,63,80,26,57),(0,1,0,66,57,38,27),(1,0,0,27,26,1,0)])

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_recheck_each_menu_in_lua_and_keep_holdouts_separate(self) -> None:
        report=compare([1]*10,[0]*24,TEST,12,True)
        self.assertGreater(report["checked"],40)
        self.assertEqual(report["local_bouts"],48)
        self.assertEqual(report["games"],0)
        with self.assertRaises(ValueError):
            compare([1]*10,[0]*24,2100000,8,False)

    def test_should_replay_paired_damage_and_attacker_survival_on_equal_overkill(self) -> None:
        self.assertEqual(chances(20,20,0),(2326440635,1968526661))
        self.assertEqual(resolve(20,20,0),(1,0))
        for s in range(122):
            first=arena(s)
            a,b=first.hp[0],first.hp[2]
            delta=wound_q8(b)-wound_q8(a)
            for word in first.rolls:
                counter=(0x41C64E6D*word+12345)&0xffffffff
                left=_damage_rolls(-delta)[(counter>>16)*12//65536]
                right=_damage_rolls(delta)[(word>>16)*12//65536]
                self.assertEqual(resolve(a,b,word),_surviving_hp(a,b,right,left))

    def test_should_not_consult_future_randomness_or_offer_lost_contacts(self) -> None:
        a=Setup((80,51,77,95),2,(0,1,2,3))
        decisions: list[tuple[list[Strike],Strike | None]]=[]
        def trace(side: int,rows: list[Strike],pick: Strike | None,end: tuple[int,int] | None) -> None:
            if side==0 and len(rows)==3:
                decisions.append((rows,pick))
        for s in (a,a._replace(rolls=(2**32-1,)*4)):
            bout(s,[1]*10,ORDER,trace)
        self.assertEqual(len(decisions),2)
        self.assertEqual(decisions[0],decisions[1])
        self.assertNotIn((1,0),[(r.actor,r.target) for r in decisions[0][0]])

    def test_should_stop_at_first_death_and_update_wounds_before_reselecting(self) -> None:
        for n in range(256):
            start=arena(n)
            health=[list(start.hp[:2]),list(start.hp[2:])]
            spent: set[tuple[int,int]]=set()
            def trace(side: int,rows: list[Strike],pick: Strike | None,end: tuple[int,int] | None) -> None:
                self.assertTrue(all(map(all,health)))
                for row in rows:
                    self.assertNotIn((side,row.actor),spent)
                    self.assertNotEqual(2*row.actor+row.target if side==0 else 2*row.target+row.actor,start.absent)
                    self.assertEqual(row.health,health[side][row.actor])
                    self.assertEqual(row.enemy,health[1-side][row.target])
                    self.assertLessEqual(abs(Q*row.delta-wound_q8(row.enemy)+wound_q8(row.health)),Q)
                if pick and end:
                    self.assertIn(pick,rows)
                    self.assertGreaterEqual(pick.kill,pick.loss)
                    spent.add((side,pick.actor))
                    health[side][pick.actor],health[1-side][pick.target]=end
            result=bout(start,ORDER,GREEDY,trace)
            self.assertEqual(result,int(all(health[0]))-int(all(health[1])))
            self.assertEqual(paired(start,ORDER,ORDER),(bout(start,ORDER,ORDER),-bout(start,ORDER,ORDER)))

    def test_should_reject_suicide_and_invalid_inputs(self) -> None:
        self.assertIsNone(select([Strike(0,0,1,100,-10,0,2**32)],[1]*10))
        for values in ([0]*10,[True]*10,[1]*11,[10000]*10):
            with self.assertRaises(ValueError):
                module(values)
        with self.assertRaises(ValueError):
            fit(65,80)
        with self.assertRaises(ValueError):
            chances(10,10,11)
        self.assertEqual(fit(2,12),fit(2,12))
