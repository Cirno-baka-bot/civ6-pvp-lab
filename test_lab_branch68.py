"""验证生产提醒、建筑状态和隔离续局。"""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.lab_audit66 import _walks
from client.lab_audit68 import _audit68, _prior, _production
from client.lab_branch68 import CLIENT, _probe68, _prompt, _queues, _resume68, _resume68c, _stalled
from client.lab_probe94 import _compare
from test_duel import GAME
from test_lab_branch94 import _syntax

PROBE=CLIENT.parent/"runs/local-68a/long"
PLAYED=CLIENT.parent/"runs/local-68d/long"


class ProductionTest(unittest.TestCase):
    @unittest.skipUnless(GAME.exists() and (PLAYED/"branch.json").exists(),"needs completed experiment")
    def test_should_confirm_both_orders_and_the_loss_before_research_stops(self) -> None:
        report=_audit68(GAME,PLAYED)
        self.assertEqual(json.loads(json.dumps(report)),json.loads((PLAYED/"branch.json").read_text()))
        self.assertEqual(report["owner_changes"],[(175,823,0,62)])
        self.assertEqual(report["stop"],["186","1","refuse","api"])
        self.assertIsNone(report["pending"])
        self.assertIs(report["training_eligible"],False)
        lines=(PLAYED/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertTrue(any("invalid research quote" in s for s in lines))
        for bad in ("Next68|","PAIR5|10|173|0|observed|","snapshot|655367|"):
            with self.assertRaises(ValueError):
                _production([line for line in lines if bad not in line])

    @unittest.skipUnless(GAME.exists() and (CLIENT.parent/"runs/local-68c/long/Lua.log").exists(),
                         "requires the two partial attempts")
    def test_should_distinguish_the_next_prompt_from_no_estimated_completion(self) -> None:
        for suffix,controller in (("b",_resume68),("c",_resume68c)):
            folder=CLIENT.parent/f"runs/local-68{suffix}/long"
            self.assertEqual(controller(GAME)["PairTrial.lua"],(folder/"PairTrial.lua").read_bytes())
            lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
            self.assertEqual(lines[-1],"PairTrial: Lab94|exit|173")
            self.assertIn("PairTrial: Job68|173|0|655367|-764771404",lines)
            self.assertIn("PairTrial: PAIR5|8|173|0|observed|district|65536,DISTRICT_ENCAMPMENT,12,16",lines)
            self.assertFalse(any("|end_requested" in line or "Runtime Error:" in line for line in lines))
            if suffix=="b":
                self.assertIn("PairTrial: Pending68|173|0|0|655367|2",lines)
                self.assertEqual(lines[-2],"PairTrial: PAIR5|56|173|0|refuse|blocker")
                self.assertEqual(len(_prior()),21)
                self.assertGreater(_walks(lines,prior=_prior())["recorded"],0)
            else:
                self.assertIn("PairTrial: Branch94|city|0|655367|6|2.109375|19|0",lines)
                menu=[r.split("|") for r in lines if r.startswith("PairTrial: Menu68|173|0|655367|")]
                self.assertEqual(len({r[4] for r in menu}),18)
                self.assertEqual({int(r[5]) for r in menu},{-1})
                self.assertEqual(lines[-2],"PairTrial: PAIR5|9|173|0|refuse|no_production")
                self.assertFalse(any("|sent|build|" in line for line in lines))

    def test_should_guard_the_local_production_menu(self) -> None:
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"empire.lua"
            path.write_bytes((CLIENT/"lab_completed68.lua").read_bytes()+b"\n"+
                             _queues((CLIENT/"duo_empire.lua").read_bytes()))
            for name,expected in (("production","production probe ok"),("completed","completed queue ok")):
                run=subprocess.run(["texlua",f"client/test_lab_{name}68.lua",str(path)],text=True,
                                   capture_output=True,timeout=15,cwd=CLIENT.parent)
                self.assertEqual(run.returncode,0,run.stdout+run.stderr)
                self.assertIn(expected,run.stdout)

    def test_should_replace_a_completed_job_only_for_its_own_prompt(self) -> None:
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"empire.lua"
            body=(CLIENT/"lab_completed68.lua").read_bytes()+b"\n"+_queues((CLIENT/"duo_empire.lua").read_bytes())
            for case in ("normal","stalled"):
                path.write_bytes(_stalled(_prompt(body)))
                run=subprocess.run(["texlua","client/test_lab_replace68.lua",str(path),case],text=True,
                                   capture_output=True,timeout=15,cwd=CLIENT.parent)
                self.assertEqual(run.returncode,0,run.stdout+run.stderr)
                self.assertIn("replacement ok",run.stdout)
                self.assertEqual("Paused68" in run.stdout,case=="stalled")

    @unittest.skipUnless(GAME.exists() and (PROBE/"Lua.log").exists(),"needs turn 173 probe")
    def test_should_confirm_the_capital_prompt_and_the_completed_granary(self) -> None:
        self.assertEqual(_probe68(GAME)["PairTrial.lua"],(PROBE/"PairTrial.lua").read_bytes())
        self.assertEqual(_compare(GAME,PROBE,173)["stocks"],17)
        lines=(PROBE/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertFalse(any("|sent|" in r or "Runtime Error:" in r for r in lines))
        self.assertEqual(lines[-2:],["PairTrial: PAIR5|6|173|0|refuse|probe_done","PairTrial: Lab94|exit|173"])
        self.assertEqual(sum(r.startswith("PairTrial: Production68|") for r in lines),8)
        for n in range(1,5):
            self.assertIn(f"PairTrial: Notice68|{n}|-513644209|-513644209|"
                          "NOTIFICATION_CHOOSE_CITY_PRODUCTION|nil|nil|0|65536|2",lines)
            self.assertIn(f"PairTrial: Production68|{n}|655367|23|20|1|0|0|true|BUILDING_GRANARY|"
                          "3|-764771404|true|false|34|32|false|false|8.421875|-20.7890625",lines)
            self.assertTrue(any(r.startswith(f"PairTrial: Production68|{n}|65536|9|16|0|0|299201842|")
                                for r in lines))
        script=_resume68(GAME)["PairTrial.lua"]
        _syntax(script)
        self.assertIn(b"local landMode,fogCost=true,0",script)
        self.assertIn(b"if hash==0 then\n        local b",script)
        self.assertIn(b"q:GetSize()~=0 or q:GetCurrentProductionTypeHash()~=0",script)
