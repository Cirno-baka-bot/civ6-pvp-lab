"""双席试验退出条件，使用人工时间和归档的历史终局。"""
from pathlib import Path
import unittest

from client.session_watch import Watch


class WatchTests(unittest.TestCase):
    def test_should_reject_foreign_duplicate_and_late_sessions(self) -> None:
        w=Watch("x",0,0)
        line="PairTrial: PAIR5|1|1|0|session|x|841729|381629|150|0"
        with self.assertRaises(ValueError):
            w.feed(line.replace("x","y"),1)
        w.feed(line,1)
        with self.assertRaises(ValueError):
            w.feed(line,2)
        self.assertEqual(w.stop(90),"")
        self.assertEqual(w.stop(91),"stalled")
        self.assertEqual(Watch("x",0,0).stop(360),"no_session")
        self.assertEqual(Watch("x",0,2099,5).stop(2100),"deadline")

    def test_should_allow_endgame_menu_to_arrive(self) -> None:
        w=Watch("x",0,1,2)
        w.feed("PairTrial: PAIR5|3|1|0|terminal|0",2)
        self.assertEqual(w.stop(26),"")
        self.assertEqual(w.stop(27),"terminal")
        w.feed("EndGameMenu: Showing EndGame Menu",5)
        self.assertEqual(w.stop(5),"terminal")

    @unittest.skipUnless(all(Path(f"runs/local-{g}/long/Lua.log").is_file()
                             for g in ("50a","51a","52b")),"local traces")
    def test_should_stop_on_recorded_refusal_and_conquest(self) -> None:
        for version,n,reason in (("50a",7416,"terminal"),("51a",6101,"refuse"),("52b",6842,"refuse")):
            folder=Path(f"runs/local-{version}/long")
            token=(folder/"PairTrial.lua").read_bytes().splitlines()[0].split(b'"')[1].decode()
            watch=Watch(token,0,0)
            for line in (folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines():
                watch.feed(line,3)
            self.assertEqual((watch.stop(4),watch.number),(reason,n))
