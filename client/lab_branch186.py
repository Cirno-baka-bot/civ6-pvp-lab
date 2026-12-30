"""从第 186 回合初档核查后手的本席研究树。"""
import hashlib
from pathlib import Path

from client.lab_branch64 import _orders64
from client.lab_branch65 import _accepted, _joined
from client.lab_branch66 import _movement
from client.lab_branch68 import _production, _prompt, _seal, _stalled
from client.lab_branch94 import CLIENT, MATCH, _compose, _once
from client.lab_branch117 import _pages

PREVIOUS=MATCH.parents[1]/"local-68d/long"
SOURCE=PREVIOUS/"auto/AutoSave_0186.Civ6Save"
SAVE_SHA="c79b436b0102aeeb6d4510dc760e8225cc1acc66e71ec9e168c1521200062958"
_SESSION="706c5c4ffa01a1be49260bf23ebbe7aa9d222650ff26404a00ce4a851cc47936"


def _memory185() -> bytes:
    script=(PREVIOUS/"PairTrial.lua").read_bytes()
    if (hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SAVE_SHA
            or hashlib.sha256(script).hexdigest()!="eab431c58434cdf9095b935f74902a22516e42f32980584da03a51402c82cc07"
            or hashlib.sha256(script.partition(b"\n")[2]).hexdigest()!=_SESSION):
        raise ValueError("unverified turn 186")
    lines=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    hands=((2078,9,"f8e302b22c7d128dbc7b0dfa906235d0d5e8fc0ba1e3e9ff789cc7145e44509a"),
           (2182,14,"0e54076c12af89c5f877697002cf5e52b1dbfb99b8851fbb4481add3765f1999"))
    return _pages(lines,185,_SESSION,hands)


def _base186(game: Path) -> dict[str,bytes]:
    memory=_memory185()
    source=(PREVIOUS/"PairTrial.lua").read_bytes()
    start=source.index(b"local study66=(function()")
    end=source.index(b"    return restored,seed\nend",start)+len(b"    return restored,seed\nend")
    resume=source[start:end]
    for old,new in ((b"GetCurrentGameTurn()~=173",b"GetCurrentGameTurn()~=186"),
                    (b"and 8 or 9",b"and 7 or 9"),
                    (b"1979342082 or 508347653",b"951067525 or 434276242")):
        resume=_once(resume,old,new)
    return _build(game,186,SAVE_SHA,memory,resume)


def _build(game: Path,turn: int,digest: str,memory: bytes,resume: bytes) -> dict[str,bytes]:
    files=_compose(game,turn,memory,[],resume)
    files["HostGame.lua"]=_once(files["HostGame.lua"],b"Lab94_9ca746fecf03d9f1",
                                f"Lab{turn}_{digest[:16]}".encode())
    script=_movement(_accepted(_joined(_orders64(files["PairTrial.lua"],workers=True))))
    body=_production(script).partition(b"\n")[2]
    files["PairTrial.lua"]=_seal(_stalled(_prompt(body)))
    return files


def _quote(body: bytes) -> bytes:
    marker=b"local function planTargets(p,tech,needs)"
    body=_once(body,marker,marker+b'''
    if not gate() or Game.GetLocalPlayer()~=trial.seat or Players[trial.seat]~=p then
        error("foreign research")
    end''')
    return _once(body,b'''                or cost<=0 or progress<0 or progress>=cost then error("invalid research quote") end''',
                 b'''                or cost<=0 or progress<0 or progress>=cost then
                print(table.concat({"Quote69",trial.turn,trial.seat,name,tostring(done),tostring(can),
                    tostring(cost),tostring(progress)},"|"))
                -- A locked goal cannot be ordered. Exclude its dependency chain for this choice
                -- if its remaining cost is nonpositive. Do not grant ownership or invent a cost.
                if can==false and type(cost)=="number" and type(progress)=="number"
                    and cost>0 and progress>=cost then return nil end
                error("invalid research quote")
            end''')


def _resume69(game: Path) -> dict[str,bytes]:
    files=_base186(game)
    files["PairTrial.lua"]=_seal(_quote(files["PairTrial.lua"].partition(b"\n")[2]))
    return files
