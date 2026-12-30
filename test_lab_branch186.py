"""第 186 回合真实研究进度超额的回归与对局证据。"""
from collections import Counter
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.lab_audit69 import _audit69, _opening, _research
from client.lab_branch186 import CLIENT, PREVIOUS, _quote, _resume69
from test_duel import GAME
from test_lab_branch94 import _syntax

PLAYED=CLIENT.parent/"runs/local-69a/long"


class ResearchTest(unittest.TestCase):
    def test_should_only_exclude_locked_nodes_with_nonpositive_remaining_cost(self) -> None:
        src=(CLIENT/"duo_strategy.lua").read_bytes()
        plan=src[src.index(b"local function planTargets"):src.index(b"local function production")]
        with TemporaryDirectory() as temp:
            path=Path(temp)/"plan.lua"
            path.write_bytes(b"local dynamic={}\nlocal function chooseGoal(rows) return rows[1],rows[1] end\n"
                             +_quote(plan)+b"\nreturn planTargets")
            run=subprocess.run(["texlua","client/test_lab_quote69.lua",str(path)],cwd=CLIENT.parent,
                               capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertIn("quote checks ok",run.stdout)

    def test_should_require_a_different_confirmed_research_in_the_same_hand(self) -> None:
        quote="PairTrial: Quote69|186|1|TECH_COMBUSTION|false|false|513|514"
        action="PairTrial: PAIR5|52|186|1|observed|tech|TECH_ASTRONOMY"
        self.assertEqual(_research([quote,quote,action]),[(186,1,"TECH_COMBUSTION",513,514,"TECH_ASTRONOMY")])
        for bad in ([quote],[quote,action.replace("186","187")],[quote,action.replace("|1|","|0|")],
                    [quote.replace("false","true"),action],[quote.replace("514","512"),action],
                    [quote,action.replace("ASTRONOMY","COMBUSTION")]):
            with self.assertRaises(ValueError):
                _research(bad)

    @unittest.skipUnless(GAME.is_dir() and (PLAYED/"branch.json").exists(),"requires archived 186 game")
    def test_should_replay_turn_186_through_the_201_checkpoint(self) -> None:
        _syntax(_resume69(GAME)["PairTrial.lua"])
        summary=_audit69(GAME,PLAYED)
        self.assertEqual(json.loads(json.dumps(summary)),json.loads((PLAYED/"branch.json").read_text()))
        self.assertEqual(summary["stop"],["201","0","cutoff"])
        self.assertIsNone(summary["pending"])
        self.assertIs(summary["training_eligible"],False)
        self.assertEqual(summary["owner_changes"],[(187,823,62,1),(192,531,0,1),(195,531,1,62)])
        self.assertEqual((summary["hands"],summary["confirmed"]),(30,778))
        before,after=[_opening((f/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines())
                      for f in (PREVIOUS,PLAYED)]
        self.assertEqual(before[:16],after[:16])
        self.assertNotEqual(before[16],after[16])
        self.assertEqual(Counter(map(tuple,before)),Counter(map(tuple,after)))
