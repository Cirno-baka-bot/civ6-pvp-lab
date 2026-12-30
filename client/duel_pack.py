"""仅在项目 runs 生成专用的本地热座新局实验包。不会安装、启动或连接游戏。"""
import argparse
import hashlib
from pathlib import Path
from xml.etree import ElementTree as ET

from client import session_rules
from client.launch_sources import launch_sources
from client.opening_pack import CLIENT,ROOT

GAME_SEED=841729
MAP_SEED=381629
SOURCES={
    "Base/Assets/UI/Panels/UnitPanel.lua":"6d029bfa8f7119c18ee88956ef775f7d05a57aae9d2ffe3be60c256c7a8d5b6e",
    "Base/Assets/UI/Scripts/SetupParameters.lua":"a7a9158a2250f1c5f953af4bb0e790d6c50864c30d279851890d039fcc719f56",
    "Base/Assets/UI/FrontEnd/GameSetupLogic.lua":"d99ccd9ae4e4ec70eb1ae06bfd5e8eb1480deebd2f976a3dbd2b645a9cd152b9",
    "Base/Assets/UI/FrontEnd/PlayerSetupLogic.lua":"0b866352ee6812831b5f5dc452187e1bff1c9e9d2b3e710608eb3c9a7364e34b",
    "Base/Assets/Configuration/Data/SetupParameters.xml":"139b4199b3acb5d56bf07090b77b0450a37e356cd2d4921f26afa66092863e15",
}
TRADE="ea857df4363e913dc2cee1e0710b8b91f61be2af43bdf2e2c1c4b2220d2da378"
PEACE="93a45f20ed55347ceb422aef36d16c0cc72766dad81090ec9c25bd0a49995500"
FOUND="InGame/InstantFoundCity/UnitPanel_MPT.lua"
FOUND_SHA="1e068910b484c69ce2471975fd0385fe1212302a7538a0d65d2f89c76324997e"


def verify(game: Path) -> None:
    session_rules.verify(game)
    launch_sources(game)
    mods=game.parent.parent/"workshop/content/289070"
    folder=mods/"3804214074/InGame/DealRestriction"
    files={game/name:digest for name,digest in SOURCES.items()}
    files[mods/"3804214074"/FOUND]=FOUND_SHA
    files.update({folder/"MPT_TradeRules.lua":TRADE,folder/"SQL/MakePeace_Disable.sql":PEACE})
    for file,digest in files.items():
        if hashlib.sha256(file.read_bytes()).hexdigest()!=digest:
            raise ValueError("changed duel setup "+file.name)
    manifest=ET.parse(mods/"3804214074/MultiplayerToolkits.modinfo")
    panel=manifest.find("./InGameActions/ReplaceUIScript[@id='IG_NoCityPopup_UnitPanel']")
    if (panel is None or panel.get("criteria") or panel.findtext("Properties/LuaContext")!="UnitPanel"
            or panel.findtext("Properties/LuaReplace")!=FOUND
            or panel.findtext("Properties/LoadOrder")!="200000"):
        raise ValueError("cannot verify instant founding")
    action=manifest.find("./InGameActions/UpdateDatabase[@criteria='Diplomatic_MP_Off']/File")
    criteria=manifest.find("./ActionCriteria/Criteria[@id='Diplomatic_MP_Off']/ConfigurationValueMatches")
    if (action is None or action.text!="InGame/DealRestriction/SQL/MakePeace_Disable.sql" or criteria is None
            or [criteria.findtext(k) for k in ("Group","ConfigurationId","Value")]!=[
                "Game","TPT_NO_MAKE_PEACE","NO_MAKE_PEACE"]):
        raise ValueError("cannot verify peace restriction")
    duel=ET.parse(mods/"3344571433/Configuration/Config.xml").find(".//Replace[@MapSizeType='MAPSIZE_DUEL']")
    if duel is None or duel.get("DefaultPlayers")!="2":
        raise ValueError("duel player count changed")


