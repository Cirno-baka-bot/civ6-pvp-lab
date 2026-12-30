"""长局交接、终局与记录来源，全部使用模拟游戏接口。"""
import hashlib
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import unittest
import zipfile

from client.check_duo import inspect, inspect_long
from client.duo_pack import _scripts
from test_strategy_guest import installed_filter
from test_volley_guest import _run_extra
from client.launch_sources import launch_sources
from test_governor import governor_probe
from client.check_governor import verify_order
from governor_fit import examples


def upgrade_probe(path: Path,nodes: list[str],edges: list[str],game: Path | None=None) -> str:
    from client.train_upgrade import PANEL,RESOURCE,FILES
    from test_duel import callbacks
    native=""
    if game:
        native=callbacks(game/PANEL,["OnUnitActionClicked"],FILES[PANEL])+"\n--BUTTON--\n"+callbacks(
            game/RESOURCE,["AddUpgradeResourceCost"],FILES[RESOURCE])
    with zipfile.ZipFile(path) as z:
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "upgrade","test_campaign.lua",native)


def veteran_probe(path: Path,nodes: list[str],edges: list[str],game: Path | None=None) -> str:
    from client.train_veteran import PROMOTION,POPUP_SHA
    from test_duel import callbacks
    native=callbacks(game/PROMOTION,["OnPromoteUnit"],POPUP_SHA) if game else ""
    with zipfile.ZipFile(path) as z:
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "veteran","test_campaign.lua",native)


def settler_probe(path: Path,nodes: list[str],edges: list[str],*,feature: str="") -> str:
    with zipfile.ZipFile(path) as z:
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "settler","test_campaign.lua",feature)


def clash_probe(path: Path,nodes: list[str],edges: list[str],*,partial: bool=False) -> str:
    with zipfile.ZipFile(path) as z:
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "clash","test_campaign.lua","partial" if partial else "")


def people_probe(path: Path,nodes: list[str],edges: list[str],game: Path | None=None,*,check_reason: bool=False) -> str:
    nodes=sorted(set(nodes)|{"TECH_WRITING","TECH_CURRENCY"})
    callbacks: list[str]=[]
    if game:
        ui=game/"Base/Assets/UI"
        mpt=game.parent.parent/"workshop/content/289070/3804214074/InGame"
        for file,digest,name in [
                (ui/"Popups/GreatPeoplePopup.lua","43f0816d7f8b3419ceb87e4021e8e507cd1e450e32583436d3b0ea8362e574c6","OnRecruitButtonClick"),
                (mpt/"BetterGreatPeople/GreatPeoplePopup.lua","d3baee23d11bd3448271dfb45c42f7419b8f00c7eeaa053169b9cb07e14845ff","OnRecruitButtonClick"),
                (mpt/"NewHotKeys/AutoRecruit_GreatPerson_HotKey.lua","05232098041d110a45860a0d6ff3318f675863e79800c569db719be76ea00933","OnRecruitButtonClick"),
                (ui/"Panels/UnitPanel.lua","6d029bfa8f7119c18ee88956ef775f7d05a57aae9d2ffe3be60c256c7a8d5b6e","OnUnitActionClicked")]:
            raw=file.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest:
                raise ValueError("recruitment UI changed")
            source=raw.decode("utf-8-sig").replace("\r\n","\n")
            block,=re.findall(r"^(?:local )?(function "+name+r"\(.*?^end)[ \t]*$",source,re.M|re.S)
            callbacks.append(re.sub(r"[ \t]*:[ \t]*(?:table|number)\b","",block))
    with zipfile.ZipFile(path) as z:
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "people","test_campaign.lua",("--CHECK_RECRUIT--\n" if check_reason else "")+
                          "\n--NEXT--\n".join(callbacks))


def study_probe(path: Path,nodes: list[str],edges: list[str]) -> str:
    nodes=sorted(set(nodes)|{"TECH_WRITING","TECH_CURRENCY"})
    with zipfile.ZipFile(path) as z:
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "study","test_campaign.lua")


