"""验证回合交接时接纳本席新城与正常操作的隔离。"""
import subprocess
import unittest

from client.lab_branch65 import CLIENT, PREVIOUS, SOURCE, _resume65, _resume65b
from client.lab_branch64 import _resume64
from client.lab_audit65 import _audit65, _handoff
from test_duel import GAME
from test_lab_branch94 import _syntax


class Local65(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir() and (CLIENT.parent/"runs/local-65b/long/Lua.log").exists(),
                         "accepted cities and subsequent turn starts required")
    def test_should_verify_both_returned_cities_and_next_turn_queues(self) -> None:
        report=_audit65(GAME,CLIENT.parent/"runs/local-65b/long",accept=True)
        self.assertEqual((report["rounds"],report["checkpoints"],report["confirmed"]),(9,10,653))
        self.assertEqual(report["stop"],["151","0","cutoff"])
        self.assertIsNone(report["pending"])
        self.assertTrue(report["matches_65a"])
        self.assertFalse(report["training_eligible"])
        self.assertEqual(report["joined"],[
            dict(turn=143,seat=0,id=524293,site=531,owners=[62,0],orders=["524293,UNIT_BOMBARD"],
                 queue=["UNIT_BOMBARD"],accepted=True,next_city=(0,524293,3),next_queue=["UNIT_BOMBARD"],
                 production=dict(before=5.40234375,after=5.40234375,credited=10.8)),
            dict(turn=146,seat=1,id=720905,site=823,owners=[62,1],orders=["720905,UNIT_CUIRASSIER"],
                 queue=["UNIT_CUIRASSIER"],accepted=True,next_city=(1,720905,5),next_queue=["UNIT_CUIRASSIER"],
                 production=dict(before=9.6015625,after=11.203125,credited=20.8))
        ])

    @unittest.skipUnless(GAME.is_dir() and (CLIENT.parent/"runs/local-65a/long/Lua.log").exists(),
                         "returning city experiment required")
    def test_should_preserve_order_before_the_pending_acceptance(self) -> None:
        folder=CLIENT.parent/"runs/local-65a/long"
        report=_audit65(GAME,folder)
        self.assertEqual(report["confirmed"],90)
        self.assertEqual(report["stop"],["143","0","refuse","blocker"])
        self.assertEqual(report["joined"],[dict(turn=143,seat=0,id=524293,site=531,owners=[62,0],
                                                orders=["524293,UNIT_BOMBARD"],queue=[])])
        self.assertIn("|143|0|blocked|ENDTURN_BLOCKING_CONSIDER_DISLOYAL_CITY|",
                      (folder/"Lua.log").read_text(encoding="utf8",errors="replace"))

    def test_should_confirm_rebelled_cities_one_at_a_time(self) -> None:
        result=subprocess.run(["texlua","client/test_lab_accept.lua"],cwd=CLIENT.parent,timeout=15,
                              text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(result.stdout.strip(),"verified keep")

    @unittest.skipUnless(GAME.is_dir() and SOURCE.exists(),"real turn 142 required")
    def test_should_bind_acceptance_to_the_current_handoff(self) -> None:
        script=_resume65b(GAME)["PairTrial.lua"]
        _syntax(script)
        self.assertIn(b"joined[c.id]=s.known[c.id]",script)
        self.assertEqual(script.count(b"accept.request(p,view,expected.joined,blocker)"),1)
        self.assertIn(b"accept.observe(p,view,expected.joined)",script)

    def test_should_reject_duplicate_late_and_foreign_handoffs(self) -> None:
        start="PairTrial: PAIR5|1|143|0|start"
        join="PairTrial: CityJoined|143|0|524293|11|13"
        begin="PairTrial: PAIR5|2|143|0|begin"
        self.assertEqual(_handoff([start,join,begin]),[(143,0,524293,11,13)])
        for rows in ([join],[start,join,join],[start,begin,join],[start,join.replace("|0|","|1|")],
                     [start,join.replace("|11|","|40|")]):
            with self.assertRaises(ValueError):
                _handoff(rows)

    def test_should_distinguish_handoff_from_pending_city_orders(self) -> None:
        result=subprocess.run(["texlua","client/test_lab_join.lua"],cwd=CLIENT.parent,timeout=15,
                              text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(result.stdout.splitlines(),["CityJoined|143|0|524293|11|13","handoff ok"])

    @unittest.skipUnless(GAME.is_dir() and SOURCE.exists(),"real turn 142 required")
    def test_should_only_admit_at_checked_entry_and_preserve_old_script(self) -> None:
        self.assertEqual(_resume64(GAME)["PairTrial.lua"],(PREVIOUS/"PairTrial.lua").read_bytes())
        script=_resume65(GAME)["PairTrial.lua"]
        _syntax(script)
        self.assertIn(b"trial.rounds=9\ntrial.turn=142",script)
        self.assertEqual(script.count(b"not admit("),1)
        self.assertIn((CLIENT/"duo_empire.lua").read_bytes(),script)
        self.assertLess(script.index(b"seatState=memory[trial.seat]"),script.index(b"not admit("))
        self.assertLess(script.index(b"not admit("),script.index(b"campaign.reconcile(Players"))
        self.assertLess(script.index(b"not admit("),script.index(b'log("begin")'))
