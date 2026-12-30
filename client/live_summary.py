"""核查本次本地热座的存档设置、换手及命令回执。保留中断，不能判定胜负或准入训练。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct

from client.duel_pack import GAME_SEED,MAP_SEED
from client.check_duo import _shot,_shot_checks
from client.session_rules import IDS,PAIR,XP2
from header_probe import _identifier,_MARKER,_value

_MAP_PARAMETERS={
    "world_age":("World Age",2),"temperature":("Climate",2),"rainfall":("Rainfall",2),
    "sea_level":("Sea Level",2),"resources":("Resources",2),"start":("Spawntype",2),
    "BBSRidge":("Ridge",1),"BBSStratRes":("Strategic Resources",1),
}

_PVP_CONTROLLERS={
    "d5e45d62c97ce9084e20073a27c413ece3c753a60b4b23de9dc8417f385c6b03",  # 32
    "07d408066e354a21f4b386aabcbd23f020678176e3a8d5e8b214a0fe08c8b295",  # 33
    "6009831d0cabff1ea5403a9785a3b9fd9c65bb143ff555118841642af9d7c2dd",  # 34
    "54fcc1abecce41cd2d02e4ec5af14d5a3932ee1b866802db2a9066a434be27df",  # 36
    "1d05161057031b32e62881a2e17d0407458c7dc0b741781bac6964b0014e635b",  # 37
    "d1e0fcd48609ab82f15a514da0f6508b0b015176022e197a70e26895260e07d0",  # 38
    "44966f90f0184b9af862ceef2cce3c8a730be71244057d41cb5b1e7b54771f44",  # 39
    "fb21152d14fb28acab9c34246bcd6c8a3b03369f9dce5fe47462958519be7d25",  # 40
    "3a1f99f49bc2b174ab8cd23f48e1e4063ceecde4b547a1df9c534f60c35a2823",  # 41
    "027d195cf430506c541316d8057fe66730e4cfaad6e784cd0d65962247361268",  # 42
    "b25e6e66de7fa9695718f78275b0d5617cf87ae5bfbf741ea75fe7ae060a830b",  # 43
    "09c79af18aaf980502e16fd4b090b42da24d59c627451437b86f824607172338",  # 44
    "35aa6ac7fa7815366f074d57594504c28262459c69b1734440137db8272c8587",  # 45
    "d99b07a82d4450377691a58e5e957f8d4bbd83df590f38407008e31f464d1ce9",  # 46
    "2a71040ac8e2a29daad80eec594b2f5eac9094e24ca5cdc3e5eceb7d47e3c66f",  # 47
    "35d5410bb188d146cf9956e6a806cb5893ef1e5dd6cbcbe495d5047cb187bf76",  # 49
    "7b6e11f866ba801531c54bf60e6d5a293a79ba24f292dcfc49bb47f2a7c86117",  # 50
    "60fc518718acb0688602faf7138721d92941bf21e155ee4d097d39cf846a24ba",  # 51
    "38927589f7171a9978b022d89e15d6602b47c7a85f7164f41c21ec604f81a30e",  # 52
    "608f69797b31b335c0745165a3f283df191f61fcdf1d6d2bd40ff3ba737b9df1",  # 53
    "686364855faba4d73ca5f7156a6c137fd4d5ff2f6edd893eb2c69a2a551e01b0",  # 54
    "c3a42ad90871640f8fa5a236693686e1d1b9837385126420a970bd1095a3d43d",  # 55
    "913b34f7ab1df8405aeeed27ad709ad3547c248506a1d2707288ea55ef6703c9",  # 56
    "c9e3be26f4ee5894a198351cb6ef2537765f247f81469ae3775e032af004a03f",  # 57
}


def verify_save(data: bytes) -> None:
    """按原有普通盘古试验条件检查旧档。"""
    _verify_save(data,False)


def _verify_save(data: bytes,recommended: bool) -> None:
    header,marker,_=data.partition(_MARKER)
    if not marker or not header.startswith(b"CIV6"):
        raise ValueError("missing header")
    for key,value in (("GAME_SYNC_RANDOM_SEED",GAME_SEED),("RANDOM_SEED",MAP_SEED),
                      ("MAP_SIZE","MAPSIZE_DUEL"),("GAME_SPEED_TYPE","GAMESPEED_ONLINE"),
                      ("TURN_TIMER_TYPE","TURNTIMER_NONE")):
        if _value(header,key,2)!=(value if isinstance(value,int) else _identifier(value)):
            raise ValueError("wrong "+key)
    strings={"MAP_SCRIPT":"DWPangaea.lua" if recommended else "Pangaea.lua",
             "TPT_NO_MAKE_PEACE":"NO_MAKE_PEACE","MPT_TIMER_MODE":"MPT_TIMER_MODE_OFF"}
    if recommended:
        for key,uid in IDS.items():
            if uid.encode("ascii") not in header:
                raise ValueError("missing workshop mod "+key)
        strings["MapName"]="Pangaea+"
    for key,expected in strings.items():
        token=struct.pack("<I",_identifier(key))
        payload=expected.encode("ascii")+b"\0"
        record=token+struct.pack("<III",5,0x21000000+len(payload),1)+payload
        if header.count(token)!=2 or header.count(record)!=2:
            raise ValueError("wrong "+key)
    if recommended:
        numbers={key:value for key,(_,value) in _MAP_PARAMETERS.items()}
        numbers.update(BBS_Team_Spawn=0,GAME_REALISM=0,CITY_STATE_COUNT=3)
        flags={"AutoRemap":0,"MPT_NO_IDLE_RESEARCH":1,"SpawnRecalculation":1,
               "GAMEMODE_MONOPOLIES":0,"GAMEMODE_SECRETSOCIETIES":1,
               "GAME_NO_BARBARIANS":1,"GAME_NO_GOODY_HUTS":0}
        for kind,values in ((1,flags),(2,numbers)):
            for key,target in values.items():
                if _value(header,key,kind)!=target:
                    raise ValueError("wrong "+key)
    for name in ("TECHNOLOGY","CULTURE","CONQUEST","RELIGIOUS","SCORE","DIPLOMATIC"):
        if _value(header,"VICTORY_"+name,1)!=int(name in {"TECHNOLOGY","CULTURE","CONQUEST"}):
            raise ValueError("wrong victory "+name)
    for name in ("GOLD","FAVOR","STRATEGICS","LUXURIES","CITIES","CAPTIVES","GREATWORKS","AGREEMENTS"):
        if _value(header,"TPT_NO_TRADING_"+name,1)!=1:
            raise ValueError("trade enabled "+name)


def _verify_generation(lines: list[str]) -> None:
    """对照地图脚本的实际输出，排除混局、回退与单方平衡。"""
    rows=[" ".join(line.removeprefix("Map Script: ").split())
          for line in lines if line.startswith("Map Script: ")]
    if any("Firaxis Placement" in row or row.startswith("Generating Pangea Map") for row in rows):
        raise ValueError("map fallback")
    required=("TeanPVP Generating Pangea+ Map","In BBS_ResourceGenerator.Create()",
              "Set Strategic Resources to Abundant","BBS_AssignStartingPlots: Successfully ran!",
              f"Init: Map Seed {MAP_SEED}",f"Init: Game Seed {GAME_SEED}",
              "Init: Number of Major Civs 2","Init: Number of City-States 3",
              "Init: Loading DWPangaea.lua script","Init: gridWidth 40 gridHeight 40")
    for marker in required:
        if rows.count(marker)!=1:
            raise ValueError("missing or repeated "+marker)
    for label,value in _MAP_PARAMETERS.values():
        prefix="Init: "+label+":"
        readings=[row.removeprefix(prefix).split()[:1] for row in rows if row.startswith(prefix)]
        if readings!=[[str(value)]]:
            raise ValueError("unexpected map setting "+label)
    for phase in ("Strategic Resouce","Production","Best Tiles"):
        if sum(row.startswith(phase+" Balancing - Completed ") for row in rows)!=1:
            raise ValueError("missing or repeated "+phase)
    players=[match[1] for row in rows if (match:=re.match(r"BBS Script - Completed .* Player (\d+) ",row))]
    if sorted(players)!=["1","2"]:
        raise ValueError("incomplete BBS balance")


def _verify_modding(log: str) -> None:
    """只取造图前最后一段目标清单，排除已安装但未选入本局的项目。"""
    before,marker,after=log.partition("Map Script: ")
    if not marker or "Map Script: " in after or after.split("\n",1)[0].strip()!="DWPangaea.lua":
        raise ValueError("unexpected map script")
    _,marker,listing=before.rpartition("Target Mods (in no particular order):")
    if not marker:
        raise ValueError("missing target mods")
    targets: list[str]=[]
    for line in listing.splitlines()[1:]:
        match=re.match(r"^\[[0-9.]+\] ([0-9a-fA-F-]{36}) \(",line)
        if not match:
            break
        targets.append(match[1].lower())
    for uid in (XP2,PAIR,*IDS.values()):
        if targets.count(uid)!=1:
            raise ValueError("missing or repeated target "+uid)


def summarize(folder: Path) -> dict[str,object]:
    """仅统计有明确停止记录的单次故障试验，排除混合日志。"""
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    if any("SIMULATED_API_ONLY" in line for line in lines):
        raise ValueError("fixture")
    if [s.split("DUEL1|",1)[1] for s in lines if "DUEL1|" in s]!=["setup","host","launch"]:
        raise ValueError("unexpected menu")
    rows=[s.split("PAIR5|",1)[1].split("|") for s in lines if "PAIR5|" in s]
    script=(folder/"PairTrial.lua").read_bytes()
    checks=_shot_checks(lines,b'"ShotCheck"' in script)
    for number,details in checks.items():
        # PAIR5 numbers are one-based. An interrupted shot has no confirmed distribution.
        segment=rows[number-1:number+3]
        if (len(segment)!=4 or [row[3:4] for row in segment]!=[["shot"],["sent"],["effect"],["observed"]]
                or segment[1][4:5]!=["ranged"] or len(segment[1])!=7 or len(segment[2])!=5):
            raise ValueError("unfinished checked shot")
        _shot(segment[0][4:],segment[1][5],segment[2][4],b"trial.lastShot=true" in script,details)
    recommended=b'"DWPangaea.lua"' in script
    if recommended:
        if hashlib.sha256(script).hexdigest() not in _PVP_CONTROLLERS:
            raise ValueError("unverified recommended map controller")
        modding=(folder/"Modding.log").read_text(encoding="utf8",errors="replace")
        _verify_modding(modding)
        _verify_generation(lines)
    elif b'"Pangaea.lua"' not in script:
        raise ValueError("unrecognized map controller")
    if not rows or len(rows[0])!=9 or rows[0][:4]!=["1","1","0","session"] or rows[0][5:]!=[
            str(GAME_SEED),str(MAP_SEED),"150","0"] or script.splitlines()[0]!=f'local longTrial="{rows[0][4]}"'.encode():
        raise ValueError("unexpected session")
    counts: Counter[str]=Counter()
    hands=0
    state="start"
    cities: set[str]=set()
    pending: list[str] | None=None
    for index,row in enumerate(rows[1:],2):
        if row[:3]!=[str(index),str(hands//2+1),str(hands%2)] or len(row)<4:
            raise ValueError("broken turn order")
        event=row[3]
        if event=="refuse" and index==len(rows) and len(row)==5:
            break
        if state in ("start","begin"):
            if event!=state:
                raise ValueError("missing handoff")
            state="begin" if state=="start" else "play"
        elif event=="sent":
            if pending or len(row)!=7:
                raise ValueError("overlapping actions")
            pending=row[4:6]
        elif event=="observed":
            if not pending or row[4:]!=pending:
                raise ValueError("unmatched feedback")
            counts[pending[0]]+=1
            pending=None
        elif event=="snapshot":
            if pending or len(row)!=18 or row[4] in cities:
                raise ValueError("bad city snapshot")
            cities.add(row[4])
        elif event=="end_requested":
            if pending or not cities:
                raise ValueError("unfinished seat")
            cities.clear()
            hands+=1
            state="start"
        elif event in ("start","begin","session","refuse","cutoff","terminal"):
            raise ValueError("unexpected boundary")
    else:
        raise ValueError("no diagnostic stop")
    last_turn=int(rows[-1][1])
    # endSeat advances the controller's expected turn before the engine replies.
    # A separate hotseat phase can reopen the previous turn without a new save.
    if (rows[-1][2:]==["0","refuse","timeout"] and rows[-2][2:]==["1","end_requested"]
            and last_turn>1):
        end_line="PairTrial: PAIR5|"+"|".join(rows[-2])
        stop_line="PairTrial: PAIR5|"+"|".join(rows[-1])
        prefix="PlayerChange: BuildTurnControls: CurrentGameTurn="
        if end_line not in lines or stop_line not in lines:
            raise ValueError("unverified handoff")
        between=lines[lines.index(end_line)+1:lines.index(stop_line)]
        native=[line for line in between if line.startswith(prefix)]
        if native==[prefix+str(last_turn-1)]:
            if (folder/"auto"/f"AutoSave_{last_turn:04d}.Civ6Save").exists():
                raise ValueError("conflicting handoff and save")
            last_turn-=1
        elif native!=[prefix+str(last_turn)]:
            raise ValueError("inconsistent handoff evidence")
    saves: list[str]=[]
    for turn in range(1,last_turn+1):
        raw=(folder/"auto"/f"AutoSave_{turn:04d}.Civ6Save").read_bytes()
        _verify_save(raw,recommended)
        saves.append(hashlib.sha256(raw).hexdigest())
    if len(saves)!=len(set(saves)):
        raise ValueError("duplicate save")
    return dict(training_eligible=False,rounds=hands//2,hands=hands,confirmed=counts.total(),
                actions=dict(counts),pending=pending,stop=rows[-1],saves=saves,
                script_sha256=hashlib.sha256(script).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    print(json.dumps(summarize(parser.parse_args().folder),indent=2))
