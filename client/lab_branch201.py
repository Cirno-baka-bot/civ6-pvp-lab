"""第 201 回合开始的同策略对照。"""
import hashlib
from pathlib import Path

from client import combat_table
from client.lab_branch68 import _seal
from client.lab_branch94 import CLIENT, MATCH, _once
from client.lab_branch117 import _pages
from client.lab_branch186 import _build, _quote
from client.train_support import _combat_bins

PREVIOUS=MATCH.parents[1]/"local-69a/long"
SOURCE=PREVIOUS/"auto/AutoSave_0201.Civ6Save"
SAVE_SHA="aa1153d4ffd914e152c3de37ed53a31a181c8c4c6c9f18ca5940a7bcd70775c8"
_SESSION="70796fc1febc62e9720aeac8806b972e9eb33265bc848bfad2e6ee157d5356cb"
_HANDS=((2211,8,"892ed4ce2333f6bbd4d164543b3ff7c196cce19a0a82774eec28f6584533a55e"),
        (2309,14,"59278fb6f43dd5b51625664884c69dc3caca01ba8bb176b5413dc15e217a078f"))


def _memory200(lines: list[str]) -> bytes:
    return _pages(lines,200,_SESSION,_HANDS)


def _resume70(game: Path) -> dict[str,bytes]:
    source=(PREVIOUS/"PairTrial.lua").read_bytes()
    if (hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SAVE_SHA
            or hashlib.sha256(source).hexdigest()!="1e4ef57bdf1fe1448685156fa70d1b7b76909a086aeb4b9a77ae677ad10d31b6"
            or hashlib.sha256(source.partition(b"\n")[2]).hexdigest()!=_SESSION):
        raise ValueError("unverified turn 201")
    memory=_memory200((PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines())
    start=source.index(b"local study66=(function()")
    last=b"    return restored,seed\nend"
    resume=source[start:source.index(last,start)+len(last)]
    for old,new in ((b"GetCurrentGameTurn()~=186",b"GetCurrentGameTurn()~=201"),
                    (b"and 7 or 9",b"and 6 or 10"),
                    (b"951067525 or 434276242",b"1449290427 or 1430086296")):
        resume=_once(resume,old,new)
    files=_build(game,201,SAVE_SHA,memory,resume)
    files["PairTrial.lua"]=_seal(_quote(files["PairTrial.lua"].partition(b"\n")[2]))
    return files


def _resume70b(game: Path) -> dict[str,bytes]:
    """保留原策略、选靶和回执，仅替换可核验的伤害表。"""
    return _wide(_resume70(game))


def _wide(files: dict[str,bytes]) -> dict[str,bytes]:
    body=files["PairTrial.lua"].partition(b"\n")[2]
    old=_combat_bins(combat_table.LIMIT,combat_table.STEPS).encode()
    expanded=_combat_bins(combat_table._BATTLE_LIMIT,combat_table._BATTLE_STEPS).encode()
    files["PairTrial.lua"]=_seal(_once(body,old,expanded))
    return files


def _exit210(scout: bytes) -> bytes:
    marker=b"    if not chosen then return end\n    local params=candidate(chosen)"
    return _once(scout,marker,(CLIENT/"lab_exit210.lua").read_bytes()+b"\n"+marker)


def _resume70c(game: Path) -> dict[str,bytes]:
    files=_resume70b(game)
    files["PairTrial.lua"]=_seal(_exit210(files["PairTrial.lua"].partition(b"\n")[2]))
    return files