def counsel_probe(path: Path,nodes: list[str],edges: list[str],game: Path | None=None) -> str:
    callbacks: list[str]=[]
    if game:
        mpt=game.parent.parent/"workshop/content/289070/3804214074/InGame/BetterCityStates/CityStates_MPT.lua"
        for file,digest,callback in [
                (game/"Base/Assets/UI/PartialScreens/CityStates.lua",
                 "e56c37f20ac2446f42dfe00dab5564b9989d2a76915ff99c343f31269faddb0a","OnConfirmPlacement"),
                (mpt,"20dc6c58e9cbc9b4a37ee87d8478f2deac29f8a4da0b5ce6cf3e0ace94027362","OnConfirmPlacement"),
                (game/"DLC/Expansion2/UI/Additions/DedicationPopup.lua",
                 "487e2d0e1ce20f5b17aeca3f6b3f7001c57f181e46c957e4f0ff2690ffb2543a","OnConfirm")]:
            raw=file.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest:
                raise ValueError("envoy or dedication UI changed")
            source=raw.decode("utf-8-sig").replace("\r\n","\n")
            block,=re.findall(r"^function "+callback+r"\(.*?^end[ \t]*$",source,re.M|re.S)
            callbacks.append(re.sub(r":(?:table|number)\b","",block))
    with zipfile.ZipFile(path) as z:
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "counsel","test_campaign.lua","\n--NEXT--\n".join(callbacks))


def government_probe(path: Path,nodes: list[str],edges: list[str],game: Path | None=None) -> str:
    functions: list[str]=[]
    if game:
        base=game/"Base/Assets/UI/Screens/GovernmentScreen.lua"
        mpt=game.parent.parent/"workshop/content/289070/3804214074/InGame/ExtendedPolicyCards/GovernmentScreen_MPT.lua"
        for file,digest in [(base,"6420eba96b686d36b75cabb5ae3320c281f1c565f5489f63a4ddc5e8b2c8f314"),
                            (mpt,"3da2d7e0b35da5dbef38f54e878c58a271a45cd56ae65640017c8c67e0a97ada")]:
            raw=file.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest:
                raise ValueError("government UI changed")
            source=raw.decode("utf-8-sig").replace("\r\n","\n")
            if source.count("pPlayerCulture:SetGovernmentChangeConsidered(true);")!=1:
                raise ValueError("government review callback mismatch")
            blocks=re.findall(r"^function (?:IsAbleToChangeGovernment|OnGovernmentSelected|OnAcceptGovernmentChange|OnConfirmPolicies)\(.*?^end[ \t]*$",source,re.M|re.S)
            if len(blocks)!=4:
                raise ValueError("government callback mismatch")
            functions.append(re.sub(r":(?:table|number|string)\b","","\n".join(blocks)))
    with zipfile.ZipFile(path) as z:
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "government","test_campaign.lua","\n--NEXT--\n".join(functions))


def idle_probe(path: Path,nodes: list[str],edges: list[str],game: Path | None=None) -> str:
    source=""
    if game:
        script=game.parent.parent/"workshop/content/289070/3804214074/InGame/NoIdleResearch/NoIdleResearch_Gameplay.lua"
        data=script.read_bytes()
        if hashlib.sha256(data).hexdigest()!="abe22c555f7563601f8f5edc514930a25705e52adfc1b77b40bf1fef98c8b837":
            raise ValueError("unexpected idle research script")
        source=re.sub(r" :(?:table|number)\b","",data.decode("utf-8-sig"))
    with zipfile.ZipFile(path) as z:
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "idle","test_campaign.lua",source)


def _native_checks(game: Path) -> str:
    """仅把已核对版本的脚本传到测试进程内存。"""
    base=game/"Base/Assets/UI/Choosers/PantheonChooser.lua"
    mod=game.parent.parent/"workshop/content/289070/3804214074/InGame/BetterPantheonChooser/PantheonChooser.lua"
    sources=[installed_filter(game)]
    for path,digest in [(base,"3aee2a93b819f29269da2bdfcac383cb533e43ed21033dbb1a2a90643d5cdf8a"),
                        (mod,"20c891766c70490e4cd353fafdea10c0b115e05aad795b1610af3014c38e9743")]:
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError("unexpected pantheon UI")
        script=data.decode("utf-8-sig").replace("\r\n","\n")
        functions=re.findall(r"^function (?:CanSelectBelief|ConfirmPantheon)\(.*?^end$",script,re.S|re.M)
        if len(functions)!=2:
            raise ValueError("unexpected chooser functions")
        sources.append("\n".join(functions).replace(":table","").replace(":number",""))
    popup=(game/"Base/Assets/UI/Popups/PlayerChange.lua").read_bytes()
    if hashlib.sha256(popup).hexdigest()!="55868b7342de4b549b1fb12db95f219fdae9788b236783c6f1fd509083d2e8df":
        raise ValueError("unexpected hotseat context")
    script=popup.decode("utf-8-sig").replace("\r\n","\n").replace(" :boolean","")
    return "\n--CHECK_CHOOSER--\n".join(sources)+"\n--CHECK_HANDOFF--\n"+script


