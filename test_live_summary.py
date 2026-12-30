"""用本机中断样本检验存档与回执边界，缺少私有文件时跳过。"""
from pathlib import Path
from collections import Counter
import csv
import struct
import tempfile
import unittest

from client.live_summary import summarize,verify_save
from header_probe import _identifier
from client.combat_table import rolls
from client import upgrade_pack

SAMPLE=Path(__file__).parent/"runs/local-26a/long3"
UPGRADE=SAMPLE.parents[1]/"local-37a/long"
RESELECT=SAMPLE.parents[1]/"local-38a/long"
HORSE=SAMPLE.parents[1]/"local-39a/long"
SETTLER=SAMPLE.parents[1]/"local-41a/long"
REVIEW=SAMPLE.parents[1]/"local-43a/long"
RALLY=SAMPLE.parents[1]/"local-44a/long"
NO_RETURN=SAMPLE.parents[1]/"local-45a/long"
BOOST=SAMPLE.parents[1]/"local-46a/long"
CONTINUE=SAMPLE.parents[1]/"local-47a/long"
BORDER=SAMPLE.parents[1]/"local-49a/long"


@unittest.skipUnless((BORDER/"CombatLog.csv").is_file(),"requires live border trial")
class BorderCapture(unittest.TestCase):
    def test_should_stop_at_last_native_turn_when_next_hand_never_started(self) -> None:
        report=summarize(BORDER)
        self.assertEqual(report["stop"],["6404","62","0","refuse","timeout"])
        self.assertEqual((report["hands"],report["confirmed"],len(report["saves"])),(122,1873,61))
        self.assertIsNone(report["pending"])
        self.assertFalse(report["training_eligible"])

    def test_should_require_native_handoff_evidence_for_a_shorter_archive(self) -> None:
        log=(BORDER/"Lua.log").read_text(encoding="utf8",errors="replace")
        head,marker,tail=log.rpartition("PlayerChange: BuildTurnControls: CurrentGameTurn=61")
        self.assertTrue(marker)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for name in ("PairTrial.lua","Modding.log"):
                (folder/name).write_bytes((BORDER/name).read_bytes())
            for change in ("",marker+"\n"+marker,marker[:-2]+"60"):
                with self.subTest(change=change),self.assertRaisesRegex(ValueError,"handoff"):
                    (folder/"Lua.log").write_text(head+change+tail,encoding="utf8")
                    summarize(folder)
            (folder/"Lua.log").write_text(log,encoding="utf8")
            (folder/"auto").mkdir()
            with self.assertRaisesRegex(FileNotFoundError,"AutoSave_0001"):
                summarize(folder)
            (folder/"auto/AutoSave_0062.Civ6Save").touch()
            with self.assertRaisesRegex(ValueError,"conflicting handoff"):
                summarize(folder)

    def test_should_match_slinger_route_and_capital_recovery_to_combat_records(self) -> None:
        lines=(BORDER/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[r.split("PAIR5|")[1].split("|") for r in lines if "PAIR5|" in r]
        self.assertIn(["1","1","observed","found","65536,26,21,26,21"],[r[1:] for r in rows])
        route=[(r[1],r[5]) for r in rows if r[2:5]==["0","observed","move"]
               and 23<=int(r[1])<=26 and r[5].startswith("196608,")]
        self.assertEqual(route,[("23","196608,24,19,25,19"),("23","196608,25,19,25,18"),
                                ("24","196608,25,18,26,18"),("25","196608,26,18,26,19"),
                                ("26","196608,26,19,26,20")])
        self.assertEqual(next(r[1:3] for r in rows if r[3]=="advance"),["25","0"])
        shells=[(r[1],r[5],rows[i-3][3:7]) for i,r in enumerate(rows)
                if r[2:5]==["0","observed","shell"] and int(r[1])<=28]
        self.assertEqual(shells,[(t,"196608,26,20,26,21",["siege","65536","200","0"])
                                 for t in ("27","28")])
        with (BORDER/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
            hits=[(r[0],r[4],r[5],r[-1]) for r in csv.reader(stream,skipinitialspace=True)
                  if r[1:4]==["0","1","1:3"] and int(r[0])<=28]
        self.assertEqual(hits,[("27","196608:65536","UNIT_SLINGER","15"),
                               ("28","196608:65536","UNIT_SLINGER","11")])


@unittest.skipUnless((BOOST/"Game_Boosts.csv").is_file(),"requires T23 research stop")
class BoostCapture(unittest.TestCase):
    @unittest.skipUnless((CONTINUE/"CombatLog.csv").is_file(),"requires border and combat records")
    def test_should_distinguish_cross_turn_search_loops_from_same_hand_returns(self) -> None:
        report=summarize(CONTINUE)
        self.assertEqual((report["hands"],report["confirmed"],len(report["saves"])),(109,1721,55))
        self.assertEqual(report["stop"],["5804","55","1","refuse","ranged_bounds"])
        self.assertIsNone(report["pending"])
        lines=(CONTINUE/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[r.split("PAIR5|")[1].split("|") for r in lines if "PAIR5|" in r]
        self.assertFalse(any(r[3] in ("siege","advance") for r in rows))
        left: dict[tuple[str,str,str],set[tuple[str,str]]]={}
        search: list[tuple[str,str]]=[]
        for i,r in enumerate(rows):
            if r[3:5]!=["observed","move"] or rows[i-2][3] not in ("search","team","explore"):
                continue
            unit,x,y,a,b=r[5].split(",")
            previous=left.setdefault((r[1],r[2],unit),set())
            self.assertNotIn((a,b),previous)
            previous.add((x,y))
            if rows[i-2][3]=="search" and r[2]=="0" and unit=="196608" and 23<=int(r[1])<=31:
                search.append((a,b))
        self.assertEqual((len(search),len(set(search))),(18,3))
        with (CONTINUE/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
            combats=[r for r in csv.reader(stream,skipinitialspace=True) if r[1] in ("0","1")]
        shots=[r for r in rows if r[3] in ("shot","preview")]
        self.assertEqual(len(combats),30)
        for battle,action in zip(combats,shots,strict=True):
            self.assertEqual(battle[:2]+battle[4].split(":"),action[1:3]+action[4:6])

    @unittest.skipUnless((CONTINUE/"Game_GreatPeople.csv").is_file(),"requires local scientist capture")
    def test_should_match_recruitment_campus_and_activation_to_game_records(self) -> None:
        lines=(CONTINUE/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[r.split("PAIR5|")[1].split("|") for r in lines if "PAIR5|" in r]
        person="GREAT_PERSON_INDIVIDUAL_EUCLID"
        group="GREAT_PERSON_CLASS_SCIENTIST"
        self.assertEqual([r[1:3] for r in rows[2977:2985]],[["41","1"]]*8)
        self.assertEqual([r[3:] for r in rows[2977:2985]],[
            ["sent","recruit",person,group+",5,129,30,1,1"],["effect","1,5,129,41"],
            ["observed","recruit",person],
            ["sent","move","1835013,26,21,27,20","campus,129,27,20,1"],
            ["observed","move","1835013,26,21,27,20"],
            ["sent","activate",person,"1835013,27,20,5,129"],
            ["effect","1,1835013,5,129"],["observed","activate",person]])
        self.assertEqual(rows[815][1:],["22","1","observed","district","65536,DISTRICT_CAMPUS,27,20"])
        with (CONTINUE/"Game_GreatPeople.csv").open(encoding="utf-8-sig",newline="") as stream:
            grants=[r for r in csv.reader(stream,skipinitialspace=True) if r[0]=="41" and r[2]==person]
        self.assertEqual(grants,[["41","Granted to Player",person,group,"ERA_CLASSICAL","30","1","41"],
                                 ["41","Great Person Activated",person,group,"Era TBD","1"]])
        with (CONTINUE/"Game_Boosts.csv").open(encoding="utf-8-sig",newline="") as stream:
            self.assertIn(["41","1","TECH_EDUCATION","Unstarted"],list(csv.reader(stream,skipinitialspace=True)))

    @unittest.skipUnless((CONTINUE/"Lua.log").is_file(),"requires matched T23 resumption")
    def test_should_resume_bronze_working_and_accumulate_science_after_eureka(self) -> None:
        old=(BOOST/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        lines=(CONTINUE/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[r.split("PAIR5|")[1].split("|") for r in lines if "PAIR5|" in r]
        self.assertEqual(rows[1:899],[r.split("PAIR5|")[1].split("|") for r in old if "PAIR5|" in r][1:899])
        self.assertEqual(lines.count("PairTrial: FinishedTech|23|1|4|4|true|true"),2)
        self.assertEqual(rows[901],["902","23","1","observed","tech","TECH_BRONZE_WORKING"])
        self.assertEqual(rows[906],["907","23","1","end_requested"])
        self.assertEqual(rows[907],["908","24","0","start"])
        with (CONTINUE/"Game_Boosts.csv").open(encoding="utf-8-sig",newline="") as stream:
            self.assertIn(["23","1","TECH_ASTROLOGY","Completed"],list(csv.reader(stream,skipinitialspace=True)))
        for turn,value in (("23","0"),("24","4.1015625")):
            cities=[r for r in rows if r[1:4]==[turn,"1","snapshot"]]
            self.assertEqual(len(cities),3)
            for row in cities:
                self.assertEqual(row[6:9],["TECH_BRONZE_WORKING",value,"40"])

    def test_should_correlate_astrology_completion_and_request_for_tech(self) -> None:
        report=summarize(BOOST)
        self.assertEqual((report["hands"],report["confirmed"],len(report["saves"])),(45,217,23))
        self.assertEqual(report["stop"],["901","23","1","refuse","blocker"])
        self.assertIsNone(report["pending"])
        with (BOOST/"Game_Boosts.csv").open(encoding="utf-8-sig",newline="") as f:
            self.assertIn(["23","1","TECH_ASTROLOGY","Completed"],list(csv.reader(f,skipinitialspace=True)))
        lines=(BOOST/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertIn("PairTrial: PAIR5|882|23|1|research|TECH_ASTROLOGY|CIVIC_FOREIGN_TRADE|on",lines)
        self.assertIn("PairTrial: PAIR5|900|23|1|blocked|ENDTURN_BLOCKING_RESEARCH|-286188551",lines)


@unittest.skipUnless(all((p/"Lua.log").is_file() for p in (REVIEW,RALLY)),"requires local rally captures")
class RallyCapture(unittest.TestCase):
    @unittest.skipUnless((NO_RETURN/"Lua.log").is_file(),"requires recruitment stop")
    def test_should_pin_turn_56_to_live_candidate_check_before_recruitment(self) -> None:
        report=summarize(NO_RETURN)
        self.assertEqual((report["hands"],report["confirmed"],len(report["saves"])),(110,1712,56))
        self.assertEqual(report["stop"],["5814","56","0","refuse","recruit_changed"])
        self.assertIsNone(report["pending"])
        lines=(NO_RETURN/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertEqual([r for r in lines if "RecruitCheck|" in r],
                         ["PairTrial: RecruitCheck|56|0|first_claimant"])
        self.assertFalse(any("|sent|recruit|" in r for r in lines))
        with (NO_RETURN/"Game_GreatPeople.csv").open(encoding="utf-8-sig",newline="") as f:
            scientists=[r for r in csv.reader(f,skipinitialspace=True) if r[3]=="GREAT_PERSON_CLASS_SCIENTIST"]
        self.assertEqual(scientists,[["1","Added to Present Timeline","GREAT_PERSON_INDIVIDUAL_EUCLID",
                                      "GREAT_PERSON_CLASS_SCIENTIST","ERA_CLASSICAL","30","-1","-1"]])

    @unittest.skipUnless((NO_RETURN/"Lua.log").is_file(),"requires local no-return capture")
    def test_should_not_scout_back_into_a_departed_tile_during_one_hand(self) -> None:
        def read(folder: Path) -> list[list[str]]:
            lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
            return [r.split("PAIR5|")[1].split("|") for r in lines if "PAIR5|" in r]
        old,new=read(RALLY),read(NO_RETURN)
        self.assertEqual(old[1:2018],new[1:2018])
        self.assertEqual(old[2018][3:5],["explore","786435,12,18,11,17"])
        self.assertEqual(new[2018][3:5],["explore","786435,12,18,11,18"])
        self.assertEqual(new[2020][3:],["observed","move",new[2018][4]])
        for rows in (old,new):
            departed: dict[tuple[str,str,str],set[tuple[str,str]]]={}
            reversals=violations=checks=0
            previous: dict[tuple[str,str,str],tuple[str,...]]={}
            for i,row in enumerate(rows):
                if row[3:5]!=["observed","move"]:
                    continue
                tag=rows[i-2][3]
                unit,x,y,a,b=row[5].split(",")
                key=(row[1],row[2],unit)
                if tag=="advance":
                    departed.setdefault(key,set()).add((x,y))
                elif tag in ("explore","search","team") and key in departed:
                    checks+=1
                    violations+=int((a,b) in departed[key])
                    if previous[key]==("advance",a,b,x,y):
                        reversals+=1
                previous[key]=(tag,x,y,a,b)
            self.assertGreater(checks,0)
            if rows is old:
                self.assertEqual(reversals,73)
            else:
                self.assertEqual(violations,0)

    def test_should_compare_matching_turns_and_verify_capital_hits(self) -> None:
        report=summarize(RALLY)
        self.assertEqual((report["rounds"],report["hands"],report["confirmed"],len(report["saves"])),
                         (55,110,1858,56))
        self.assertEqual(report["stop"],["6274","56","0","refuse","recruit_changed"])
        self.assertIsNone(report["pending"])
        self.assertFalse(report["training_eligible"])
        def records(folder: Path) -> list[list[str]]:
            lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
            return [line.split("PAIR5|")[1].split("|") for line in lines if "PAIR5|" in line]
        old,new=records(REVIEW),records(RALLY)
        self.assertEqual(old[1:1600],new[1:1600])
        self.assertNotEqual(old[1600],new[1600])
        for run,counts in ((old,(3,1006,17,7,1)),(new,(671,282,42,9,3))):
            observed=Counter(run[i-2][3] if r[4]=="move" else r[4] for i,r in enumerate(run)
                             if 30<=int(r[1])<=50 and r[3]=="observed")
            self.assertEqual(tuple(observed[k] for k in ("advance","explore","ranged","melee","assault")),counts)
        with (RALLY/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
            hits=[r for r in csv.reader(stream,skipinitialspace=True) if r[3]=="1:3"]
        outcomes: list[tuple[int,int,str,int,int]]=[]
        attacks=[i for i,r in enumerate(new) if r[3]=="siege"]
        for i,hit in zip(attacks,hits,strict=True):
            request,receipt=new[i],new[i+3]
            self.assertEqual(receipt[3:5],["observed","assault"])
            self.assertEqual(request[1:3],receipt[1:3])
            self.assertEqual(hit[:2],receipt[1:3])
            self.assertEqual(hit[4],receipt[5].split(",")[0]+":"+request[4])
            outcomes.append((int(hit[0]),int(hit[1]),hit[5],int(request[5]),int(hit[-1])))
        self.assertEqual(outcomes,[(35,1,"UNIT_WARRIOR",200,18),(48,0,"UNIT_HORSEMAN",200,63),
                                   (49,0,"UNIT_HORSEMAN",157,50),(53,0,"UNIT_HEAVY_CHARIOT",187,33),
                                   (53,0,"UNIT_HORSEMAN",154,46)])


@unittest.skipUnless(all((p/"Lua.log").is_file() for p in (HORSE,SETTLER)),"requires paired settler captures")
class SettlerCapture(unittest.TestCase):
    def test_should_confirm_review_and_both_hands_before_turn_51(self) -> None:
        folder=SETTLER.parents[1]/"local-43a/long"
        if not (folder/"Lua.log").is_file():
            self.skipTest("requires local government capture")
        report=summarize(folder)
        self.assertEqual((report["rounds"],report["hands"],report["confirmed"]),(50,100,1538))
        self.assertEqual(report["stop"],["5223","51","0","refuse","preview_preview"])
        self.assertIsNone(report["pending"])
        lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        old=(SETTLER/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[r for r in lines if "PAIR5|" in r]
        self.assertEqual(rows[1:5042],[r for r in old if "PAIR5|" in r][1:5042])
        self.assertEqual([r for r in lines if "GovReview" in r],[
            "PairTrial: GovReview|50|0|1472003650|1|true|true|0|false|1|true",
            "PairTrial: GovReviewed|50|0|1"])
        self.assertEqual(rows[5046:5048],["PairTrial: PAIR5|5047|50|0|end_requested",
                                           "PairTrial: PAIR5|5048|50|1|start"])
        self.assertEqual(rows[5164],"PairTrial: PAIR5|5165|50|1|end_requested")
        self.assertIn("PairTrial: MeleeCheck|51|0|1310732|2097173|1|46|26|15|2946|19|45|19|47|preview",lines)

    def test_should_distinguish_scouting_from_marching_after_capital_attack(self) -> None:
        lines=(SETTLER/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[s.partition("PAIR5|")[2].split("|") for s in lines if "PAIR5|" in s]
        scouting=marching=revealed=0
        for i,row in enumerate(rows):
            if row[3:5]!=["observed","move"] or not 35<=int(row[1])<=49:
                continue
            plan,order=rows[i-2:i]
            self.assertEqual(plan[1:3],row[1:3])
            self.assertEqual(order[1:6],[*row[1:3],"sent","move",row[5]])
            if plan[3]=="advance":
                marching+=1
            else:
                self.assertEqual(plan[3:5],["explore",row[5]])
                scouting+=1
                if plan[5].split(",")[:3]==["0","0","0"]:
                    revealed+=1
        self.assertEqual((scouting,marching,revealed),(791,1,673))

    def test_should_preserve_government_reminder_after_both_receipts(self) -> None:
        result=summarize(SETTLER)
        self.assertEqual((result["rounds"],result["hands"],result["confirmed"]),(49,98,1483))
        self.assertEqual(len(result["saves"]),50)
        self.assertIsNone(result["pending"])
        self.assertEqual(result["stop"],["5044","50","0","refuse","blocker"])
        lines=(SETTLER/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[s.partition("PAIR5|")[2] for s in lines if "PAIR5|" in s]
        self.assertEqual(rows[4949],"4950|50|0|observed|government|GOVERNMENT_AUTOCRACY")
        self.assertEqual(rows[4951],"4952|50|0|observed|cards|GOVERNMENT_AUTOCRACY,POLICY_DISCIPLINE,"
                         "POLICY_AGOGE,POLICY_URBAN_PLANNING,POLICY_CARAVANSARIES")
        self.assertEqual(rows[-2],"5043|50|0|blocked|ENDTURN_BLOCKING_CONSIDER_GOVERNMENT_CHANGE|1472003650")

    def test_should_match_capital_attack_to_engine_damage_without_claiming_capture(self) -> None:
        lines=(SETTLER/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[s.partition("PAIR5|")[2] for s in lines if "PAIR5|" in s]
        self.assertIn("7|1|0|founded|65536|9|16",rows)
        self.assertEqual(rows[2183:2187],[
            "2184|35|1|siege|65536|200|0|21|3|42",
            "2185|35|1|sent|assault|131073,9,15,9,16|-",
            "2186|35|1|effect|defense,180,0",
            "2187|35|1|observed|assault|131073,9,15,9,16"])
        with (SETTLER/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
            attack,=[r for r in csv.reader(stream,skipinitialspace=True)
                     if r[:5]==["35","1","0","1:3","131073:65536"]]
        self.assertEqual(attack[5],"UNIT_WARRIOR")
        self.assertEqual(attack[-2:],["34","20"])

    def test_should_break_return_loop_and_found_at_same_site_on_turn_29(self) -> None:
        def events(folder: Path) -> list[str]:
            lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
            return [line.partition("PAIR5|")[2] for line in lines if "PAIR5|" in line]
        old,current=events(HORSE),events(SETTLER)
        self.assertEqual(old[1:1203],current[1:1203])
        self.assertTrue(old[1203].startswith("1204|27|0|sent|move|458755,7,13,8,14|site,"))
        self.assertEqual(current[1203:1205],["1204|27|0|sent|skip|458755,7,13,7,13|-",
                                             "1205|27|0|observed|skip|458755,7,13,7,13"])
        self.assertIn("1293|28|0|observed|move|458755,7,13,7,12",current)
        for rows,turn,steps in ((old,46,41),(current,29,8)):
            self.assertEqual(sum("|0|observed|move|458755," in r for r in rows),steps)
            self.assertEqual(sum(f"|{turn}|0|observed|settle|458755,7,12,7,12" in r for r in rows),1)
        self.assertIn("1404|29|0|snapshot|196610|1|TECH_THE_WHEEL|19.23046875|40|8.56640625|"
                      "CIVIC_EARLY_EMPIRE|33.71484375|35|6.72265625|UNIT_SLINGER|0|17|3",current)
        for path,cities,production in ((HORSE,"2","18"),(SETTLER,"3","21")):
            with (path/"Player_Stats.csv").open(encoding="utf-8-sig",newline="") as stream:
                row,=[r for r in csv.DictReader(stream,skipinitialspace=True)
                      if r["Game Turn"]=="30" and r["Player"]=="CIVILIZATION_ETHIOPIA"]
            self.assertEqual((row["Num Cities"],row["Production"]),(cities,production))


@unittest.skipUnless((UPGRADE/"Lua.log").is_file(),"requires local upgrade capture")
class UpgradeCapture(unittest.TestCase):
    def test_should_require_matching_event_ids_and_payment_for_all_three_upgrades(self) -> None:
        result=summarize(UPGRADE)
        self.assertEqual((result["hands"],result["confirmed"]),(65,546))
        self.assertIsNone(result["pending"])
        self.assertEqual(result["stop"],["1995","33","1","refuse","blocker"])
        lines=(UPGRADE/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        weights=upgrade_pack.embedded((UPGRADE/"PairTrial.lua").read_bytes())
        assert weights is not None
        for seat,old,new,x,y in ((0,786440,917514,8,17),(0,851977,983051,8,15),(1,1310725,1376271,26,21)):
            position,=[i for i,line in enumerate(lines) if f"|sent|upgrade|{old}," in line]
            key,budget=lines[position].split("|")[-2:]
            uid,receipt=upgrade_pack.audit(weights,key,budget)
            self.assertEqual(uid,old)
            _,target,gold,stock=receipt.split(",")
            self.assertEqual(lines[position+1:position+5],[
                f"PairTrial: UpgradeEvent|removed|{old}",
                f"PairTrial: UpgradeEvent|added|{new}|{x}|{y}",
                f"PairTrial: UpgradeEvent|upgraded|{new}|28",
                f"PairTrial: UpgradeCheck|33|{seat}|{old}|{x}|{y}|false|{new}|{target}|{x}|{y}|false|{gold}|{stock}|{new}|true"])
            self.assertTrue(lines[position+5].endswith("|effect|"+receipt))
            self.assertTrue(lines[position+6].endswith("|observed|upgrade|"+key))

    def test_should_match_damage_bins_to_actual_engine_combat_records(self) -> None:
        self._check_combat(UPGRADE,12)

    @unittest.skipUnless((RESELECT/"Lua.log").is_file(),"requires local turn 47 capture")
    def test_should_resume_civics_and_stop_before_unverified_melee(self) -> None:
        report=summarize(RESELECT)
        self.assertEqual((report["rounds"],report["hands"],report["confirmed"]),(46,92,1279))
        self.assertFalse(report["training_eligible"])
        self.assertIsNone(report["pending"])
        self.assertEqual(report["stop"],["4338","47","0","refuse","preview_bounds"])
        lines=(RESELECT/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[s.split("PAIR5|")[1] for s in lines if "PAIR5|" in s]
        old=(UPGRADE/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertEqual(rows[1:1993],[s.split("PAIR5|")[1] for s in old if "PAIR5|" in s][1:1993])
        self.assertEqual(rows[1995],"1996|33|1|observed|civic|CIVIC_DRAMA_POETRY")
        self.assertEqual(rows[2054],"2055|34|1|research|TECH_HORSEBACK_RIDING|CIVIC_DRAMA_POETRY|on")
        upgrades=[s.split("UpgradeCheck|")[1].split("|") for s in lines if "UpgradeCheck|" in s]
        self.assertEqual(len(upgrades),7)
        self.assertEqual([(r[0],r[1],r[2]) for r in upgrades],
                         [(s[1],s[2],s[5].split(",")[0]) for s in map(lambda x:x.split("|"),rows)
                          if s[3:5]==["observed","upgrade"]])
        for r in upgrades:
            self.assertNotEqual(r[2],r[6])
            self.assertEqual(r[7:11],["UNIT_ARCHER",r[3],r[4],"false"])
            self.assertEqual(r[13:],[r[6],"true"])
        self.assertIn("PairTrial: MeleeBounds|47|0|1376268|393218|100|100|39|13|11|83",lines)
        self._check_combat(RESELECT,17)

    @unittest.skipUnless((HORSE/"Lua.log").is_file(),"requires local horseman capture")
    def test_should_confirm_horseman_and_leave_counterattack_unissued(self) -> None:
        report=summarize(HORSE)
        self.assertEqual((report["hands"],report["confirmed"]),(93,1291))
        self.assertIsNone(report["pending"])
        self.assertEqual(report["stop"],["4382","47","1","refuse","preview_preview"])
        lines=(HORSE/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertIn("PairTrial: MeleeCheck|47|0|1376268|393218|100|100|39|13|6656|11|83|11|83|ok",lines)
        self.assertIn("PairTrial: MeleeCheck|47|1|393218|1376268|28|87|3|41|-9702|100|7|131|7|preview",lines)
        self.assertIn("PairTrial: PAIR5|4341|47|0|observed|melee|1376268,21,23,22,24",lines)
        self._check_combat(HORSE,18)

    def _check_combat(self,folder: Path,expected: int) -> None:
        lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        checks: dict[tuple[str,...],int]={}
        attacks: list[tuple[str,...]]=[]
        for line in lines:
            if "MeleeCheck|" in line:
                data=line.split("MeleeCheck|")[1].split("|")
                checks[tuple(data[:4])]=int(data[8])
            if "ShotCheck|" in line:
                data=line.split("ShotCheck|")[1].split("|")
                checks[tuple(data[1:5])]=int(data[-2])
            if "PAIR5|" in line:
                data=line.split("PAIR5|")[1].split("|")
                if data[3] in ("shot","preview"):
                    attacks.append(tuple(data[1:3]+data[4:6]))
        # This build collapses both object classes and both IDs into two CSV fields.
        with (folder/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
            reader=csv.reader(stream,skipinitialspace=True)
            next(reader)
            rows=list(reader)
        self.assertEqual(len(rows),expected)
        for key,row in zip(attacks,rows,strict=True):
            self.assertEqual(tuple(row[:2]+row[4].split(":")),key)
            self.assertEqual(row[3],"1:1")
            self.assertEqual(len(row),13)
            if key==("31","0","131073","720901"):
                self.assertEqual(row[7:11],["20","5","0","0"])
                delta=15*256
            else:
                delta=checks[key]
            hits,counters=rolls(delta),rolls(-delta)
            self.assertIn(int(row[-1]),hits)
            if row[5] in ("UNIT_SLINGER","UNIT_ARCHER"):
                self.assertEqual(int(row[-2]),0)
            else:
                self.assertIn(int(row[-2]),counters)


@unittest.skipUnless((SAMPLE/"Lua.log").is_file(),"requires local hotseat capture")
class LiveSummaryTests(unittest.TestCase):
    def test_should_count_acknowledged_orders_and_keep_refusal(self) -> None:
        report=summarize(SAMPLE)
        self.assertEqual((report["rounds"],report["hands"],report["confirmed"]),(19,38,156))
        self.assertEqual(report["stop"],["682","20","0","refuse","ranged_strength"])
        self.assertIsNone(report["pending"])
        self.assertFalse(report["training_eligible"])

    def test_should_reject_changed_timer_or_one_conflicting_seed(self) -> None:
        data=(SAMPLE/"auto/AutoSave_0001.Civ6Save").read_bytes()
        verify_save(data)
        key=data.index(struct.pack("<I",_identifier("RANDOM_SEED")))+16
        for corrupted in (data.replace(b"MPT_TIMER_MODE_OFF",b"MPT_TIMER_MODE_BAD"),
                          data[:key]+bytes([data[key]^1])+data[key+1:]):
            with self.assertRaises(ValueError):
                verify_save(corrupted)

    def test_should_reject_mismatched_feedback_and_mixed_runs(self) -> None:
        log=(SAMPLE/"Lua.log").read_text(encoding="utf8",errors="replace")
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)
            (dest/"PairTrial.lua").write_bytes((SAMPLE/"PairTrial.lua").read_bytes())
            for broken in (log.replace("|observed|found|","|observed|move|",1),log+log,
                           "SIMULATED_API_ONLY\n"+log,log.replace("PAIR5|12|","PAIR5|13|",1)):
                (dest/"Lua.log").write_text(broken,encoding="utf8")
                with self.assertRaises(ValueError):
                    summarize(dest)
