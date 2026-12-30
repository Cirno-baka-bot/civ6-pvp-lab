"""从 241 初档独立恢复两席。远程预览有两解时保留上下界。"""
import hashlib
from pathlib import Path

from client.lab_branch68 import _seal
from client.lab_branch94 import MATCH, _once
from client.lab_branch117 import _pages
from client.lab_branch186 import _build, _quote
from client.lab_branch201 import _exit210, _wide
from client.volley_pack import _interval_rank

PREVIOUS=MATCH.parents[1]/"local-70c/long"
SOURCE=PREVIOUS/"auto/AutoSave_0241.Civ6Save"
SAVE_SHA="6702e6eb6b0eb1f375bef87649dfc1b129d03ec23ade8b11c0f469b7016fe744"
_SESSION="15ac2c4ee0016fda668dba443ff8e0321ab040940caf70a2d213934a0fdeafdb"
_HANDS=((8321,10,"8a8b15bd273b2eb56e2d82e3385fe2b22da6232b8704c7b51a5486b0417a105e"),
        (8503,19,"460dd6d235311bc6e926132fbb3ec425171a5787990b73346f0d7e71aa32fd71"))


def _memory240() -> bytes:
    lines=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    return _pages(lines,240,_SESSION,_HANDS)


def _interval(code: bytes) -> bytes:
    code=_interval_rank(code)
    marker=b"        if first==second then return nil end"
    code=_once(code,marker,b"""        if first and second and ranged then
            local lo,hi=math.min(q,alternative),math.max(q,alternative)
            if hits(hi)[12]<b then return lo,hits(lo),nil,hi,hits(hi) end
        end
"""+marker)
    code=_once(code,b"if row.delta < -16 or row.delta>10 then return base end",
               b"if row.upper or row.delta < -16 or row.delta>10 then return base end")
    code=_once(code,b"local q,rolls,details,upper",b"local q,rolls,details,upper,highRolls")
    code=_once(code,b"q,rolls,counter,upper=joint.resolve",b"q,rolls,counter,upper,highRolls=joint.resolve")
    code=_once(code,b"details=details,upper=upper,",b"details=details,upper=upper,highRolls=highRolls,")
    code=_once(code,b"    if r.upper then\n        if r.method",b"""    if r.highRolls then
        if r.method~="single" or r.p~=0 or r.highRolls[12]>=r.hp then return nil,"bounds" end
        print(table.concat({"Interval71",turn,seat,r.unit,r.target,math.floor(r.delta*256),r.upper},"|"))
    elseif r.upper then
        if r.method""")
    marker=b"    for _,hit in ipairs(a.rolls) do\n        if a.hp-now==hit then"
    return _once(code,marker,b"""    for _,hit in ipairs(a.highRolls or {}) do
        if a.hp-now==hit then return true,"hp_"..now end
    end
"""+marker)


def _resume71(game: Path) -> dict[str,bytes]:
    source=(PREVIOUS/"PairTrial.lua").read_bytes()
    if (hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SAVE_SHA
            or hashlib.sha256(source).hexdigest()!="895b65b3e0ded3744864a842bfe72c81bb0b1b7c56e04145fd58b16319b96a0e"
            or hashlib.sha256(source.partition(b"\n")[2]).hexdigest()!=_SESSION):
        raise ValueError("unverified turn 241")
    start=source.index(b"local study66=(function()")
    last=b"    return restored,seed\nend"
    resume=source[start:source.index(last,start)+len(last)]
    for old,new in ((b"GetCurrentGameTurn()~=201",b"GetCurrentGameTurn()~=241"),
                    (b"and 6 or 10",b"and 7 or 11"),
                    (b"1449290427 or 1430086296",b"465265090 or 2001562383")):
        resume=_once(resume,old,new)
    files=_wide(_build(game,241,SAVE_SHA,_memory240(),resume))
    body=_exit210(_quote(files["PairTrial.lua"].partition(b"\n")[2]))
    files["PairTrial.lua"]=_seal(_interval(body))
    return files
