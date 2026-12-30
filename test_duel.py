"""在隔离 Lua 进程中用安装版菜单函数和 Mod 规则核对双席建房。"""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import unittest
from xml.etree import ElementTree as ET

from client import duel_pack as duel
from client.launch_sources import launch_sources

GAME=Path(os.environ.get("CIV6_ROOT",r"D:\SteamLibrary\steamapps\common\Sid Meier's Civilization VI"))
ROOM="PairDuelStagingRoom.lua"
HOST="PairDuelHostGame.lua"


def callbacks(path: Path,names: list[str],digest: str) -> str:
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("unverified UI script")
    source=raw.decode("utf-8-sig").replace("\r\n","\n")
    blocks: list[str]=[]
    for name in names:
        block,=re.findall(r"^function "+re.escape(name)+r"\(.*?^end[ \t]*$",source,re.M|re.S)
        blocks.append(re.sub(r"\s*:\s*(?:number|string|table|boolean)\b","",block))
    return "\n".join(blocks)


def parameters(game: Path,folder: Path) -> str:
    """从热座对应的 XML 行构造菜单数据，选项域仅提供所需的值。"""
    base=ET.parse(game/"Base/Assets/Configuration/Data/SetupParameters.xml")
    xp=ET.parse(game/"DLC/Expansion2/Config/Expansion2_Config.xml")
    deal=ET.parse(folder/"Config_Deal.xml")
    peace=ET.parse(folder/"Config_MakePeace.xml")
    timer=ET.parse(folder.parent/"SmartTurnTimer/Config_SmartTimer.xml")
    board=ET.parse(folder.parents[2]/"3344571433/Configuration/Config.xml")
    size=board.find(".//Replace[@MapSizeType='MAPSIZE_DUEL']")
    assert size is not None and xp.find(".//Row[@RulesetType='RULESET_EXPANSION_2'][@VictoryDomain='Expansion2_Victories']") is not None
    attrs=("MinPlayers","MaxPlayers","DefaultPlayers","MinCityStates","MaxCityStates","DefaultCityStates")
    lines=["board={"+",".join(f"{k}={int(size.attrib[k])}" for k in attrs)+"}"]
    recommended=board.find("./Maps/Row[@Domain='Maps:Expansion2Maps'][@File='DWPangaea.lua']")
    assert recommended is not None
    defaults={r.attrib["ConfigurationId"]:int(r.attrib["DefaultValue"])
              for r in board.findall(".//Row[@Key2='DWPangaea.lua']")
              if r.get("ConfigurationId") in {"SpawnRecalculation","start","resources"}}
    lines.append("board.defaults={"+",".join(f"{k}={v}" for k,v in defaults.items())+"}")
    rows: list[dict[str,str]]=[]
    for tree in (base,deal,peace,timer):
        for node in tree.findall(".//Row[@ParameterId][@Domain][@ConfigurationId]"):
            key=node.attrib["ParameterId"]
            if node.get("SupportsHotSeat")=="0":
                continue
            if key in ("Map","MapSize","GameSpeeds","Ruleset","TurnTimerType","MapRandomSeed","GameRandomSeed",
                     "MPT_TIMER_MODE","TPT_NO_MAKE_PEACE","SETTINGS_DIPLOMATIC_DEAL") or key.startswith("TPT_NO_TRADING_"):
                rows.append(node.attrib)
    for v in xp.findall(".//Row[@Domain='Expansion2_Victories'][@VictoryType]"):
        key=v.attrib["VictoryType"]
        rows.append(dict(ParameterId=key,Domain="bool",ConfigurationId=key,ConfigurationGroup="Game"))
    if len(rows)!=24 or len({r["ParameterId"] for r in rows})!=24:
        raise ValueError("unexpected duel setup fields")
    realism=xp.find(".//Row[@ParameterId='Realism'][@Key2='RULESET_EXPANSION_2']")
    assert realism is not None
    rows.append(realism.attrib)
    start=board.find(".//Row[@Key2='DWPangaea.lua'][@ParameterId='StartPosition']")
    assert start is not None
    rows.append(start.attrib)
    for row in rows:
        key=row["ParameterId"]
        value=row.get("DefaultValue","")
        if key=="Map":
            value=recommended.attrib["File"]
        if key=="MPT_TIMER_MODE":
            value="MPT_TIMER_MODE_OFF"
            assert timer.find(f".//Row[@Domain='{row['Domain']}'][@Value='{value}']") is not None
        if key=="MapSize":
            value=size.attrib["MapSizeType"]
        if key=="Ruleset":
            value="RULESET_EXPANSION_2"
        if key in ("SETTINGS_DIPLOMATIC_DEAL","TPT_NO_MAKE_PEACE"):
            tree,value=(deal,"SETTINGS_DEAL_CUSTOM") if key=="SETTINGS_DIPLOMATIC_DEAL" else (peace,"NO_MAKE_PEACE")
            assert tree.find(f".//Row[@Domain='{row['Domain']}'][@Value='{value}']") is not None
        fields=("ParameterId","Domain","ConfigurationGroup","ConfigurationId","ValueNameConfigurationId",
                "ValueDomainConfigurationId")
        props=[k+"="+json.dumps(row[k]) for k in fields if k in row]
        props.append("Hash="+str(row.get("Hash")=="1").lower())
        raw=json.dumps(int(value) if key=="StartPosition" else value)
        lines.append("parameter({"+",".join(props)+"},"+raw+")")
    return "\n".join(lines)