def verify_archive(path: Path,nodes: list[str],edges: list[str],game: Path | None=None) -> list[str]:
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("archive checksum mismatch")
        body=z.read("PairTrial/PairTrial.lua").decode()
        sources=_native_checks(game) if game else ""
        if game and "local checkSession=(function()" in body:
            sources+="\n--CHECK_LAUNCH--\n"+launch_sources(game)
        result=_run_extra(body,
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "long","test_campaign.lua",sources)
    return result.split("#SESSION#")


@unittest.skipUnless(shutil.which("texlua"),"requires texlua")
class LongTrial(unittest.TestCase):
    def test_should_require_verified_active_mod_sources_for_long_trials(self) -> None:
        from client.session_rules import IDS,check_manifest,module
        with zipfile.ZipFile(self.edge) as archive:
            body=archive.read("PairTrial/PairTrial.lua").decode()
            self.assertEqual(body.count(module()),1)
        with TemporaryDirectory() as temp:
            path=Path(temp)/"rules.modinfo"
            uid=IDS["3475004450"]
            path.write_text(f'<Mod id="{uid.upper()}"/>',encoding="utf8")
            check_manifest(path,uid)
            with self.assertRaises(ValueError):
                check_manifest(path,IDS["3804214074"])
            path.write_text('<Wrong id="'+uid+'"/>',encoding="utf8")
            with self.assertRaises(ValueError):
                check_manifest(path,uid)

    @classmethod
    def setUpClass(cls) -> None:
        edges=sorted(["TECH_ARCHERY>TECH_ANIMAL_HUSBANDRY","TECH_BRONZE_WORKING>TECH_MINING",
                      "TECH_IRON_WORKING>TECH_BRONZE_WORKING","CIVIC_CRAFTSMANSHIP>CIVIC_CODE_OF_LAWS"])
        nodes=sorted({s for edge in edges for s in edge.split(">")}|{"TECH_POTTERY"})
        body,change=_scripts({},{},edges,841729,381629,150,list(range(24)),[0.0]*14+[1.0],
                             expansion=True,cards=[1.0]*7,builder=[-1]*6,districts=[1]*6,
                             campaign=[1]*5,joint=[1.0]*9,strategy=([1.0]*10,[]),long_game=True,
                             explore=[1,2,3,-1,-2,1])
        directory=TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.path=Path(directory.name)/"long.zip"
        with zipfile.ZipFile(cls.path,"x") as z:
            z.writestr("PairTrial/PairTrial.lua",body)
            z.writestr("PairTrial/PairTrialChange.lua",change)
        cls.full,cls.culture,cls.interrupted,cls.delayed=verify_archive(cls.path,nodes,edges)
        body,change=_scripts({},{},edges,841729,381629,150,list(range(24)),[0.0]*14+[1.0],
                             expansion=True,cards=[1.0]*7,builder=[-1]*6,districts=[1]*6,
                             campaign=[1]*5,joint=[1.0]*9,strategy=([1.0]*10,[]),long_game=True,
                             explore=[1,2,3,-1,-2,1],border=[1,2,3,-1,-2,1,2,3],team=[7,4,6,-2,-4,8],
                             governor=[1,3,4,2],contact=[14,-2,-14,-67,74,75,-36,1,-1,-40],duel=True,
                             formation=[40,0,-86,-54,84,81,-48,-5,-8,-13],veteran="0"*100+"1"*100,
                             upgrade=[20]*10+[35]*10)
        cls.edge=Path(directory.name)/"border.zip"
        with zipfile.ZipFile(cls.edge,"x") as z:
            z.writestr("PairTrial/PairTrial.lua",body)
            z.writestr("PairTrial/PairTrialChange.lua",change)
        cls.border=verify_archive(cls.edge,nodes,edges)[4]
        cls.idle=idle_probe(cls.edge,sorted(nodes+["TECH_SAILING","CIVIC_FOREIGN_TRADE"]),edges)
        cls.gov=government_probe(cls.edge,sorted(nodes+["CIVIC_EARLY_EMPIRE"]),edges)
        cls.titles=governor_probe(cls.edge,nodes,edges)
        cls.counsel=counsel_probe(cls.edge,nodes,edges)
        cls.study=study_probe(cls.edge,nodes,edges)
        cls.people=people_probe(cls.edge,nodes,edges,check_reason=True)
        cls.clash=clash_probe(cls.edge,nodes,edges)
        cls.partial=clash_probe(cls.edge,nodes,edges,partial=True)
        cls.land=settler_probe(cls.edge,nodes,edges)
        cls.forest=settler_probe(cls.edge,nodes,edges,feature="feature")
        cls.veteran=veteran_probe(cls.edge,nodes,edges)
        cls.upgrades=upgrade_probe(cls.edge,nodes,edges)

    def test_should_reprice_each_upgrade_and_keep_iron_for_production(self) -> None:
        audit=inspect_long(self.upgrades.splitlines(),self.edge)
        self.assertEqual(audit.requests["upgrade"],3)
        for key,bad in [("81,1,100,30,0","81,1,100,31,0"),
                        ("80,UNIT_SWORDSMAN,0,0","80,UNIT_SWORDSMAN,0,10"),
                        ("55,2,10,0/","55,2,10,1/")]:
            self.assertIn(key,self.upgrades)
            with self.assertRaises(ValueError):
                inspect_long(self.upgrades.replace(key,bad,1).splitlines(),self.edge)
        replay=self.upgrades.replace("|30,1,10,0/","|60,1,10,0/").replace(
            "82,UNIT_ARCHER,0,10","82,UNIT_ARCHER,30,10")
        self.assertIn("|60,1,10,0/",replay)
        with self.assertRaises(ValueError):
            inspect_long(replay.splitlines(),self.edge)

    def test_should_confirm_warrior_promotion_and_health_before_moving(self) -> None:
        audit=inspect_long(self.veteran.splitlines(),self.edge)
        self.assertEqual(audit.requests["veteran"],2)
        for key,bad in [("PROMOTION_BATTLECRY,85","PROMOTION_BATTLECRY,84"),
                        ("35,65,2","35,65,0"),("35,65,0","35,65,4")]:
            self.assertIn(key,self.veteran)
            with self.assertRaises(ValueError):
                inspect_long(self.veteran.replace(key,bad,1).splitlines(),self.edge)

    def test_should_found_on_visible_feature_when_mpt_allows_removal(self) -> None:
        audit=inspect_long(self.forest.splitlines(),self.edge)
        self.assertEqual((audit.requests["found"],audit.requests["settle"]),(2,3))
        self.assertEqual(self.forest,self.land)

    def test_should_verify_settler_lookahead_then_wait_for_foundation(self) -> None:
        result=inspect_long(self.land.splitlines(),self.edge)
        self.assertEqual(result.requests["settle"],3)
        self.assertEqual(self.land.count("|site,"),6)
        for seat,x in enumerate((0,8)):
            self.assertIn(f"|3|{seat}|sent|move|80,{x},1,{x+1},2|site,3/",self.land)
            self.assertIn(f"|4|{seat}|sent|settle|80,{x+1},4,{x+1},4|-",self.land)
        for old,new in [("site,3/","site,2/"),("80,0,1,1,2","80,0,1,0,2"),
                        ("site,3/0,2,2,2,3,0","site,3/0,2,2,3,4,0"),
                        ("site,3/0,2,2,2,3,0","site,3/0,2,2,2,3,1")]:
            with self.subTest(change=new):
                self.assertIn(old,self.land)
                with self.assertRaises(ValueError):
                    inspect_long(self.land.replace(old,new,1).splitlines(),self.edge)

    def test_should_verify_a_two_warrior_order_and_rescore_after_the_first_hit(self) -> None:
        self.assertEqual(inspect_long(self.partial.splitlines(),self.edge).requests["melee"],4)
        for score,wrong in (("-29460","11150"),("-34880","-368")):
            self.assertEqual(self.partial.count("|clash|"+score+"|"),2)
            with self.assertRaises(ValueError):
                inspect_long(self.partial.replace("|clash|"+score+"|","|clash|"+wrong+"|",1).splitlines(),self.edge)
        audit=inspect_long(self.clash.splitlines(),self.edge)
        self.assertEqual(audit.requests["melee"],4)
        for seat in (0,1):
            self.assertIn(f"|11|{seat}|sent|melee|52,21,10,20,11|-",self.clash)
            self.assertIn(f"|11|{seat}|preview|51|92|2002|2002|2505375744|0",self.clash)
        for old,new in [("51,91,63,80,-2","51,91,63,80,-1"),("52,92,66,59,1","52,92,66,58,1"),
                        ("2505375744","2505375743"),("52,21,10,20,11","52,21,10,20,9"),
                        ("51,92,63,33","51,92,63,35"),("effect|damage","effect|advanced"),
                        ("51,91,63,80,-2,2001,20,10,20,9","51,91,63,80,-2,2001,20,10,20,11")]:
            with self.subTest(change=new):
                self.assertIn(old,self.clash)
                with self.assertRaises(ValueError):
                    inspect_long(self.clash.replace(old,new,1).splitlines(),self.edge)
        with self.assertRaises(ValueError):
            inspect_long(self.clash.replace("10,20,9","10,20,11").splitlines(),self.edge)

    def test_should_confirm_local_recruits_and_match_activation_events(self) -> None:
        result=inspect_long(self.people.splitlines(),self.edge)
        self.assertEqual((result.requests["recruit"],result.requests["activate"]),(2,2))
        self.assertEqual(self.people.count("|campus,"),6)
        self.assertIn("11,BUILDING_LIBRARY|study,768,12800,4,512,17,12",self.people)
        self.assertIn("12,BUILDING_LIBRARY|study,1536,12800,4,768,9,7",self.people)
        for before,after in [("SCIENTIST,0,0,60,1,1","SCIENTIST,0,0,60,2,1"),
                             ("SCIENTIST,0,0,60","SCIENTIST,0,0,-1"),
                             ("SCIENTIST,0,1,60","SCIENTIST,0,0,60"),
                             ("SCIENTIST,0,1,60","SCIENTIST,1,1,60"),
                             ("effect|0,0,0,2","effect|1,0,0,2"),
                             ("effect|0,0,0,2","effect|0,0,0,1"),
                             ("effect|0,80,0,0","effect|0,80,0,1"),
                             ("effect|1,81,0,1","effect|0,81,0,1"),
                             ("80,4,90,0,0","80,4,90,0,1"),
                             ("80,4,90,0,0","80,3,90,0,0"),
                             ("80,2,91,3,91","80,2,92,3,91"),
                             ("campus,0,4,90,3","campus,1,4,90,3"),
                             ("campus,0,4,90,1","campus,0,5,90,1"),
                             ("campus,0,4,90,2","campus,0,4,90,1"),
                             ("1536,12800,4,768,9,7","1536,12800,4,512,9,8"),
                             ("768,12800,4,512,17,12","768,12800,4,768,17,11"),
                             ("INDIVIDUAL_HYPATIA","INDIVIDUAL_EUCLID"),
                             ("CLASS_SCIENTIST","CLASS_GENERAL")]:
            with self.subTest(change=after):
                self.assertIn(before,self.people)
                with self.assertRaises(ValueError):
                    inspect_long(self.people.replace(before,after).splitlines(),self.edge)

    def test_should_leave_interrupted_great_person_commands_unconfirmed(self) -> None:
        lines=self.people.splitlines()
        for kind in ("recruit","activate"):
            i=next(i for i,line in enumerate(lines) if "|sent|"+kind+"|" in line)
            ending="|".join(lines[i+1].split("|")[:4])+"|terminal|1|VICTORY_TECHNOLOGY|"+kind
            result=inspect_long(lines[:i+1]+[ending],self.edge)
            self.assertEqual(result.unconfirmed,kind)
            self.assertNotIn(kind,result.requests)

    def test_should_confirm_only_the_selected_research_buildings(self) -> None:
        audit=inspect_long(self.study.splitlines(),self.edge)
        self.assertEqual((audit.seat_snapshots,audit.total_observed),(8,28))
        for key,forecast in [("11,BUILDING_LIBRARY","768,12800,4,512,17,12"),
                             ("12,BUILDING_MONUMENT","512,5120,3,512,10,7")]:
            self.assertIn("|sent|build|"+key+"|study,"+forecast,self.study)
            self.assertIn("|observed|build|"+key,self.study)

    def test_should_reject_misreported_yield_and_queue_changes(self) -> None:
        plan="768,12800,4,512,17,12"
        for old,new in [(plan,"768,12800,4,512,17,11"),(plan,plan+",1,512"),
                        (plan,"768,12800,4,256,17,14"),(plan,"768,-12800,4,512,17,12"),
                        (plan,"768,12800,4,512,17"),("BUILDING_LIBRARY","BUILDING_MONUMENT"),
                        ("BUILDING_LIBRARY|study","UNIT_ARCHER|study")]:
            with self.subTest(change=new),self.assertRaises(ValueError):
                inspect_long(self.study.replace(old,new,1).splitlines(),self.edge)

    def test_should_verify_token_balance_and_dedications_for_each_seat(self) -> None:
        audit=inspect_long(self.counsel.splitlines(),self.edge)
        self.assertEqual(audit.requests["envoy"],4)
        self.assertEqual(audit.requests["dedicate"],4)
        for old,new in [("envoy|7|","envoy|1|"),("effect|1,2","effect|0,2"),
                        ("effect|0,3","effect|0,2"),("7|1,2,1,1","7|1,1,1,1"),
                        ("7|1,2,1,1","7|2,2,1,1"),("1,2,3,1,3","2,2,3,1,3"),
                        ("1,2,3,1,3","1,2,3,2,3"),("1,2,3,1,3","1,2,2,1,3"),
                        ("COMMEMORATION_INFRASTRUCTURE","COMMEMORATION_CULTURAL"),
                        ("1,1,1,2,4","1,1,2,2,4")]:
            with self.subTest(change=new):
                self.assertIn(old,self.counsel)
                with self.assertRaises(ValueError):
                    inspect_long(self.counsel.replace(old,new).splitlines(),self.edge)

    def test_should_not_count_an_interrupted_envoy_or_dedication(self) -> None:
        lines=self.counsel.splitlines()
        for kind in ("envoy","dedicate"):
            i=next(i for i,line in enumerate(lines) if "|sent|"+kind+"|" in line)
            ending="|".join(lines[i+1].split("|")[:4])+"|terminal|1|VICTORY_TECHNOLOGY|"+kind
            audit=inspect_long(lines[:i+1]+[ending],self.edge)
            self.assertEqual(audit.unconfirmed,kind)
            self.assertNotIn(kind,audit.requests)

    def test_should_keep_title_orders_and_target_cities_local(self) -> None:
        audit=inspect_long(self.titles.splitlines(),self.edge)
        for kind in ("appoint","assign","promote"):
            self.assertEqual(audit.requests[kind],2)
        for seat,role in enumerate(("RESEARCHER","CONNOISSEUR")):
            self.assertIn(f"|2|{seat}|observed|promote|GOVERNOR_THE_EDUCATOR,GOVERNOR_PROMOTION_EDUCATOR_"+role,
                          self.titles)
        for old,new in [("EDUCATOR,11","EDUCATOR,12"),("EDUCATOR|0,1","EDUCATOR|1,1"),
                        ("EDUCATOR,12|1,1","EDUCATOR,12|0,1"),("RESEARCHER|1,2","RESEARCHER|1,1"),
                        ("RESEARCHER|1,2,5","RESEARCHER|1,2,21"),(",140,140",",141,140")]:
            with self.subTest(change=new):
                self.assertIn(old,self.titles)
                with self.assertRaises(ValueError):
                    inspect_long(self.titles.replace(old,new).splitlines(),self.edge)

    def test_should_count_only_confirmed_promotions(self) -> None:
        lines=self.titles.splitlines()
        idx=next(i for i,s in enumerate(lines) if "|sent|promote|" in s)
        ending=lines[idx+1].split("|observed|")[0]+"|terminal|1|VICTORY_TECHNOLOGY|promote"
        audit=inspect_long(lines[:idx+1]+[ending],self.edge)
        self.assertEqual(audit.unconfirmed,"promote")
        self.assertNotIn("promote",audit.requests)

    def test_should_run_only_matching_governor_order_from_archive(self) -> None:
        sample=examples(485,128,[[50,100],[35,90]],[8,6])
        self.assertEqual(verify_order(self.edge,[1,3,4,2],sample)["checked"],128)
        with self.assertRaises(ValueError):
            verify_order(self.edge,[1,4,3,2],sample)
        with self.assertRaises(ValueError):
            verify_order(self.path,[1,3,4,2],sample)

    def test_should_change_government_before_refilling_new_slots(self) -> None:
        result=inspect_long(self.gov.splitlines(),self.edge)
        self.assertEqual((result.requests["government"],result.requests["cards"]),(2,2))
        for seat,key in enumerate(("GOVERNMENT_AUTOCRACY","GOVERNMENT_OLIGARCHY")):
            prefix=f"|2|{seat}|"
            events=[prefix+item+key for item in ("sent|government|","observed|government|",
                                                  "sent|cards|","observed|cards|","deck|")]
            indices=[self.gov.index(s) for s in events]
            self.assertEqual(indices,sorted(indices))

    def test_should_reject_inconsistent_government_action(self) -> None:
        for old,new in [("CHIEFDOM,0,1,1,2","CHIEFDOM,0,0,1,2"),("CHIEFDOM,0,1,1,2","CHIEFDOM,0,1,2,2"),
                        ("CHIEFDOM,0,1,2,2","AUTOCRACY,1,2,2,2"),
                        ("observed|government|GOVERNMENT_AUTOCRACY","observed|government|GOVERNMENT_OLIGARCHY"),
                        ("GOVERNMENT_OLIGARCHY,POLICY","GOVERNMENT_AUTOCRACY,POLICY")]:
            with self.subTest(change=new):
                self.assertIn(old,self.gov)
                with self.assertRaises(ValueError):
                    inspect_long(self.gov.replace(old,new).splitlines(),self.edge)

    def test_should_not_count_interrupted_government_request(self) -> None:
        lines=self.gov.splitlines()
        index=next(i for i,row in enumerate(lines) if "|sent|government|" in row)
        ending=lines[index+1].split("|observed|")[0]+"|terminal|1|VICTORY_TECHNOLOGY|government"
        audit=inspect_long(lines[:index+1]+[ending],self.edge)
        self.assertEqual(audit.unconfirmed,"government")
        self.assertNotIn("government",audit.requests)

    def test_should_review_only_new_idle_choices_with_matching_feedback(self) -> None:
        audit=inspect_long(self.idle.splitlines(),self.edge)
        self.assertIn("|2|0|observed|tech|TECH_ARCHERY",self.idle)
        self.assertIn("|2|0|observed|civic|CIVIC_CRAFTSMANSHIP",self.idle)
        self.assertEqual((audit.requests["tech"],audit.requests["civic"]),(4,3))
        for old,new in [("|on\n","|off\n"),("|research|TECH_SAILING","|research|TECH_ANIMAL_HUSBANDRY"),
                        ("|research|TECH_SAILING","|research|TECH_ARCHERY"),
                        ("|observed|civic|CIVIC_CRAFTSMANSHIP","|observed|civic|CIVIC_FOREIGN_TRADE"),
                        ("|snapshot|11|1|TECH_ARCHERY","|snapshot|11|1|TECH_SAILING")]:
            with self.subTest(change=new):
                self.assertIn(old,self.idle)
                with self.assertRaises(ValueError):
                    inspect_long(self.idle.replace(old,new).splitlines(),self.edge)

    def test_should_follow_confirmed_war_with_search_then_switch_to_siege(self) -> None:
        result=inspect_long(self.border.splitlines(),self.edge)
        events=["|contact|","|sent|declare|1,6,0|border","|effect|war","|observed|declare|",
                "|search|","|sent|move|42,5,0,6,0","|advance|","|siege|","|observed|keep|"]
        indices=[self.border.index(s) for s in events]
        self.assertEqual(indices,sorted(indices))
        self.assertEqual(result.requests["declare"],1)
        self.assertEqual(result.requests["keep"],2)
        self.assertEqual(result.retained_capitals,[(12,0)])

    def test_should_use_pair_weights_only_for_two_scouts_without_a_border_objective(self) -> None:
        self.assertIn("|1|0|team|",self.border)
        self.assertIn("|11|0|search|",self.border)
        with self.assertRaises(ValueError):
            inspect_long(self.border.replace("|team|","|explore|").splitlines(),self.edge)
        with self.assertRaises(ValueError):
            inspect_long(self.delayed.replace("|explore|","|team|").splitlines(),self.path)

    def test_should_reject_wrong_border_or_unverified_search(self) -> None:
        for old,new in [("|contact|42|5|","|contact|42|2|"),("1,6,0","0,6,0"),
                        ("|border\n","|-\n"),("|search|","|explore|"),("|effect|war","|effect|peace")]:
            with self.subTest(old=old):
                self.assertIn(old,self.border)
                with self.assertRaises(ValueError):
                    inspect_long(self.border.replace(old,new).splitlines(),self.edge)
        with self.assertRaises(ValueError):
            inspect_long(self.border.splitlines(),self.path)

    def test_should_not_attribute_war_if_victory_interrupts_declaration(self) -> None:
        lines=self.border.splitlines()
        i=next(i for i,line in enumerate(lines) if "|sent|declare|" in line)
        end=lines[i+1].replace("|effect|war","|terminal|1|VICTORY_CULTURE|declare")
        audit=inspect_long(lines[:i+1]+[end],self.edge)
        self.assertEqual(audit.unconfirmed,"declare")
        self.assertNotIn("declare",audit.requests)

    def test_should_attack_only_after_contact_and_confirm_retention(self) -> None:
        audit=inspect_long(self.delayed.splitlines(),self.path)
        self.assertIn("|11|0|sent|declare|",self.delayed)
        self.assertEqual(audit.requests["keep"],2)
        self.assertEqual((audit.all_recorded_cities_held_by,audit.winning_seat),(0,0))

    def test_should_check_exploration_score_and_action(self) -> None:
        lines=self.delayed.splitlines()
        i=next(j for j,row in enumerate(lines) if "|explore|" in row)
        for index,invalid in [(-1,"999999"),(-2,"7,0,0,0,0,0"),(-3,"42,0,0,0,1")]:
            bad=lines.copy()
            fields=bad[i].split("|")
            fields[index]=invalid
            bad[i]="|".join(fields)
            with self.assertRaises(ValueError):
                inspect_long(bad,self.path)

    def test_should_keep_cutoff_separate_from_victory(self) -> None:
        cutoff=inspect_long(self.full.splitlines(),self.path)
        self.assertEqual((cutoff.rounds,cutoff.seat_snapshots,cutoff.winning_seat),(150,300,None))
        outcome=inspect_long(self.culture.splitlines(),self.path)
        self.assertEqual((outcome.rounds,outcome.winning_seat,outcome.victory),(12,1,"VICTORY_CULTURE"))
        pending=inspect_long(self.interrupted.splitlines(),self.path)
        self.assertEqual(pending.unconfirmed,"skip")
        self.assertEqual(pending.total_observed,self.interrupted.count("|observed|"))

    def test_should_count_no_unconfirmed_actions_when_the_game_ends(self) -> None:
        lines=self.delayed.splitlines()
        kinds: set[str]=set()
        for pos,line in enumerate(lines):
            if "|sent|" not in line:
                continue
            _,seq,turn,seat,_,kind,_,_=line.split("|")
            if int(turn)<2:
                continue
            with self.subTest(kind=kind,seq=seq):
                end=f"PAIR5|{int(seq)+1}|{turn}|{seat}|terminal|0|VICTORY_TECHNOLOGY|{kind}"
                audit=inspect_long(lines[:pos+1]+[end],self.path)
                self.assertEqual(audit.unconfirmed,kind)
                self.assertEqual(audit.total_observed,sum("|observed|" in row for row in lines[:pos]))
                self.assertIsNone(audit.all_recorded_cities_held_by)
                kinds.add(kind)
        self.assertTrue({"declare","keep","assault","shell","settle","build","tech","pantheon"}<=kinds)

    def test_should_reject_disabled_victory(self) -> None:
        with self.assertRaises(ValueError):
            inspect_long(self.culture.replace("VICTORY_CULTURE","VICTORY_RELIGIOUS").splitlines(),self.path)

    def test_should_validate_interrupted_attack_previews(self) -> None:
        lines=self.delayed.splitlines()
        start=next(i for i,line in enumerate(lines) if "|observed|declare|" in line)
        seq=int(lines[start].split("|")[1])
        for kind,preview in [("ranged","shot|42|91|48|0|0|1|2|support"),
                             ("melee","preview|42|91|6|6|4294967296|0")]:
            events=[preview,f"sent|{kind}|42,5,0,6,0|-",f"terminal|1|VICTORY_CULTURE|{kind}"]
            log=lines[:start+1]+[f"PAIR5|{seq+j}|11|0|{event}" for j,event in enumerate(events,1)]
            if kind=="ranged":
                log.insert(-3,f"ShotCheck|{seq+1}|11|0|42|91|48|100|20|20|0|0|0|30")
            self.assertEqual(inspect_long(log,self.path).unconfirmed,kind)
            log[-3]=log[-3].replace("|42|","|43|")
            with self.assertRaises(ValueError):
                inspect_long(log,self.path)

    def test_should_exclude_claimed_beliefs_and_respect_no_wait(self) -> None:
        for log,mode in [(self.full,"normal"),(self.culture,"no_wait")]:
            self.assertEqual(inspect_long(log.splitlines(),self.path).requests["pantheon"],2)
            self.assertIn("|7|0|sent|pantheon|BELIEF_DIVINE_SPARK|"+mode+",1,2",log)
            self.assertIn("|7|1|sent|pantheon|BELIEF_GOD_OF_THE_SEA|"+mode+",1,1",log)
            for old,new in [("BELIEF_GOD_OF_THE_SEA","BELIEF_DIVINE_SPARK"),(mode+",1,2",mode+",2,2")]:
                with self.assertRaises(ValueError):
                    inspect_long(log.replace(old,new).splitlines(),self.path)

    def test_should_reject_wrong_package_and_broken_sequence(self) -> None:
        with self.assertRaises(ValueError):
            inspect(self.culture.splitlines(),10)
        for old,new in [("|841729|","|841728|"),("|150|0\n","|149|0\n"),("|12|1|begin","|12|0|begin"),
                        ("|identity|CIVILIZATION_","|identity|LEADER_"),("|research|","|extra|"),
                        ("|VICTORY_CULTURE|-","|VICTORY_CULTURE|move")]:
            with self.subTest(old=old):
                self.assertIn(old,self.culture)
                with self.assertRaises(ValueError):
                    inspect_long(self.culture.replace(old,new,1).splitlines(),self.path)
        with self.assertRaises(ValueError):
            inspect_long(self.full.splitlines()[:-1],self.path)

    def test_should_keep_short_trial_bounds_and_require_all_controllers(self) -> None:
        for long_game,limit in [(False,11),(True,10),(True,151),(True,12)]:
            with self.assertRaises(ValueError):
                _scripts({},{},[],1,2,limit,[],None,long_game=long_game)
