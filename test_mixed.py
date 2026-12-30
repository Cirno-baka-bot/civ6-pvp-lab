"""混编射击训练、样本隔离、包内发令和重新选靶。"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.first_trial import BODY,ROOT,_reference
from client.train_mixed import _BASE,_evaluate,_program
from client.mixed_audit import _replay
from client.mixed_review import _coverage,_repeat
from client.check_duo import _shot_checks,_shot
from test_duel import GAME


def _fixture() -> list[str]:
    body=_reference()[BODY].decode()
    start=body.index("local joint\n")
    end=body.index("-- Both isolated trials",start)
    direct=body[body.index("local function directUnit"):body.index("local function reviewIdle")]
    stubs="""
local trial={turn=64,seat=0}
local sequence=0
local function gate() return true end
local function log(msg)
    sequence=sequence+1
    print("PAIR5|"..sequence.."|64|0|"..msg)
end
"""
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"fixture.lua"
        path.write_text(stubs+body[start:end]+direct+
                        (ROOT/"client/test_mixed_guest.lua").read_text(encoding="utf8"),encoding="utf8")
        run=subprocess.run(["texlua",str(path)],capture_output=True,text=True,timeout=10)
        if run.returncode:
            raise ValueError(run.stdout[-500:]+run.stderr[-500:])
        return run.stdout.splitlines()


@unittest.skipUnless(shutil.which("texlua"),"requires Lua")
class MixedTests(unittest.TestCase):
    def test_unsupported_units_certain_kill_and_existing_models(self) -> None:
        run=subprocess.run(["texlua","client/test_mixed.lua"],capture_output=True,cwd=ROOT,
                           text=True,check=True,timeout=10)
        self.assertEqual(run.stdout.strip(),"mixed ok")

    @unittest.skipUnless(GAME.is_dir() and (ROOT/"runs/local-57a/long/CombatLog.csv").is_file(),"trial 57")
    def test_existing_receipts_impose_an_upper_bound_only(self) -> None:
        self.assertEqual(_coverage(),dict(shots=119,with_melee_hands=10,shape=23,
                                          at_most=17,certain_in_subset=11))

    @unittest.skipUnless(GAME.is_dir() and (ROOT/"runs/mixed-59.json").exists(),"mixed weights")
    def test_resampling_changes_only_damage_and_is_repeatable(self) -> None:
        source=_program(GAME)
        result=_repeat(source,list(_BASE),310000379,256)
        self.assertEqual(result["original"],result["candidate"])
        self.assertEqual(_repeat(source,list(_BASE),310000379,256),result)
        with self.assertRaises(ValueError):
            _repeat(source,list(_BASE),310000379,0)

    @unittest.skipUnless((ROOT/"runs/PairDuel-59.zip").exists(),"local duel 59")
    def test_actual_package_checks_other_targets_and_issues_one_changed_shot(self) -> None:
        lines=_fixture()
        self.assertEqual(lines[0],"ShotMenu59|1|64|0|3|1|91|1|2|91")
        self.assertEqual(sum(line.startswith("ShotOption59|") for line in lines),3)
        details=_shot_checks(lines,True)[1]
        _shot(lines[-2].split("|")[5:],"2,2,0,3,0","hp_77",details=details)

    @unittest.skipUnless(GAME.is_dir() and (ROOT/"runs/PairDuel-59.zip").exists(),"local duel 59")
    def test_recompute_visible_choices_and_reject_broken_menu(self) -> None:
        lines=_fixture()
        self.assertEqual(_replay(GAME,["PairTrial: "+v for v in lines]),dict(shots=1,eligible=1,changed=1))
        for bad in (lines[1:],lines[:2]+lines[3:],lines[:1]+lines[2:3]+lines[1:2]+lines[3:],
                    lines[:3],lines[:2]+[lines[2].replace("-5120","-5119")]+lines[3:],
                    [lines[0].replace("|3|1|91|1|","|3|2|91|1|")]+lines[1:]):
            with self.assertRaises(ValueError):
                _replay(GAME,bad)

    @unittest.skipUnless(GAME.is_dir() and (ROOT/"runs/mixed-59.json").exists(),"local mixed inputs")
    def test_training_control_and_frozen_holdout_repeat(self) -> None:
        model=json.loads((ROOT/"runs/mixed-59.json").read_bytes())
        source=_program(GAME)
        self.assertEqual(hashlib.sha256(source.encode()).hexdigest(),model["source_sha256"])
        w=tuple(model["weights"])
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"drill.lua"
            path.write_text(source,encoding="utf8")
            baseline,=_evaluate(path,301000000,512,[_BASE],None)
            self.assertEqual((baseline.squares,baseline.changed),(0,0))
            same,=_evaluate(path,330000000,200,[w],w)
            self.assertEqual(same.squares,0)
            self.assertGreater(same.changed,0)
            for holdout in model["holdouts"]:
                score,=_evaluate(path,holdout["start"],holdout["pairs"],[w],None)
                self.assertEqual(score.metrics()["score"],holdout["score"])
                self.assertEqual(score.changed,holdout["changed"])
                self.assertGreater(score.metrics()["score"]-score.metrics()["half95"],0.5)
            for bad in (w[:-1],w+(1,),(300,)*8):
                with self.assertRaises(ValueError):
                    _evaluate(path,301000000,4,[bad],None)