def _menu_source(game: Path,files: dict[str,bytes]) -> str:
    duel.verify(game)
    folder=game.parent.parent/"workshop/content/289070/3804214074/InGame/DealRestriction"
    shared,_,ready=launch_sources(game).split("\n--ROOM--\n")
    host=game/"Base/Assets/UI/FrontEnd/Multiplayer/HostGame.lua"
    extra=callbacks(host,["OnRaiseHostGame","OnChangeMPLobbyMode","AreNoCityStatesInGame","AreAllCityStateSlotsUsed"],
                    "2b6c07e3ceebd07998b4912710d6417c1bdbeedafba6ad196de966b791b337a2")
    setup="Base/Assets/UI/Scripts/SetupParameters.lua"
    logic="Base/Assets/UI/FrontEnd/GameSetupLogic.lua"
    writes=callbacks(game/setup,["SetupParameters:"+k for k in ("SetParameterValue","Config_BeginWrite",
        "Config_EndWrite","Config_CanWriteParameter","Config_Write","Config_WriteParameterValues",
        "Config_WriteAuxParameterValues")],duel.SOURCES[setup])
    aux=callbacks(game/logic,["MapSize_ValueChanged","GameParameters_WriteAuxParameterValues"],duel.SOURCES[logic])
    trade=callbacks(folder/"MPT_TradeRules.lua",["MPT_ResolveTradeRules"],duel.TRADE)
    chunks=[shared,extra,writes,aux,ready,trade,parameters(game,folder),files[HOST].decode(),files[ROOM].decode()]
    return "\n--NEXT--\n".join(chunks)


def probe(game: Path,files: dict[str,bytes]) -> list[str]:
    result=subprocess.run(["texlua",str(duel.CLIENT/"test_duel.lua")],text=True,encoding="utf8",capture_output=True,
                          input=_menu_source(game,files),timeout=20)
    if result.returncode:
        raise AssertionError(result.stdout+result.stderr)
    return result.stdout.splitlines()