def scripts(game_seed: int,map_seed: int) -> dict[str,bytes]:
    if any(type(n) is not int or not 0<n<2**31 for n in (game_seed,map_seed)):
        raise ValueError("dedicated preset requires positive seeds")
    header=f"local trial={{game={game_seed},map={map_seed}}}\n"
    rules=(CLIENT/"duel_rules.lua").read_text(encoding="utf8")
    shared=(CLIENT/"duel_front.lua").read_text(encoding="utf8")
    content: dict[str,bytes]={}
    base=ET.parse(CLIENT/"PairTrial.modinfo").getroot()
    if base.find("FrontEndActions") is not None:
        raise ValueError("unexpected frontend changes")
    base.find("Properties/Name").text="PairDuel - AUTO HOST HOTSEAT - TEST GUEST ONLY"
    base.find("Properties/Description").text=(
        "Entering new Hotseat automatically configures and starts a local duel. Both seats will act.")
    front=ET.Element("FrontEndActions")
    base.insert(1,front)
    imports=ET.SubElement(front,"ImportFiles",id="PairDuelFront")
    ET.SubElement(ET.SubElement(imports,"Properties"),"LoadOrder").text="210000"
    for ctx,src in (("HostGame","duel_host.lua"),("StagingRoom","duel_room.lua")):
        name="PairDuel"+ctx+".lua"
        main=(CLIENT/src).read_text(encoding="utf8")
        script=f'include("{ctx}.lua")\n'+header+"local duel=(function()\n"+rules+"\nend)()\n"+shared+"\n"+main
        content[name]=script.encode()
        ET.SubElement(base.find("Files"),"File").text=name
        ET.SubElement(imports,"File").text=name
        props=ET.SubElement(ET.SubElement(front,"ReplaceUIScript",id="PairDuel"+ctx),"Properties")
        for key,value in (("LuaContext",ctx),("LuaReplace",name),("LoadOrder","210010")):
            ET.SubElement(props,key).text=value
    ET.indent(base)
    content["PairTrial.modinfo"]=ET.tostring(base,encoding="utf-8",xml_declaration=True)
    return content


def frontend(game: Path,game_seed: int,map_seed: int) -> dict[str,bytes]:
    verify(game)
    return scripts(game_seed,map_seed)


def build(game: Path,target: Path,seat: int | None=None) -> None:
    _build_trial(game,target,seat,None)


def _build_trial(game: Path,target: Path,seat: int | None,formation: list[int] | None,
                 veteran: str | None=None,upgrade: list[int] | None=None,*,rounds: int=150) -> None:
    from client.duo_pack import _build
    from client.contact_pack import MODEL,REPORT
    r=ROOT/"runs"
    if target.exists() or target.resolve().parent!=r.resolve() or target.suffix!=".zip":
        raise ValueError("expected a new runs/*.zip")
    _build(game,r/"opening-01.json",target,GAME_SEED,MAP_SEED,rounds,
           r/"strike-01.json",r/"volley-refined-01.json",expansion=True,cards=r/"cards-01.json",
           builder=r/"builder-01.json",districts=r/"district-01.json",campaign=r/"advance-01.json",
           joint=r/"support-01.json",strategy=r/"strategy-01.json",long_game=True,
           explore=r/"explore-02.json",border=r/("border-history-01.json" if upgrade is not None else "border-01.json"),
           team=r/"team-02.json",governor=r/"governor-01.json",
           exchange=r/"exchange-single-01.json",contact=(MODEL,REPORT),
           shot_seat=seat,duel=True,formation=formation,veteran=veteran,upgrade=upgrade)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    parser.add_argument("--shot-seat",type=int,choices=(0,1))
    args=parser.parse_args()
    build(args.game,args.target,args.shot_seat)
    print(hashlib.sha256(args.target.read_bytes()).hexdigest())
