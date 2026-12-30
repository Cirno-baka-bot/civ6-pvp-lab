"""对照回合初存档、席内指令和引擎记录。"""
from pathlib import Path
import unittest

from client.duel_state import _states
from saves import unpack
from state_probe import _catalog,_parse
from test_duel import GAME

ROOT=Path(__file__).parent/"runs"
RISK=ROOT/"local-54b/long"
NEW=ROOT/"local-52b/long"
OLD=ROOT/"local-51a/long"


class DuelStateTests(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir() and (RISK/"auto/AutoSave_0072.Civ6Save").is_file()
                         and (NEW/"Lua.log").is_file(),"local duel 52 and 54")
    def test_should_keep_the_scout_alive_after_the_first_changed_order(self) -> None:
        def events(folder: Path) -> list[str]:
            return [s.split("PAIR5|")[1] for s in (folder/"Lua.log").read_text(
                    encoding="utf8",errors="replace").splitlines() if s.startswith("PairTrial: PAIR5|")]
        old,new=events(NEW),events(RISK)
        self.assertEqual(old[1:6839],new[1:6839])
        self.assertEqual(old[6839],"6840|71|1|siege|65536|200|50|1|1|97")
        self.assertEqual(new[6839],"6840|71|1|advance|983049,574,653,2")
        self.assertEqual(new[6867],"6868|71|1|observed|skip|393219,8,15,8,15")
        catalog=_catalog(GAME)
        for t in (71,72):
            raw=(RISK/f"auto/AutoSave_{t:04d}.Civ6Save").read_bytes()
            scout=_parse(unpack(raw)[1],catalog,side=40).units[1,393219]
            self.assertEqual((scout.kind,scout.plot,scout.damage),("UNIT_SCOUT",608,0))

    def test_should_reject_unsupported_dimension(self) -> None:
        with self.assertRaisesRegex(ValueError,"unsupported"):
            _parse(b"",{},side=41)

    @unittest.skipUnless(GAME.is_dir() and (NEW/"Lua.log").is_file() and (OLD/"Lua.log").is_file(),
                         "local duel archives and client required")
    def test_should_confirm_archer_relocation_and_pre_assault_scout_health(self) -> None:
        def events(root: Path) -> list[str]:
            return [s for s in (root/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
                    if s.startswith("PairTrial: PAIR5|")]
        old,new=events(OLD),events(NEW)
        self.assertEqual(old[1:6100],new[1:6100])
        self.assertTrue(old[6100].endswith("|66|1|refuse|no_order"))
        self.assertTrue(new[6100].endswith("|66|1|sent|move|2621440,26,21,27,21|-"))
        self.assertTrue(new[6105].endswith("|observed|ranged|2818055,26,21,26,22"))
        self.assertTrue(new[6109].endswith("|observed|ranged|2621440,27,21,26,19"))
        catalog=_catalog(GAME)
        winning=ROOT/"local-50a/long"
        if (winning/"Lua.log").is_file():
            turn67=unpack((winning/"auto/AutoSave_0067.Civ6Save").read_bytes())[1]
            chariot=_parse(turn67,catalog,side=40).units[0,1835018]
            self.assertEqual((chariot.kind,chariot.plot,chariot.damage),("UNIT_HEAVY_CHARIOT",826,83))
            self.assertEqual(events(winning)[-3:],[
                "PairTrial: PAIR5|7414|67|0|siege|65536|2|0|39|5|16",
                "PairTrial: PAIR5|7415|67|0|sent|assault|1835018,26,20,26,21|-",
                "PairTrial: PAIR5|7416|67|0|terminal|0|VICTORY_CONQUEST|assault"])
        data=unpack((NEW/"auto/AutoSave_0066.Civ6Save").read_bytes())[1]
        with self.assertRaises(ValueError):
            _parse(data,catalog)
        states={i:s for i,s in enumerate(_states(NEW,catalog),1) if i>=66}
        before,after=states[66].units,states[67].units
        self.assertEqual(len(states[66].tiles),1600)
        self.assertEqual(before[1,2621440].plot,866)
        self.assertNotIn((1,2818055),before)
        self.assertEqual((after[1,2621440].plot,after[1,2818055].plot),(867,866))
        self.assertIn((0,1769481),before)
        self.assertNotIn((0,1769481),after)
        self.assertEqual(after[0,1179648].damage-before[0,1179648].damage,32)
        scout=states[71].units[1,393219]
        self.assertEqual((scout.kind,scout.plot,scout.damage),("UNIT_SCOUT",608,0))
