"""第 130 回合热座实验，仅生成本地文件。"""
import hashlib
from pathlib import Path

from client.lab_branch94 import CLIENT, MATCH, _compose, _once
from client.lab_branch117 import _pages

PREVIOUS=MATCH.parents[1]/"local-62a/long"
SOURCE=PREVIOUS/"auto/AutoSave_0130.Civ6Save"
SAVE_SHA="43be6db2e5ff5edd3753ab6d8c31e17e58506d6e0dcdd216c33090b37276c5fb"
_SESSION="a364abe6e2aebe01d8ebbfb0235fa6b9b90aa510a673fcb780336c04cb908173"


def _resume130(game: Path) -> dict[str,bytes]:
    source=(PREVIOUS/"PairTrial.lua").read_bytes()
    if (hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SAVE_SHA
            or hashlib.sha256(source).hexdigest()!="abdb53d5e990d3d1c66481172f796e6065e4829aa47750601b477932d169a53a"
            or hashlib.sha256(source.partition(b"\n")[2]).hexdigest()!=_SESSION):
        raise ValueError("unexpected turn 130 source")
    lines=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    hands=((2883,7,"5789d6da97bee1e6d84ca8de52444227d8f07d8fe1b8830c07cd9475384fc7bf"),
           (3109,10,"c267508af34dddcf70ff8f4eb2d1abf22306e7bd734bb51ac46039890c29c483"))
    resume=(CLIENT/"lab_resume94.lua").read_bytes()
    for old,new in ((b"GetCurrentGameTurn()~=94",b"GetCurrentGameTurn()~=130"),
                    (b"and 5 or 7",b"and 6 or 9"),
                    (b"1470971315 or 1382270172",b"1371549840 or 1191375486"),
                    (b"TECH_GUNPOWDER",b"TECH_MILITARY_SCIENCE"),
                    (b"CIVIC_HUMANISM",b"CIVIC_COLONIALISM"),
                    (b"local shot=volley.choose(0,94)",b"local shot,why=volley.choose(0,130)"),
                    (b"if not shot or not shot.options or not sameMenu94(shot.options) then return end",
                     b"if shot or why then return end")):
        resume=_once(resume,old,new)
    files=_compose(game,130,_pages(lines,129,_SESSION,hands),[],resume)
    files["HostGame.lua"]=_once(files["HostGame.lua"],b"Lab94_9ca746fecf03d9f1",
                                f"Lab130_{SAVE_SHA[:16]}".encode())
    return files
