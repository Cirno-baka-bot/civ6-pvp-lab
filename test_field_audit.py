"""核对混编集火、终局和不一致的真实战斗表。"""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from client.field_audit import _center,_index,report
from saves import unpack
from state_probe import _catalog,_parse
from test_duel import GAME
from client.live_summary import summarize
from client.train_economy import decisions

RUNS=Path(__file__).resolve().parent/"runs"


class FieldTests(unittest.TestCase):
    @unittest.skipUnless((RUNS/"local-66b/long/auto/AutoSave_0172.Civ6Save").exists() and GAME.is_dir(),
                         "capture and same-round counterattack required")
    def test_should_require_capture_receipt_and_new_center_for_same_round_counterattack(self) -> None:
        source=RUNS/"local-66b/long"
        lines=(source/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        events=[r.split("|",2)[2] for r in lines if r.startswith("PairTrial: PAIR5|")
                and int(r.split("|")[1]) in (*range(4021,4028),*range(4095,4099))]
        battles=(source/"CombatLog.csv").read_text(encoding="utf-8-sig").splitlines()
        chosen=[s for s in battles if s.startswith("171, ") and ("4259844:2162717" in s or "7798835:1703956" in s)]
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/"auto").mkdir()
            for turn in (171,172):
                name=f"AutoSave_{turn:04d}.Civ6Save"
                shutil.copyfile(source/"auto"/name,folder/"auto"/name)
            text="\n".join(f"PairTrial: PAIR5|{i}|{r}" for i,r in enumerate(events,1))
            (folder/"CombatLog.csv").write_text("\n".join([battles[0],*chosen]),encoding="utf8")
            (folder/"Lua.log").write_text(text,encoding="utf8")
            self.assertEqual(report(folder)["actions"],{"assault":1,"shell":1})
            for broken in (text.replace("captured,655367","captured,655368"),
                           text.replace("observed|keep|655367","observed|keep|655369"),
                           text.replace("effect|captured","effect|defense")):
                (folder/"Lua.log").write_text(broken,encoding="utf8")
                with self.assertRaises(ValueError):
                    report(folder)

    def test_cap_does_not_imply_a_unique_raw_damage_table(self) -> None:
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/"Lua.log").write_text(
                "PairTrial: ShotCheck|1|94|0|42|91|25|100|45|11|0|1|8576|100\n"
                "PairTrial: PAIR5|1|94|0|shot|42|91|25|34|65536|1|1|single\n"
                "PairTrial: PAIR5|2|94|0|sent|ranged|42,1,2,2,2|-\n"
                "PairTrial: PAIR5|3|94|0|effect|vacant\n"
                "PairTrial: PAIR5|4|94|0|observed|ranged|42,1,2,2,2\n",encoding="utf8")
            for dealt,compatible in ((92,1),(89,1),(91,0)):
                (folder/"CombatLog.csv").write_text(
                    "AttackerDmg,DefenderDmg\n"
                    f"94,0,1,1:1,42:91,UNIT_CROSSBOWMAN,UNIT_SCOUT,42,15,3,-4,0,{dealt}\n",
                    encoding="utf8")
                self.assertEqual(report(folder)["precise"],compatible)

    @unittest.skipUnless((RUNS/"local-54b/long/auto/AutoSave_0073.Civ6Save").exists() and GAME.is_dir(),
                         "local district capture")
    def test_should_match_city_to_different_center_id_and_reject_wrong_plot_or_owner(self) -> None:
        folder=RUNS/"local-54b/long"
        blob=(folder/"auto/AutoSave_0073.Civ6Save").read_bytes()
        state=_parse(unpack(blob)[1],_catalog(GAME),side=40)
        command="1507338,24,19,25,17"
        self.assertEqual(_center(state,1,"393221",command),"917517")
        for owner,city,order in ((0,"393221",command),(1,"917517",command),
                                 (1,"393221","1507338,24,19,26,21")):
            with self.assertRaises(ValueError):
                _center(state,owner,city,order)

    @unittest.skipUnless((RUNS/"local-52b/long/CombatLog.csv").is_file(),"local trial 52")
    def test_should_distinguish_engine_damage_from_controller_receipt(self) -> None:
        folder=RUNS/"local-52b/long"
        summary=summarize(folder)
        self.assertFalse(summary["training_eligible"])
        self.assertEqual(summary["stop"],["6842","71","1","refuse","timeout"])
        self.assertEqual((summary["hands"],summary["confirmed"]),(141,2004))
        data=report(folder)
        self.assertEqual(data["actions"],dict(shell=23,melee=11,ranged=62,assault=4))
        self.assertEqual((data["precise"],data["integer"]),(62,48))
        self.assertEqual(data["interrupted"],dict(turn=71,actor="393219:65536",unit="UNIT_SCOUT",
            preview=97,taken=100,dealt=1,integer_difference=30,integer_preview=97,
            integer_hit=True,preview_compatible=True))
        lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=decisions(lines)
        self.assertEqual([sum(r.selected==i for r in rows) for i in range(5)],[50,4,6,11,30])

    def test_should_reject_ambiguous_records_and_ignore_other_players(self) -> None:
        row=["12","0","1","1:1","2:3","unit","unit","20","20","0","0","30","30"]
        self.assertEqual(_index([["12","3"]+row[2:]]),{})
        for rows in ([row,row],[row[:-1]]):
            with self.assertRaises(ValueError):
                _index(rows)

    @unittest.skipUnless((RUNS/"local-50a/long/CombatLog.csv").exists(),"local captures")
    def test_should_count_the_terminal_attack_only_once(self) -> None:
        data=report(RUNS/"local-50a/long")
        self.assertEqual(data["actions"],dict(shell=4,assault=5,ending_assault=1,ranged=79,melee=30))
        self.assertEqual((data["precise"],data["integer"]),(79,64))
        self.assertEqual(data["shooters"],dict(UNIT_ARCHER=68,UNIT_SLINGER=11))

    @unittest.skipUnless((RUNS/"local-51a/long/CombatLog.csv").exists(),"local captures")
    def test_should_reject_altered_damage_and_missing_receipt(self) -> None:
        folder=RUNS/"local-51a/long"
        data=report(folder)
        self.assertEqual((data["precise"],data["integer"]),(44,35))
        self.assertEqual(data["same_target"],{"shell+assault":2,"ranged+ranged":7,
                                              "shell+shell":1,"shell+shell+assault":1})
        lua=(folder/"Lua.log").read_bytes()
        table=(folder/"CombatLog.csv").read_bytes()
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"auto").mkdir()
            for path in (folder/"auto").glob("AutoSave_*.Civ6Save"):
                shutil.copyfile(path,root/"auto"/path.name)
            for a,b in ((lua.replace(b"|1753|35|1|observed|ranged",b"|1753|35|1|observed|skip"),table),
                        (lua,table.replace(b"25, 20, 0, -2, 0, 45",b"25, 20, 0, -2, 0, 31"))):
                (root/"Lua.log").write_bytes(a)
                (root/"CombatLog.csv").write_bytes(b)
                with self.assertRaisesRegex(ValueError,"missing attack receipt|ranged receipt disagrees"):
                    report(root)
