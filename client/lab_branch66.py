"""从第 151 回合初档恢复本席状态，接入双单位实验选出的记忆长度。"""
import hashlib
import json
from pathlib import Path

from client.lab_branch64 import _orders64
from client.lab_branch65 import _accepted, _joined
from client.lab_branch94 import CLIENT, MATCH, _compose, _once
from client.lab_branch117 import _pages

PREVIOUS=MATCH.parents[1]/"local-65b/long"
SOURCE=PREVIOUS/"auto/AutoSave_0151.Civ6Save"
SAVE_SHA="006077b7555cfc551ebd09ddc4d7424b287eba4b5764ee1f8ebea54842b4a8e4"
_SESSION="f86af73be66fdbf1d6768da042b54c2cad441d1bb2f92419e4d55ad16dc8c7f6"


def _memory150() -> bytes:
    source=(PREVIOUS/"PairTrial.lua").read_bytes()
    if (hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SAVE_SHA
            or hashlib.sha256(source).hexdigest()!="db06baf4692a17fb10d2ce55825d22c3394554f77a37cad224924607814274b6"
            or hashlib.sha256(source.partition(b"\n")[2]).hexdigest()!=_SESSION):
        raise ValueError("unexpected turn 151 source")
    lines=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    hands=((1796,7,"c6354db398e909c49eb481ef6b9f9671a25c1cd35a6d1864c09726da1f80313e"),
           (1961,11,"e31f19b701fa1acc837b74bfc64b4918741f34df7042a89b36e1d4f175ca52e7"))
    return _pages(lines,150,_SESSION,hands)


def _capture() -> bytes:
    return _once((CLIENT/"seat_memory.lua").read_bytes(),b"hypatia=true,report=true}",
                 b"hypatia=true,report=true,recent=true}")


def _movement(script: bytes) -> bytes:
    fit=(CLIENT.parent/"runs/pair-review-65.json").read_bytes()
    if hashlib.sha256(fit).hexdigest()!="93e82544583ea1072eea6a39ca2fb95dda628b241a5dc7845c9ed0d1d895932c":
        raise ValueError("unexpected march experiment")
    if json.loads(fit)["depth"]!=8:
        raise ValueError("unverified history length")
    body=script.partition(b"\n")[2]
    code=(CLIENT/"lab_recent.lua").read_bytes()
    marker=b"local march=(function()"
    body=_once(body,marker,b"local recent=(function()\n"+code+b"\nend)()\n"+marker)
    body=_once(body,b"local visited=s.departed[item.id] or {}",b"local visited=recent.avoid(s,u)")
    body=_once(body,b"route(u,a.goal,legalSteps(u),s.departed[a.unit] or {})",
               b"route(u,a.goal,legalSteps(u),(recent.avoid(s,u)))")
    body=_once(body,b"""        local departed=campaign and seatState.departed[u:GetID()]
        action,why=scout(trial.seat,u,seatState.visits,campaign and seatState.hold[u:GetID()],profile,departed,
                         empire and empire.safe)""",
               b"        action,why=recent.explore(seatState,u,profile,empire.safe,scout)")
    point=b"                departed[pending.unit][pending.from]=true"
    body=_once(body,point,point+b"\n                recent.remember(seatState,u,pending)")
    point=b"    if campaign then campaign.reconcile(Players[trial.seat],seatState) end"
    body=_once(body,point,point+b"\n    recent.prune(seatState,Players[trial.seat])")
    body=_once(body,(CLIENT/"seat_memory.lua").read_bytes(),_capture())
    # Poll more often for move/skip only. Keep one request in flight, never synthesize receipts.
    body=_once(body,b'(not pending or pending.kind=="move")',
               b'(not pending or pending.kind=="move" or pending.kind=="skip")')
    body=_once(body,b"quick and 0.06 or 0.25",b"quick and 0.015 or 0.25")
    return f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body


def _resume66(game: Path) -> dict[str,bytes]:
    resume=(CLIENT/"lab_resume94.lua").read_bytes()
    for old,new in ((b"GetCurrentGameTurn()~=94",b"GetCurrentGameTurn()~=151"),
                    (b"and 5 or 7",b"and 6 or 9"),
                    (b"1470971315 or 1382270172",b"362022477 or 2032604699"),
                    (b"TECH_GUNPOWDER",b"TECH_SANITATION"),
                    (b"CIVIC_HUMANISM",b"CIVIC_CONSERVATION")):
        resume=_once(resume,old,new)
    # No recorded opening shots beyond the previous cutoff. Verify the roster and both trees.
    resume=_once(resume,b"""        local shot=volley.choose(0,94)
        if not shot or not shot.options or not sameMenu94(shot.options) then return end""",
                 b"""        local roster=0
        for _ in pairs(restored.known) do roster=roster+1 end
        if count~=roster then return end""")
    files=_compose(game,151,_memory150(),[],resume)
    files["HostGame.lua"]=_once(files["HostGame.lua"],b"Lab94_9ca746fecf03d9f1",
                                f"Lab151_{SAVE_SHA[:16]}".encode())
    script=_orders64(files["PairTrial.lua"],workers=True)
    files["PairTrial.lua"]=_movement(_accepted(_joined(script)))
    return files


def _resume66b(game: Path) -> dict[str,bytes]:
    files=_resume66(game)
    body=files["PairTrial.lua"].partition(b"\n")[2]
    point=b"local function resume94(seat)"
    study=(CLIENT/"lab_research_resume.lua").read_bytes()
    body=_once(body,point,b"local study66=(function()\n"+study+b"\nend)()\n"+point)
    body=_once(body,b'''    if seat==0 then
        local tech=GameInfo.Technologies[p:GetTechs():GetResearchingTech()]
        local civic=GameInfo.Civics[p:GetCulture():GetProgressingCivic()]
        if not tech or tech.TechnologyType~="TECH_SANITATION" or not civic or civic.CivicType~="CIVIC_CONSERVATION" then return end
        local roster=0
        for _ in pairs(restored.known) do roster=roster+1 end
        if count~=roster then return end
    end''',b'''    local roster=0
    for _ in pairs(restored.known) do roster=roster+1 end
    if count~=roster or not study66(p,restored) then return end''')
    files["PairTrial.lua"]=f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body
    return files
