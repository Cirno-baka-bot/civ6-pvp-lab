"""对第 173 回合首手进行隔离的队列复验，采样完成即退出。"""
import hashlib
from pathlib import Path

from client.lab_branch64 import _orders64
from client.lab_branch65 import _accepted, _joined
from client.lab_branch66 import _movement
from client.lab_branch94 import CLIENT, MATCH, _compose, _once
from client.lab_branch117 import _pages

PREVIOUS=MATCH.parents[1]/"local-66b/long"
SOURCE=PREVIOUS/"auto/AutoSave_0173.Civ6Save"
SAVE_SHA="55d31ced89f51377a73951c112cccf85e0adefe9e8a968d024c68504fe40da73"
_SESSION="418031e0e9d8e124dcd758525aae85fc5bde6a251679198f1b0f17d9cb0a9577"


def _memory172() -> bytes:
    source=(PREVIOUS/"PairTrial.lua").read_bytes()
    if (hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SAVE_SHA
            or hashlib.sha256(source).hexdigest()!="8044dee769ce35725ecbddaae8ea16361ff36012a90f4ee1fda6a8fbbb7fd225"
            or hashlib.sha256(source.partition(b"\n")[2]).hexdigest()!=_SESSION):
        raise ValueError("unverified turn 173")
    lines=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    hands=((4294,9,"6e13865b99bbcf8b8d0c7c63607edf8978283beb63520e30b5d59f32efe4f9fe"),
           (4428,15,"c2d72ea20654478568f4fa6a9b62bebadbf735b405d9c3f9a4c4ea621f691d63"))
    return _pages(lines,172,_SESSION,hands)


def _base173(game: Path) -> dict[str,bytes]:
    memory=_memory172()
    source=(PREVIOUS/"PairTrial.lua").read_bytes()
    start=source.index(b"local study66=(function()")
    end=source.index(b"    return restored,seed\nend",start)+len(b"    return restored,seed\nend")
    resume=source[start:end]
    for old,new in ((b"GetCurrentGameTurn()~=151",b"GetCurrentGameTurn()~=173"),
                    (b"and 6 or 9",b"and 8 or 9"),
                    (b"362022477 or 2032604699",b"1979342082 or 508347653")):
        resume=_once(resume,old,new)
    files=_compose(game,173,memory,[],resume)
    files["HostGame.lua"]=_once(files["HostGame.lua"],b"Lab94_9ca746fecf03d9f1",
                                f"Lab173_{SAVE_SHA[:16]}".encode())
    script=_orders64(files["PairTrial.lua"],workers=True)
    files["PairTrial.lua"]=_movement(_accepted(_joined(script)))
    return files


def _probe173(game: Path) -> dict[str,bytes]:
    files=_base173(game)
    body=files["PairTrial.lua"].partition(b"\n")[2]
    sample=(CLIENT/"lab_queue66.lua").read_bytes()
    point=b"local function active()"
    body=_once(body,point,b"local inspect=(function()\n"+sample+b"\nend)()\n"+point)
    point=b"    local p=Players[trial.seat]\n    local city,view"
    body=_once(body,point,b'''    local p=Players[trial.seat]
    if trial.seat~=0 or trial.turn~=173 or pending then return finish("refuse|probe_scope") end
    expected.first=expected.first or elapsed
    expected.samples=expected.samples or 0
    if elapsed-expected.first>=expected.samples then
        expected.samples=expected.samples+1
        local ok=inspect(p,expected.samples)
        print(table.concat({"QueueMatch",expected.samples,tostring(ok)},"|"))
        if expected.samples==4 then return finish("refuse|probe_done") end
    end
    do return end
    local city,view''')
    files["PairTrial.lua"]=f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body
    return files
