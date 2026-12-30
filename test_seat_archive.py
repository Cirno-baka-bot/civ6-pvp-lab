"""从模拟手和实机日志核对断点与资源信号。"""
from dataclasses import replace
import shutil
import unittest

from seat_archive import _collect,_decode,_reports,ROOT
from production_resume import _archive_replay,_restart
from test_duel import GAME
from test_seat_memory import TRIAL
from test_long import verify_archive
from client.opening_pack import scenario
from research_path import load


@unittest.skipUnless(shutil.which("texlua") and TRIAL.is_file() and GAME.is_dir(),"requires local archive")
class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        nodes=sorted(load(GAME).parents)
        edges=scenario(GAME,ROOT/"runs/opening-01.json",1)[1]
        session=verify_archive(TRIAL,nodes,edges)[0]
        cls.lines=["PairTrial: "+s for s in session.splitlines()]
        cls.token=next(s.split("|")[5] for s in cls.lines if "|session|" in s)

    def test_next_turn_and_other_seat_are_excluded_from_visible_change(self) -> None:
        hands=_collect(self.lines,self.token,82)
        self.assertEqual(len(hands),164)
        self.assertEqual(len(_decode(hands,self.token)),164)
        self.assertEqual(_reports(hands)["counts"],{"peace/reported":164})
        self.assertEqual(_collect(self.lines[:self.lines.index(next(s for s in self.lines
                         if "|83|0|start" in s))],self.token,82),hands)
        with self.assertRaises(ValueError):
            _reports([hands[0],hands[1],replace(hands[2],report=(*hands[2].report[:-1],"-"))])

    def test_wrong_session_missing_chunk_changed_order_and_wrong_receipt_fail(self) -> None:
        for needle in ("|observed|found","SeatMemory1|","Resource56|","|end_requested"):
            lines=self.lines.copy()
            lines.pop(next(i for i,s in enumerate(lines) if needle in s))
            with self.assertRaises(ValueError):
                _collect(lines,self.token,2)
        with self.assertRaises(ValueError):
            _collect(self.lines,"b"*64,2)
        hands=_collect(self.lines,self.token,2)
        for bad in [replace(hands[0],sequence=11),replace(hands[0],pages=hands[1].pages),
                    replace(hands[0],draw="12345"),replace(hands[0],moves=999)]:
            with self.assertRaises(ValueError):
                _decode([bad,*hands[1:]],self.token)

    def test_isolated_process_rejects_wrong_turn_other_seat_and_missing_page(self) -> None:
        first,second=_collect(self.lines,self.token,1)
        self.assertEqual(_restart(self.token,first,2,0,[]),({"RESOURCE_IRON":189},[]))
        for prior,turn in ((first,3),(second,2),(replace(first,pages=first.pages[:-1]),2)):
            with self.assertRaises(ValueError):
                _restart(self.token,prior,turn,0,[])

    @unittest.skipUnless((ROOT/"runs/local-57a/long/Lua.log").is_file() and
                         (ROOT/"runs/PairDuel-58.zip").is_file(),"requires real 57 and new sampler")
    def test_real_handoffs_recover_draws_and_public_resource_changes(self) -> None:
        self.assertEqual(_archive_replay(GAME),dict(restarts=184,matched=139,
                         changed_without_memory=71,resource_deltas=371))
