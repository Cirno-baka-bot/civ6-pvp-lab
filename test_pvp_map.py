"""本机推荐图证据回归。"""
from pathlib import Path
import csv
import struct
import unittest

from client.live_summary import _verify_save, _verify_generation, _verify_modding, summarize
from client.session_rules import IDS
from header_probe import _identifier

RUN=Path(__file__).parent/"runs/local-32a/long"
OLD=RUN.parents[1]/"local-26a/long4"
LATEST=RUN.parents[1]/"local-41a/long"
SEARCH=RUN.parents[1]/"local-49a/long"
CONQUEST=RUN.parents[1]/"local-50a/long"


class StartBalanceCapture(unittest.TestCase):
    @unittest.skipUnless((CONQUEST/"Lua.log").is_file(),"requires local conquest capture")
    def test_should_distinguish_balanced_start_from_later_improvements(self) -> None:
        self.check_start(CONQUEST)
        lines=(CONQUEST/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[line.split("PAIR5|")[1].split("|") for line in lines if line.startswith("PairTrial: PAIR5|")]
        observed=[r for r in rows if r[3]=="observed"]
        self.assertEqual([r[1] for r in observed if r[4]=="declare"],["23"])
        military={"UNIT_ARCHER","UNIT_HEAVY_CHARIOT","UNIT_HORSEMAN","UNIT_WARRIOR",
                  "UNIT_SLINGER","UNIT_SPEARMAN","UNIT_CATAPULT","UNIT_BABYLONIAN_SABUM_KIBITTUM"}
        with (CONQUEST/"Player_Stats.csv").open(encoding="utf-8-sig",newline="") as stream:
            stats=list(csv.DictReader(stream,skipinitialspace=True))
        for seat,civ,orders,owned,improved,last in (
            ("0","CIVILIZATION_ETHIOPIA",39,38,3,19),
            ("1","CIVILIZATION_BABYLON_STK",42,34,6,33),
        ):
            builds=[r[5].split(",")[1] for r in observed
                    if r[2]==seat and r[4]=="build" and int(r[1])>=24]
            self.assertEqual(len(builds),orders)
            self.assertLessEqual(set(builds),military)
            work=[int(r[1]) for r in observed if r[2]==seat and r[4]=="improve"]
            self.assertEqual((len(work),max(work)),(improved,last))
            end=[r for r in stats if r["Player"]==civ and r["Game Turn"]=="66"]
            self.assertEqual([(int(r["Num Cities"]),int(r["TILES: Owned"]),int(r["Improved"]))
                              for r in end],[(3,owned,improved)])

    @unittest.skipUnless((LATEST/"Lua.log").is_file(),"requires local Team PVP generation log")
    def test_should_confirm_adjustments_and_both_founded_capitals_for_seed_381629(self) -> None:
        self.check_start(LATEST)

    @unittest.skipUnless((SEARCH/"Lua.log").is_file(),"requires live border trial")
    def test_should_match_map_mods_balance_and_opening_yields_after_search_retraining(self) -> None:
        _verify_modding((SEARCH/"Modding.log").read_text(encoding="utf8",errors="replace"))
        _verify_save((SEARCH/"auto/AutoSave_0001.Civ6Save").read_bytes(),True)
        self.check_start(SEARCH)

    def check_start(self,folder: Path) -> None:
        lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        _verify_generation(lines)
        records=[s.removeprefix("Map Script: ").split() for s in lines if s.startswith("Map Script: civAdd")]
        # Ordered inputs to the mod's own calls. These are weighted scores, not city yields.
        for phase,keys,expected in (
            ("Hill",["majList.hill:"],[["5","6","7"],["6","7"]]),
            ("Food",["food_spawn_start:","food_spawn_inner:","minFood:"],
             [["5.1 1 5"],["3 1.1 5","3 4.1 5"]]),
            ("Prod",["prod_spawn_start:","prod_spawn_inner:"],
             [["4.65 1","6.15 1"],["3 2.15","3 3.15","3 4.15"]]),
        ):
            label="civAdd"+phase+"TeamPVP"
            calls=[r[1:] for r in records if r[0]==label]
            wanted: list[list[str]]=[]
            for leader,checks in zip(("LEADER_MENELIK","LEADER_HAMMURABI"),expected,strict=True):
                for values in checks:
                    wanted.append(["start","sPlayerLeaderName:",leader])
                    wanted.extend([key,value] for key,value in zip(keys,values.split(),strict=True))
            self.assertEqual(calls,wanted)
        with (folder/"Player_Stats.csv").open(encoding="utf-8-sig",newline="") as stream:
            rows=csv.DictReader(stream,skipinitialspace=True)
            capitals=[(r["Player"],r["Num Cities"],r["Population"],r["Food"],r["Production"])
                      for r in rows if r["Game Turn"]=="2" and r["Player"] in
                      ("CIVILIZATION_ETHIOPIA","CIVILIZATION_BABYLON_STK")]
        self.assertEqual(capitals,[("CIVILIZATION_ETHIOPIA","1","1","4","5"),
                                   ("CIVILIZATION_BABYLON_STK","1","1","4","5")])


@unittest.skipUnless((RUN/"auto/AutoSave_0001.Civ6Save").is_file(),"requires local map capture")
class MapCapture(unittest.TestCase):
    def test_should_confirm_combat_but_leave_upgrade_pending(self) -> None:
        folder=RUN.parents[1]/"local-36a/long"
        if not (folder/"Lua.log").is_file():
            self.skipTest("requires local turn 33 capture")
        result=summarize(folder)
        self.assertEqual((result["rounds"],result["hands"],result["confirmed"]),(32,64,507))
        self.assertEqual(result["pending"],["upgrade","786440,UNIT_SLINGER,UNIT_ARCHER"])
        self.assertEqual(result["stop"],["1875","33","0","refuse","mismatch"])
        self.assertFalse(result["training_eligible"])
        rows=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        index=rows.index("PairTrial: MeleeCheck|32|0|131073|720901|67|37|17|-1|4610|15|61|15|61|ok")
        self.assertIn("death recorded: victim=1/720901",rows[index+3])
        self.assertIn("PAIR5|1740|32|0|observed|melee|131073,28,24,28,23",rows[index+5])

    def test_should_ignore_mods_only_listed_in_earlier_menu(self) -> None:
        log=(RUN/"Modding.log").read_text(encoding="utf8",errors="replace")
        _verify_modding(log)
        before,marker,listing=log.rpartition("Target Mods (in no particular order):")
        for uid in IDS.values():
            with self.subTest(uid=uid),self.assertRaisesRegex(ValueError,uid):
                _verify_modding(before+marker+listing.replace(uid,"0"*36,1))
        for bad in (log+log,log.replace("Map Script: DWPangaea.lua","Map Script: Pangaea.lua")):
            with self.assertRaisesRegex(ValueError,"map script"):
                _verify_modding(bad)

    def test_should_reject_missing_mod_even_with_valid_map_options(self) -> None:
        raw=(RUN/"auto/AutoSave_0001.Civ6Save").read_bytes()
        for key,uid in IDS.items():
            with self.subTest(mod=key),self.assertRaisesRegex(ValueError,key):
                _verify_save(raw.replace(uid.encode(),b"0"*len(uid)),True)

    def test_should_keep_repeated_trials_separate(self) -> None:
        for version,turn,orders,reason in ((33,24,245,"preview_preview"),(34,32,466,"preview_power")):
            folder=RUN.parents[1]/f"local-{version}a/long"
            with self.subTest(version=version):
                if not (folder/"Lua.log").is_file():
                    self.skipTest("requires local repeated trial")
                result=summarize(folder)
                self.assertEqual((len(result["saves"]),result["confirmed"]),(turn,orders))
                self.assertEqual(result["stop"][-1],reason)
                self.assertFalse(result["training_eligible"])

    def test_should_reject_consistent_but_wrong_options_in_both_copies(self) -> None:
        raw=(RUN/"auto/AutoSave_0001.Civ6Save").read_bytes()
        for key in ("AutoRemap","MPT_NO_IDLE_RESEARCH","CITY_STATE_COUNT"):
            modified=bytearray(raw)
            token=struct.pack("<I",_identifier(key))
            for index in (raw.index(token),raw.rindex(token)):
                modified[index+16]^=1
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,key):
                _verify_save(bytes(modified),True)

    def test_should_reject_wrong_generation_parameters_even_with_success_message(self) -> None:
        log=(RUN/"Lua.log").read_text(encoding="utf8",errors="replace")
        for key in ("Spawntype","Ridge","Strategic Resources","Resources"):
            rows=log.splitlines()
            index,=[i for i,line in enumerate(rows) if line.startswith("Map Script: Init: "+key+":")]
            rows[index]="Map Script: Init: "+key+": 3"
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,key):
                _verify_generation(rows)

    def test_should_verify_new_duel_without_counting_a_win(self) -> None:
        result=summarize(RUN)
        self.assertEqual((result["rounds"],result["hands"],result["confirmed"]),(22,45,227))
        self.assertFalse(result["training_eligible"])
        self.assertEqual(result["stop"],["931","23","1","refuse","preview_preview"])

    def test_should_require_both_settings_and_reject_original_map(self) -> None:
        raw=(RUN/"auto/AutoSave_0001.Civ6Save").read_bytes()
        _verify_save(raw,True)
        for key in ("start","SpawnRecalculation","GAME_REALISM","BBSStratRes","MAP_SCRIPT","MapName"):
            i=raw.index(struct.pack("<I",_identifier(key)))+16
            with self.subTest(key=key),self.assertRaises(ValueError):
                _verify_save(raw[:i]+bytes([raw[i]^1])+raw[i+1:],True)
        if OLD.is_dir():
            with self.assertRaisesRegex(ValueError,"MAP_SCRIPT"):
                _verify_save((OLD/"auto/AutoSave_0001.Civ6Save").read_bytes(),True)

    @unittest.skipUnless((RUN/"Lua.log").is_file(),"requires generation log")
    def test_should_require_both_players_and_no_fallback(self) -> None:
        log=(RUN/"Lua.log").read_text(encoding="utf8",errors="replace")
        _verify_generation(log.splitlines())
        for bad in (log+log,log.replace("Player\t2\t","Player\t1\t"),
                    log.replace("Production Balancing - Completed","missing"),
                    log.replace("381629","381620"),
                    log+"\nMap Script: BBS_AssignStartingPlots: To Many Attempts Failed - Go to Firaxis Placement"):
            with self.assertRaises(ValueError):
                _verify_generation(bad.splitlines())
