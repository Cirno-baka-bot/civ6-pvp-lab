"""议会阶段和常规回合交界的确定性回归。"""
import csv
from pathlib import Path
import shutil
import subprocess
import unittest

from header_probe import _identifier

CLIENT=Path(__file__).parent/"client"
CAPTURE=CLIENT.parent/"runs/local-50a/long"


@unittest.skipUnless(shutil.which("texlua"),"requires texlua")
class CongressTests(unittest.TestCase):
    def test_should_vote_once_per_active_seat_and_keep_the_next_regular_turn(self) -> None:
        check=subprocess.run(["texlua","test_congress.lua"],cwd=CLIENT,capture_output=True,
                             text=True,timeout=10)
        self.assertEqual(check.returncode,0,check.stdout+check.stderr)
        self.assertIn("congress ok",check.stdout)


@unittest.skipUnless((CAPTURE/"World_Congress.csv").is_file(),"requires local congress capture")
class CongressCapture(unittest.TestCase):
    def test_should_confirm_each_vote_with_the_engine_and_resume_both_seats(self) -> None:
        lines=(CAPTURE/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        first=lines.index("PairTrial: PAIR5|6403|61|1|end_requested")
        last=lines.index("PairTrial: PAIR5|6404|62|0|start")
        actions=[s.split("Congress|",1)[1] for s in lines[first+1:last] if s.startswith("PairTrial: Congress|")]
        self.assertEqual(len(actions),8)
        with (CAPTURE/"World_Congress.csv").open(encoding="utf-8-sig",newline="") as stream:
            log=[row for row in csv.reader(stream,skipinitialspace=True) if row[0]=="61"]
        self.assertEqual(log[0],["61","WORLD CONGRESS","CALLED TO SESSION"])
        names={"WC_RES_MERCENARY_COMPANIES","WC_RES_MIGRATION_TREATY"}
        self.assertCountEqual([r[2] for r in log if r[1]=="RESOLUTION DECIDED"],names)
        for seat in ("0","1"):
            key="61|1|"+seat
            i=int(seat)*4
            self.assertEqual(actions[i],"open|"+key)
            self.assertEqual(actions[i+3],"submitted|"+key+"|2")
            votes=[r[2:] for r in log if r[1]=="VOTES" and r[3]==seat]
            self.assertCountEqual(votes,[[name,seat,"1"] for name in names])
            options=[r for r in log if r[1]=="OPTIONS" and r[3]==seat]
            self.assertCountEqual([r[2] for r in options],names)
            # The engine records target IDs. The UI command takes an index in PossibleTargets.
            for r in options:
                prefix=f"vote|{key}|R:{_identifier(r[2])-(1<<32)}:{r[4]}:"
                self.assertEqual(sum(a.startswith(prefix) for a in actions[i+1:i+3]),1)
            for event in ("begin","observed|move","observed|build","end_requested"):
                self.assertTrue(any(f"|62|{seat}|{event}" in s for s in lines[last:]),event)
        self.assertTrue((CAPTURE/"auto/AutoSave_0063.Civ6Save").is_file())
