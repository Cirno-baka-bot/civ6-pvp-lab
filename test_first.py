"""同一次模拟启动中连接本机菜单、加载、换人回调和真实试跑包。"""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
import zipfile

from client.first_trial import BODY,CHANGE,ROOT,REFERENCE,check_pilot,verify_pilot
from client.opening_pack import scenario
from client.launch_sources import launch_sources
from research_path import load
from test_duel import GAME,HOST,ROOM,_menu_source
from test_long import _native_checks
from test_volley_guest import _run_extra

PILOT=ROOT/"runs/PairFirst-26.zip"
LEGACY=ROOT/"runs/PairFirst-25.zip"


def run_first(game: Path,archive: Path,fault: str="clean") -> str:
    verify_pilot(archive)
    edges=scenario(game,ROOT/"runs/opening-01.json",1)[1]
    nodes=sorted(load(game).parents)
    with zipfile.ZipFile(archive) as z:
        front={k:z.read("PairTrial/"+k) for k in (HOST,ROOM)}
        sources=(fault+"\n"+_menu_source(game,front)+"\n--CHECK_FIRST--\n"+
                 _native_checks(game)+"\n--CHECK_LAUNCH--\n"+launch_sources(game))
        return _run_extra(z.read(BODY).decode(),z.read(CHANGE).decode(),nodes,edges,
                          "long","test_campaign.lua",sources)


@unittest.skipUnless(PILOT.is_file() and GAME.is_dir() and shutil.which("texlua"),"requires pilot and client scripts")
class FirstTrial(unittest.TestCase):
    def test_should_validate_recommended_map_in_both_archives(self) -> None:
        from test_long import verify_archive
        pilot=ROOT/"runs/PairFirst-59.zip"
        if not pilot.exists() or not REFERENCE.exists():
            self.skipTest("requires local duel archives")
        self.assertIn("|12|0|cutoff",run_first(GAME,pilot))
        verify_pilot(ROOT/"runs/PairFirst-34.zip")
        verify_pilot(ROOT/"runs/PairFirst-36.zip")
        verify_pilot(ROOT/"runs/PairFirst-37.zip")
        verify_pilot(ROOT/"runs/PairFirst-38.zip")
        verify_pilot(ROOT/"runs/PairFirst-39.zip")
        verify_pilot(ROOT/"runs/PairFirst-40.zip")
        verify_pilot(ROOT/"runs/PairFirst-41.zip")
        verify_pilot(ROOT/"runs/PairFirst-42.zip")
        verify_pilot(ROOT/"runs/PairFirst-43.zip")
        verify_pilot(ROOT/"runs/PairFirst-44.zip")
        verify_pilot(ROOT/"runs/PairFirst-45.zip")
        verify_pilot(ROOT/"runs/PairFirst-46.zip")
        verify_pilot(ROOT/"runs/PairFirst-47.zip")
        verify_pilot(ROOT/"runs/PairFirst-49.zip")
        verify_pilot(ROOT/"runs/PairFirst-50.zip")
        verify_pilot(ROOT/"runs/PairFirst-51.zip")
        verify_pilot(ROOT/"runs/PairFirst-52.zip")
        verify_pilot(ROOT/"runs/PairFirst-53.zip")
        verify_pilot(ROOT/"runs/PairFirst-54.zip")
        verify_pilot(ROOT/"runs/PairFirst-55.zip")
        verify_pilot(ROOT/"runs/PairFirst-56.zip")
        verify_pilot(ROOT/"runs/PairFirst-57.zip")
        verify_pilot(ROOT/"runs/PairFirst-58.zip")
        edges=scenario(GAME,ROOT/"runs/opening-01.json",1)[1]
        logs=verify_archive(REFERENCE,sorted(load(GAME).parents),edges,GAME)
        self.assertIn("|151|0|cutoff",logs[0])
        self.assertEqual(logs[0].count("Resource56|"),300)
        self.assertNotIn("SeatMemoryRejected",logs[0])
        self.assertEqual(logs[0].count("SeatMemory1|"),300)
        self.assertEqual(logs[0].count("|reported|"),300)
        self.assertIn("Resource56|2|0|peace|reported|-|RESOURCE_IRON=188|RESOURCE_IRON=-1",logs[0])
        self.assertIn("Resource56|2|1|peace|reported|-|RESOURCE_IRON=178|RESOURCE_IRON=-1",logs[0])

    @classmethod
    def setUpClass(cls) -> None:
        cls.log=run_first(GAME,PILOT)
        cls.lines=cls.log.splitlines()

    def test_should_keep_settings_across_menu_launch_and_handoffs(self) -> None:
        self.assertEqual(self.lines[:3],["DUEL1|setup","DUEL1|host","DUEL1|launch"])
        result=check_pilot(["SIMULATED_API_ONLY",*self.lines],PILOT)
        self.assertEqual((result["rounds"],result["hands"],result["source"]),(11,22,"simulated"))
        self.assertIs(result["training_eligible"],False)
        self.assertEqual(check_pilot(["[1.0] Lua: "+line for line in self.lines],PILOT)["source"],"unverified")
        self.assertEqual([row["production"] for row in result["opening"]],["UNIT_SLINGER"]*2)
        self.assertEqual([row["civic"] for row in result["opening"]],["CIVIC_CODE_OF_LAWS"]*2)

    def test_should_refuse_changed_game_settings_or_missing_second_seat(self) -> None:
        for key in ("trade","victory","seat"):
            with self.subTest(key=key):
                log=run_first(GAME,PILOT,key)
                self.assertIn("|refuse|",log)
                self.assertNotIn("|sent|",log)
                with self.assertRaises(ValueError):
                    check_pilot(log.splitlines(),PILOT)

    def test_should_reproduce_legacy_stop_when_range_is_absent(self) -> None:
        with self.assertRaisesRegex(ValueError,r"\|1\|1\|refuse\|api"):
            run_first(GAME,LEGACY,"absent")
        self.assertEqual(run_first(GAME,PILOT,"absent"),self.log)
        with self.assertRaisesRegex(ValueError,r"\|1\|1\|refuse\|api"):
            run_first(GAME,PILOT,"invalid")

    def test_should_reject_unconfirmed_missing_and_spliced_events(self) -> None:
        end=self.lines[-1]
        self.assertTrue(end.endswith("|12|0|cutoff"))
        bad_end=end.replace("|cutoff","|terminal|0|VICTORY_CONQUEST|-")
        for lines in [self.lines[:-1],self.lines[1:],self.lines[:2]+self.lines[3:],
                      self.lines+["DUEL1|setup"],self.lines+["PAIR4|1|12|0|begin"],
                      [*self.lines[:-1],bad_end],self.lines+self.lines,
                      [line for line in self.lines if "|observed|found|" not in line],
                      [line.replace("|observed|found|41,","|observed|found|42,") for line in self.lines]]:
            with self.assertRaises(ValueError):
                check_pilot(lines,PILOT)

    def test_should_reject_other_archives_or_changed_frontend(self) -> None:
        with self.assertRaises(ValueError):
            verify_pilot(REFERENCE)
        with TemporaryDirectory() as d:
            bad=Path(d)/"modified.zip"
            with zipfile.ZipFile(PILOT) as z,zipfile.ZipFile(bad,"x") as out:
                for name in z.namelist():
                    content=z.read(name)
                    out.writestr(name,content[:-1] if name.endswith(ROOM) else content)
            with self.assertRaises(ValueError):
                verify_pilot(bad)
