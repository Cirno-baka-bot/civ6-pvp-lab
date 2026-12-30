"""从 81a 的 142 初档续跑。两组共用前一手本席记忆与交接检查。"""
import hashlib
from pathlib import Path

from client.lab_branch65 import _accepted, _joined
from client.lab_branch68 import _seal
from client.lab_branch201 import _wide
from client.lab_branch241 import _interval
from client.lab_branch94 import CLIENT, _once
from client.lab_branch117 import _pages
from client.lab_risk81 import _package as _previous
from saves import unpack
from state_probe import _catalog, _parse

PREVIOUS=CLIENT.parent/"runs/local-81a/long"
SOURCE=PREVIOUS/"auto/AutoSave_0142.Civ6Save"
SAVE_SHA="fc01d707d7bbc47322a924d33de5a7a75174bd9f1f31d97ebb0331747740a08c"
_SESSION="bd0ddb45b5c0d9c75b380c5eb7a1a1aa53f34ec4ded16d76cfd4042e0335b310"
_LOG="0cfb85e373bc7397569709848c6496b8a68bf926fb4f913ef86901a9aa4361a3"
_HANDS=((3187,7,"b7034fc15f1646d66c84b89e586384b290b6fa56344ddd9d7a8c840da8adac14"),
        (3411,11,"8d2d9390c8bbd481aef1604aa66b6503633ab7ef99213f1fabf34b1147b66aa5"))


def _past() -> list[str]:
    data=(PREVIOUS/"Lua.log").read_bytes()
    if hashlib.sha256(data).hexdigest()!=_LOG or hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SAVE_SHA:
        raise ValueError("unverified branch history")
    lines=data.decode("utf8",errors="replace").splitlines()
    return lines[:lines.index("PairTrial: PAIR5|3411|141|1|end_requested")+1]


def _prior(game: Path,lines: list[str]) -> bytes:
    """仅对 141 整手只有待命且满血的原地单位补齐上手记录。"""
    data=(SOURCE.parent/"AutoSave_0141.Civ6Save").read_bytes()
    if hashlib.sha256(data).hexdigest()!="7ebb3a3d64acfacd55a957241e2709b1ddea8297bc1ae4535243b9aa37532f66":
        raise ValueError("unexpected prior checkpoint")
    state=_parse(unpack(data)[1],_catalog(game),side=40)
    seats: list[str]=[]
    for s in (0,1):
        hits: dict[int,int]={}
        orders: dict[int,list[list[str]]]={}
        for line in lines:
            r=line.split("|")
            if r[0]=="PairTrial: Loss81" and r[2]==str(s):
                t,_,_,p,a,b=map(int,r[1:])
                if t>141 or a>=b:
                    raise ValueError("invalid prior damage")
                if t>=135:
                    hits[p]=t-1
            if r[0]=="PairTrial: PAIR5" and r[2:5]==["141",str(s),"observed"] and r[5] in (
                    "move","skip","melee","ranged","assault","shell","upgrade"):
                orders.setdefault(int(r[6].split(",")[0]),[]).append(r[5:])
        previous: list[str]=[]
        for uid,actions in orders.items():
            unit=state.units.get((s,uid))
            if not unit or unit.damage or unit.plot is None or len(actions)!=1 or actions[0][0]!="skip":
                continue
            _,x,y,xx,yy=map(int,actions[0][1].split(","))
            if (x,y)!=(xx,yy) or x+40*y!=unit.plot or not unit.kind.replace("_","").isalnum():
                raise ValueError("unverified stationary unit")
            previous.append(f'[{uid}]={{kind="{unit.kind}",p={unit.plot},h=0}}')
        marks=",".join(f"[{p}]={t}" for p,t in sorted(hits.items()))
        seats.append("{hits={"+marks+"},previous={"+",".join(previous)+"}}")
    return ("local memory={"+",".join(seats)+"}").encode()


def _build(game: Path,enabled: bool) -> dict[str,bytes]:
    lines=_past()
    files=_previous(game)
    source=files["PairTrial.lua"]
    if source!=(PREVIOUS/"PairTrial.lua").read_bytes() or hashlib.sha256(source.partition(b"\n")[2]).hexdigest()!=_SESSION:
        raise ValueError("different parent controller")
    files["HostGame.lua"]=_once(files["HostGame.lua"],b"Lab130_43be6db2e5ff5edd",
                                 f"Lab142_{SAVE_SHA[:16]}".encode())
    body=_accepted(_joined(source)).partition(b"\n")[2]
    start=body.index(b"local decode94=(function()")
    end=body.index(b"local function sameMenu94(",start)
    body=body[:start]+_pages(lines,141,_SESSION,_HANDS)+b"\n"+body[end:]
    for before,after in (
        (b"turn<130 or turn>151",b"turn<142 or turn>151"),
        (b"trial.rounds=21\ntrial.turn=130",b"trial.rounds=9\ntrial.turn=142"),
        (b"GetCurrentGameTurn()~=130",b"GetCurrentGameTurn()~=142"),
        (b"seat==0 and 6 or 9",b"seat==0 and 5 or 8"),
        (b"1371549840 or 1191375486",b"292649573 or 1861359492"),
        (b'tech.TechnologyType~="TECH_MILITARY_SCIENCE"',b'tech.TechnologyType~="TECH_SCIENTIFIC_THEORY"'),
        (b'civic.CivicType~="CIVIC_COLONIALISM"',b'civic.CivicType~="CIVIC_NATURAL_HISTORY"'),
        (b"volley.choose(0,130)",b"volley.choose(0,142)"),
        (b"local start=130",b"local start=142"),
        (b"(not pending or pending.kind==\"move\")",b'(not pending or pending.kind=="move" or pending.kind=="skip")'),
        (b"quick and 0.06 or 0.25",b"quick and 0.015 or 0.25"),
        (b"local memory={{hits={}},{hits={}}}",_prior(game,lines))):
        body=_once(body,before,after)
    pos=body.index(b"-- A hotseat save may first report turn")
    body=body[:pos]+body[pos:].replace(b"129",b"141").replace(b"130",b"142")
    marker=b"return {sample=sample,choose=choose}\n\nend)()\nlocal scout,allowed,openLand="
    march=(b"local allow=(function()\nlocal enabled="+str(enabled).lower().encode()+b"\n"+
           (CLIENT/"lab_march82.lua").read_bytes()+b"\nend)()\n")
    body=_once(body,marker,march+marker.replace(b"choose=choose}",b"choose=choose,allow=allow}"))
    marker=b"    local args=allowed(seat,u,first,true)\n    if not args then return end"
    body=_once(body,marker,marker+b"\n    if not route81.allow(u,plots[2],goal,arrival) then return end")
    files["PairTrial.lua"]=f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body
    return files


def _paired(game: Path,enabled: bool) -> dict[str,bytes]:
    """两条路线用相同的第 70 版伤害范围与第 71 版双解检查。"""
    files=_wide(_build(game,enabled))
    files["PairTrial.lua"]=_seal(_interval(files["PairTrial.lua"].partition(b"\n")[2]))
    return files
