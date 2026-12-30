"""第 151 回合记忆接续与移动验证。"""
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from client.lab_audit66 import _audit66, _hands, _walks
from client.lab_branch65 import _resume65b
from client.lab_branch66 import CLIENT, PREVIOUS, SOURCE, _capture, _memory150, _resume66, _resume66b
from client.lab_branch173 import PREVIOUS as PLAYED, _probe173
from client.lab_probe94 import _compare
from test_duel import GAME
from test_lab_branch94 import _syntax


class Local66(unittest.TestCase):
    def test_should_bind_steps_to_receipts_and_reject_disconnected_routes(self) -> None:
        rows=[
            "PairTrial: PAIR5|19|151|0|advance|3932164,650,650,1",
            "PairTrial: PAIR5|20|151|0|sent|move|3932164,9,15,10,16|-",
            "PairTrial: Walk66|151|0|3932164|609|650|0|17|16|0",
            "PairTrial: PAIR5|21|151|0|observed|move|3932164,9,15,10,16",
        ]
        self.assertEqual(_walks(rows)["closer"],1)
        for change in ("|608|650|0|","|609|650|1|"):
            with self.assertRaises(ValueError):
                _walks([r.replace("|609|650|0|",change) for r in rows])
        with self.assertRaisesRegex(ValueError,"missing move history"):
            _walks(rows[:2]+rows[3:])

    @unittest.skipUnless(GAME.is_dir() and (PLAYED/"branch.json").exists(),"needs real 151–172")
    def test_should_replay_captured_city_and_reject_a_corrupt_hand(self) -> None:
        report=_audit66(GAME,PLAYED)
        self.assertEqual(json.loads(json.dumps(report)),json.loads((PLAYED/"branch.json").read_text()))
        self.assertEqual(report["stop"],["173","0","refuse","queue_shape"])
        self.assertEqual(report["memory"],dict(decoded=44,with_routes=44,largest=19))
        self.assertIs(report["training_eligible"],False)
        lines=(PLAYED/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        session=hashlib.sha256((PLAYED/"PairTrial.lua").read_bytes().partition(b"\n")[2]).hexdigest()
        first=next(i for i,r in enumerate(lines) if r.startswith("PairTrial: SeatMemory1|"))
        lines[first]=lines[first].replace("Sseed:N1856074659","Sseed:N1856074658")
        with self.assertRaises(ValueError):
            _hands(lines,session)

    def test_should_read_only_local_queues(self) -> None:
        result=subprocess.run(["texlua","client/test_lab_queue66.lua"],cwd=CLIENT.parent,
                              text=True,capture_output=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn("queue checks ok",result.stdout)

    @unittest.skipUnless(GAME.is_dir() and (CLIENT.parent/"runs/local-66c/long/Lua.log").exists(),
                         "requires the isolated 173 probe")
    def test_should_find_exactly_one_stable_queue_mismatch_without_orders(self) -> None:
        folder=CLIENT.parent/"runs/local-66c/long"
        self.assertEqual(_probe173(GAME)["PairTrial.lua"],(folder/"PairTrial.lua").read_bytes())
        self.assertEqual(_compare(GAME,folder,173)["stocks"],17)
        lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertFalse(any("|sent|" in r or "Runtime Error:" in r for r in lines))
        self.assertEqual(lines[-2:],["PairTrial: PAIR5|6|173|0|refuse|probe_done",
                                    "PairTrial: Lab94|exit|173"])
        readings=[r.split("|") for r in lines if r.startswith("PairTrial: Queue66|")]
        self.assertEqual(len(readings),32)
        for sample in range(1,5):
            rows=[r for r in readings if r[1:4]==["173","0",str(sample)]]
            self.assertEqual(len({r[4] for r in rows}),8)
            mismatch=[r[4:14] for r in rows if (r[7]=="0")!=(r[8]=="0")]
            self.assertEqual(mismatch,[["655367","23","20","1","0","0","1","3","8.421875","-20.7890625"]])
            self.assertIn(f"PairTrial: QueueMatch|{sample}|false",lines)

    def test_should_only_allow_completed_heads_to_change(self) -> None:
        result=subprocess.run(["texlua","client/test_lab_study66.lua"],cwd=CLIENT.parent,
                              text=True,capture_output=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn("study handoff ok",result.stdout)

    @unittest.skipUnless(GAME.is_dir() and (CLIENT.parent/"runs/local-66a/long/Lua.log").exists(),
                         "real refused handoff required")
    def test_should_preserve_first_refusal_and_validate_new_entry(self) -> None:
        folder=CLIENT.parent/"runs/local-66a/long"
        self.assertEqual(_resume66(GAME)["PairTrial.lua"],(folder/"PairTrial.lua").read_bytes())
        lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertEqual(lines[-1],"PairTrial: Lab94|exit|151")
        self.assertIn("PairTrial: PAIR5|3|151|0|refuse|checkpoint",lines)
        self.assertFalse(any("|sent|" in s for s in lines))
        script=_resume66b(GAME)["PairTrial.lua"]
        _syntax(script)
        self.assertIn(b"if count~=roster or not study66(p,restored)",script)

    def test_should_isolate_recent_routes_and_roundtrip_each_receipt(self) -> None:
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"capture.lua"
            path.write_bytes(_capture())
            result=subprocess.run(["texlua","client/test_lab_recent.lua",str(path)],text=True,
                                  cwd=CLIENT.parent,capture_output=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn("movement memory ok",result.stdout)

    @unittest.skipUnless(SOURCE.exists(),"needs the real handoff")
    def test_should_read_both_real_seats_from_their_own_turn_150_pages(self) -> None:
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"decode.lua"
            path.write_bytes(b"local captureMemory=(function()\n"+_capture()+b"\nend)()\n"+_memory150()+b"""
for seat=0,1 do
    local s,seed=read94(seat)
    assert(not s.recent and seed==(seat==0 and 362022477 or 2032604699))
    local n=0
    for _ in pairs(s.known) do n=n+1 end
    assert(n==(seat==0 and 6 or 9))
    assert(s.known[seat==0 and 524293 or 720905])
end""")
            result=subprocess.run(["texlua",str(path)],text=True,capture_output=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    @unittest.skipUnless(GAME.is_dir() and SOURCE.exists(),"needs the local game")
    def test_should_preserve_previous_controller_and_extend_the_experiment(self) -> None:
        self.assertEqual(_resume65b(GAME)["PairTrial.lua"],(PREVIOUS/"PairTrial.lua").read_bytes())
        files=_resume66(GAME)
        script=files["PairTrial.lua"]
        _syntax(script)
        self.assertIn(b"trial.rounds=50\ntrial.turn=151",script)
        self.assertIn(b"turn<151 or turn>201",script)
        self.assertIn(b"turn<151 or turn>201",files["PlayerChange.lua"])
        self.assertIn(b"turn~=150 and turn~=151",script)
        self.assertEqual(script.count(b"recent.remember(seatState,u,pending)"),1)
        self.assertEqual(script.count(b"recent.avoid(s,u)"),2)
        self.assertIn(b"if UI.IsGameCoreBusy() or UI.IsProcessingMessages() then return end",script)
