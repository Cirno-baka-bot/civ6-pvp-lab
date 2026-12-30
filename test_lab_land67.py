"""离线行军的可见性、实机反例、评估边界与可重复性。"""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.lab_branch66 import CLIENT, SOURCE, _memory150
from client.lab_branch173 import SOURCE as TURN173, _base173
from client.lab_land67 import _MODES, _baseline, _candidate, _evaluate, _fit, _land_policy
from client.lab_losses67 import _losses, _remaining
from client.lab_walk import _simulate
from explore_fit import adjacent
from saves import unpack
from state_probe import _catalog, _parse
from test_duel import GAME
from test_lab_branch94 import _syntax

REPORT=CLIENT.parent/"runs/land-review-67.json"


class LandTest(unittest.TestCase):
    def test_should_distinguish_a_blocked_corridor_from_a_detour(self) -> None:
        lane=set(range(10))
        self.assertEqual(_remaining(10,4,False,lane,9,None)[0],6)
        self.assertNotIn(0,_remaining(10,4,False,lane,9,6))
        self.assertEqual(_remaining(10,4,True,lane,9,None)[0],0)

    @unittest.skipUnless(GAME.is_dir() and REPORT.exists() and TURN173.exists(),"requires local report and trial")
    def test_should_compile_isolated_candidate_without_bypassing_production(self) -> None:
        source=_base173(GAME)["PairTrial.lua"]
        report=REPORT.read_bytes()
        script=_candidate(source,report)
        _syntax(script)
        self.assertEqual(script.count(b"local landMode,fogCost=true,0"),1)
        self.assertIn(b'return nil,"queue_shape"',script)
        self.assertIn(b"recent.remember(seatState,u,pending)",script)
        self.assertIn(b'if not checked or checked.path~=a.path',script)
        with self.assertRaisesRegex(ValueError,"unexpected route report"):
            _candidate(source,report+b" ")
        with self.assertRaisesRegex(ValueError,"unverified movement controller"):
            _candidate(source+b" ",report)

    @unittest.skipUnless(GAME.is_dir() and REPORT.exists(),"requires local review")
    def test_should_replay_losing_pairs_without_omitting_failed_actions(self) -> None:
        losses=_losses(GAME)
        self.assertEqual(losses,json.loads(REPORT.with_name("land-loss-67.json").read_text()))
        self.assertEqual(len(losses),8)
        self.assertEqual([r["steps"] for r in losses],[24]*8)
        self.assertEqual([r["remaining"] for r in losses],[6,5,12,8,4,13,2,1])

    def test_should_use_only_explored_terrain_and_visible_first_steps(self) -> None:
        result=subprocess.run(["texlua","client/test_lab_land67.lua"],cwd=CLIENT.parent,
                              text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn("land visibility ok",result.stdout)

    def test_should_stop_at_allied_blocker_in_either_order(self) -> None:
        policy=_land_policy()
        cases=["9 0 1","9 1 0"]
        self.assertEqual(_simulate(10,4,False,list(range(10)),cases,_MODES,policy,team=True),
                         ["0 1 26 5 12"]*5+["1 0 26 5 12"]*5)
        self.assertEqual(_simulate(10,4,False,list(range(40)),cases,_MODES,policy,team=True),
                         ["1 1 12 0 0"]*10)
        with self.assertRaisesRegex(ValueError,"different baseline"):
            _baseline({"total":1},{"total":2})
        for modes in ((),(1,2),(0,0),(0,5)):
            with self.assertRaisesRegex(ValueError,"invalid route comparison"):
                _evaluate([],1,modes,policy)

    @unittest.skipUnless(GAME.is_dir() and SOURCE.exists(),"requires archived turn 151")
    def test_should_measure_five_remembered_targets_from_babylonian_archer(self) -> None:
        hand=_memory150()
        state=_parse(unpack(SOURCE.read_bytes())[1],_catalog(GAME),side=40)
        archer=state.units[1,1966098]
        self.assertEqual((archer.kind,archer.plot),("UNIT_ARCHER",713))
        view=state.vision[1]
        data=[" ".join(map(str,sorted(view.direct)))]
        for i in range(1600):
            kind=0
            if view.explored[i]:
                name=state.tiles[i].terrain
                kind=2 if name in ("TERRAIN_COAST","TERRAIN_OCEAN") else 3 if name.endswith("_MOUNTAIN") else 1
            data.append(" ".join(map(str,(kind,*adjacent(40,40,True,i)))))
        with TemporaryDirectory() as temp:
            script=Path(temp)/"hand.lua"
            script.write_bytes(b'local captureMemory=dofile("client/seat_memory.lua")\n'+hand+b"\nreturn read94(1)")
            run=subprocess.run(["texlua","client/test_lab_coast67.lua",str(script)],cwd=CLIENT.parent,
                               input="\n".join(data)+"\n",capture_output=True,text=True,timeout=10)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        rows=[list(map(int,r.split())) for r in run.stdout.splitlines()]
        self.assertEqual(sorted(r[:3] for r in rows),[[487,16,29],[531,20,24],[649,16,25],[811,19,24],[847,16,28]])
        self.assertTrue(all(r[3] in (712,753) and 0<r[4]<=r[2] for r in rows))

    @unittest.skipUnless(GAME.is_dir() and REPORT.exists(),"requires local maps and archived report")
    def test_should_replay_full_experiment_with_all_losses(self) -> None:
        report=_fit(GAME)
        self.assertEqual(json.loads(json.dumps(report)),json.loads(REPORT.read_text()))
        self.assertEqual(report["selected"],2)