class Duel(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir(),"requires installed panels")
    def test_should_match_local_context_names_and_refuse_ambiguous_includes(self) -> None:
        from client.local_panels import _extend,local_panels
        files=local_panels(GAME)
        self.assertEqual(set(files),{"PairTrial.lua","PairTrial.xml","PairTrial.modinfo",
                                     "HostGame.lua","StagingRoom.lua","PlayerChange.lua"})
        manifest=ET.fromstring(files["PairTrial.modinfo"])
        for entry in manifest.findall(".//LuaReplace"):
            self.assertIn(entry.text,files)
        for src in ("", 'include("HostGame.lua")\n'*2):
            with self.assertRaises(ValueError):
                _extend(src,Path("HostGame.lua"))

    @unittest.skipUnless(GAME.is_dir() and shutil.which("texlua"),"requires installed panels")
    def test_should_convert_both_computer_slots_in_fresh_hotseat(self) -> None:
        files=duel.scripts(duel.GAME_SEED,duel.MAP_SEED)
        result=subprocess.run(["texlua",str(duel.CLIENT/"test_duel.lua"),"two-computers"],
                              text=True,encoding="utf8",capture_output=True,input=_menu_source(GAME,files),timeout=20)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(result.stdout.splitlines()[0],"ok launch")

    @unittest.skipUnless(GAME.is_dir() and shutil.which("texlua"),"requires both installed panels")
    def test_should_compare_feature_confirmation_with_installed_mpt(self) -> None:
        duel.verify(GAME)
        panel="Base/Assets/UI/Panels/UnitPanel.lua"
        mod=GAME.parent.parent/"workshop/content/289070/3804214074"/duel.FOUND
        functions=[callbacks(path,["OnUnitActionClicked_FoundCity"],digest)
                   for path,digest in ((GAME/panel,duel.SOURCES[panel]),(mod,duel.FOUND_SHA))]
        result=subprocess.run(["texlua",str(duel.CLIENT/"test_found_button.lua")],text=True,encoding="utf8",
                              input="\n--BUTTON--\n".join(functions),capture_output=True,timeout=10)
        self.assertEqual((result.returncode,result.stdout.strip()),(0,"10"),result.stdout+result.stderr)

    def test_should_restrict_seeds_and_replace_only_two_contexts(self) -> None:
        for bad in (0,-1,True,2**31):
            with self.assertRaises(ValueError):
                duel.scripts(bad,3)
        files=duel.scripts(1,2)
        manifest=ET.fromstring(files["PairTrial.modinfo"])
        contexts=manifest.findall("./FrontEndActions/ReplaceUIScript/Properties")
        self.assertEqual({p.findtext("LuaContext"):p.findtext("LuaReplace") for p in contexts},
                         {"HostGame":HOST,"StagingRoom":ROOM})
        self.assertEqual({p.text for p in manifest.findall("./FrontEndActions/ImportFiles/File")},{HOST,ROOM})
        self.assertNotIn(b"FrontEndActions",(duel.CLIENT/"PairTrial.modinfo").read_bytes())

    @unittest.skipUnless(GAME.is_dir() and shutil.which("texlua"),"requires installed UI and texlua")
    def test_should_replay_installed_setup_and_reject_unsafe_rooms(self) -> None:
        results=probe(GAME,duel.scripts(duel.GAME_SEED,duel.MAP_SEED))
        self.assertEqual(results[0],"ok launch")
        self.assertIn("locked_start stop|parameter_StartPosition",results)
        self.assertIn("no_bbs stop|changed_SpawnRecalculation",results)
        self.assertGreaterEqual(len(results),24)
        self.assertEqual(len(set(results)),len(results))

    @unittest.skipUnless(GAME.is_dir(),"requires installed mod")
    def test_should_disable_peace_in_memory(self) -> None:
        duel.verify(GAME)
        path=GAME.parent.parent/"workshop/content/289070/3804214074/InGame/DealRestriction/SQL/MakePeace_Disable.sql"
        raw=path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),duel.PEACE)
        tables=("DiplomaticActions","DiplomaticStateActions","AiFavoredItems")
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("CREATE TABLE GlobalParameters(Name,Value INTEGER);"
                             "INSERT INTO GlobalParameters VALUES ('DIPLOMACY_WAR_MIN_TURNS',10);")
            for table in tables:
                key="Item" if table=="AiFavoredItems" else "DiplomaticActionType"
                db.executescript(f"CREATE TABLE {table}({key});"
                                 f"INSERT INTO {table} VALUES ('DIPLOACTION_PROPOSE_PEACE_DEAL'),('OTHER');")
            db.executescript(raw.decode("utf-8-sig"))
            self.assertEqual(db.execute("SELECT Value FROM GlobalParameters").fetchall(),[(9000,)])
            for table in tables:
                self.assertEqual(db.execute(f"SELECT * FROM {table}").fetchall(),[("OTHER",)])
