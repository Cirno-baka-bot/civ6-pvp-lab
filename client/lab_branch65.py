"""从第 142 回合初档验证回合交接时的城市归属变化。"""
import hashlib
from pathlib import Path

from client.lab_branch64 import _orders64
from client.lab_branch94 import CLIENT, MATCH, _compose, _once
from client.lab_branch117 import _pages

PREVIOUS=MATCH.parents[1]/"local-64b/long"
SOURCE=PREVIOUS/"auto/AutoSave_0142.Civ6Save"
SAVE_SHA="dfbc952b73ca2035ca2dc18e426fb1957799e08f4d228dee838ee2e012accc62"
_SESSION="8e738df3a5c4bedffd3f956dd314d89876ef4948da102b0581e42dacdebf64a6"


def _resume65(game: Path) -> dict[str,bytes]:
    source=(PREVIOUS/"PairTrial.lua").read_bytes()
    if (hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SAVE_SHA
            or hashlib.sha256(source).hexdigest()!="1163fe4de5f5b99731f86f0322d0dde50f0e8f012d706832a8d7dd065b5c81d6"
            or hashlib.sha256(source.partition(b"\n")[2]).hexdigest()!=_SESSION):
        raise ValueError("unexpected turn 142 source")
    lines=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    hands=((3118,7,"0e3868b7e0e2973216ab50002499a27ea1e41364579a645dd5dcb87c40b7dfda"),
           (3329,11,"f38500775d2e3d5ee191c844b5624e3d4682e9b7afceca4d6b8fefe87547a05d"))
    resume=(CLIENT/"lab_resume94.lua").read_bytes()
    for old,new in ((b"GetCurrentGameTurn()~=94",b"GetCurrentGameTurn()~=142"),
                    (b"and 5 or 7",b"and 5 or 8"),
                    (b"1470971315 or 1382270172",b"292649573 or 143067707"),
                    (b"TECH_GUNPOWDER",b"TECH_SCIENTIFIC_THEORY"),
                    (b"CIVIC_HUMANISM",b"CIVIC_NATURAL_HISTORY"),
                    (b"local shot=volley.choose(0,94)",b"local shot,why=volley.choose(0,142)"),
                    (b"if not shot or not shot.options or not sameMenu94(shot.options) then return end",
                     b"if shot or why then return end")):
        resume=_once(resume,old,new)
    files=_compose(game,142,_pages(lines,141,_SESSION,hands),[],resume)
    files["HostGame.lua"]=_once(files["HostGame.lua"],b"Lab94_9ca746fecf03d9f1",
                                f"Lab142_{SAVE_SHA[:16]}".encode())
    files["PairTrial.lua"]=_joined(_orders64(files["PairTrial.lua"],workers=True))
    return files


def _joined(script: bytes) -> bytes:
    body=script.partition(b"\n")[2]
    marker=b"local function enter()"
    helper=b"local admit=(function()\n"+(CLIENT/"lab_join.lua").read_bytes()+b"\nend)()\n"
    body=_once(body,marker,helper+marker)
    point=b"    if campaign then campaign.reconcile(Players[trial.seat],seatState) end"
    body=_once(body,point,b'''    if campaign and not admit(Players[trial.seat],seatState) then
        return finish("refuse|ownership_change")
    end
'''+point)
    return f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body


def _resume65b(game: Path) -> dict[str,bytes]:
    files=_resume65(game)
    if hashlib.sha256(files["PairTrial.lua"]).hexdigest()!="200ea104494ff8f4d057cd1f6e539ca66ce588194a7cd32f7f6aa11d70724e37":
        raise ValueError("unexpected first controller")
    files["PairTrial.lua"]=_accepted(files["PairTrial.lua"])
    return files


def _accepted(script: bytes) -> bytes:
    body=script.partition(b"\n")[2]
    marker=b"local admit=(function()"
    body=_once(body,marker,b"local accept=(function()\n"+(CLIENT/"lab_accept.lua").read_bytes()+b"\nend)()\n"+marker)
    body=_once(body,b"local function admit(p,s)",b"local function admit(p,s,joined)")
    point=b"        s.known[c.id]={x=c.x,y=c.y}"
    body=_once(body,point,point+b"\n        joined[c.id]=s.known[c.id]")
    body=_once(body,b"    if campaign and not admit(Players[trial.seat],seatState) then",
               b"""    expected.joined={}
    if campaign and not admit(Players[trial.seat],seatState,expected.joined) then""")
    point=b"local function observe(p,city,view)\n    local kind=pending.kind"
    body=_once(body,point,point+b'\n    if kind=="accept" then return accept.observe(p,view,expected.joined) end')
    point=b"    if government and government.acknowledge(p,expected,blocker) then return end"
    body=_once(body,point,b"    if accept.request(p,view,expected.joined,blocker) then return end\n"+point)
    return f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body
