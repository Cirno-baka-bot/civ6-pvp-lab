"""第 117 回合本地续局。只读 61c 的固定副本与上轮交接。"""
import hashlib
import json
from pathlib import Path

from client.lab_branch94 import CLIENT, MATCH, _compose, _once

PREVIOUS=MATCH.parents[1]/"local-61c/long"
SOURCE=PREVIOUS/"auto/AutoSave_0117.Civ6Save"
SAVE_SHA="65e850a194138b25e6a026411d1a7b418de8d292f6091adc75e2f3db3d6c8f18"
_SESSION="703d4ef65a095dd13360269ad7b99180f47807bc2d410498b52ffc137901b20c"
_OPTION="2949132|4915228|612|UNIT_CROSSBOWMAN|UNIT_BOMBARD|25|78|43|42|1|1|336|32|-"


def _memory116(lines: list[str]) -> bytes:
    hands=((4006,6,"933cb34634e57450a7675258ab09b26f5d50d5a917c0f702a18ceba2688a32d1"),
           (4182,10,"1d83d3c5a2bae0e1f9c02f0cf9ace62bd1040bee4dea611c5179470275190ef1"))
    return _pages(lines,116,_SESSION,hands)


def _pages(lines: list[str],turn: int,session: str,hands: tuple[tuple[int,int,str],...]) -> bytes:
    chunks=[b"local decode94=(function()",(CLIENT/"read_memory.lua").read_bytes(),
            b"end)()",b"local function read94(id)"]
    for seat,(seq,count,digest) in enumerate(hands):
        end=lines.index(f"PairTrial: PAIR5|{seq}|{turn}|{seat}|end_requested")
        pages=[line.removeprefix("PairTrial: ") for line in lines[end-count:end]]
        if hashlib.sha256("\n".join(pages).encode()).hexdigest()!=digest:
            raise ValueError(f"wrong turn {turn} hand")
        data=",".join(json.dumps(page) for page in pages)
        chunks.append((f'if id=={seat} then return decode94({{{data}}},"{session}",{turn},'
                       f'{seat},{seq},captureMemory) end').encode())
    chunks.append(b'error("no seat") end')
    return b"\n".join(chunks)


def _resume117(game: Path) -> dict[str,bytes]:
    source=(PREVIOUS/"PairTrial.lua").read_bytes()
    if (hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SAVE_SHA
            or hashlib.sha256(source).hexdigest()!="da2d23f97e32def151ab361374003d4d365a79df3ea90551ee4a27365bfd6a35"
            or hashlib.sha256(source.partition(b"\n")[2]).hexdigest()!=_SESSION):
        raise ValueError("unexpected turn 117 source")
    lines=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    if [s.split("|",3)[3] for s in lines if s.startswith("PairTrial: ShotOption59|4186|")]!=[_OPTION]:
        raise ValueError("unexpected opening menu")
    resume=(CLIENT/"lab_resume94.lua").read_bytes()
    for old,new in ((b"GetCurrentGameTurn()~=94",b"GetCurrentGameTurn()~=117"),
                    (b"and 5 or 7",b"and 6 or 9"),
                    (b"1470971315 or 1382270172",b"2066440335 or 1664646213"),
                    (b"TECH_GUNPOWDER",b"TECH_SIEGE_TACTICS"),
                    (b"CIVIC_HUMANISM",b"CIVIC_MERCANTILISM"),
                    (b"volley.choose(0,94)",b"volley.choose(0,117)")):
        resume=_once(resume,old,new)
    files=_compose(game,117,_memory116(lines),[_OPTION],resume)
    files["HostGame.lua"]=_once(files["HostGame.lua"],b"Lab94_9ca746fecf03d9f1",
                                f"Lab117_{SAVE_SHA[:16]}".encode())
    return files
