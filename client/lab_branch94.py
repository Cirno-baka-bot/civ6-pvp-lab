"""第 94 回合本机分支实验。只生成内存文件，不安装或启动。"""
import hashlib
import json
import re
from pathlib import Path

from client.first_trial import BODY, _reference
from client.lab_audit94 import _verified_menu
from client.lab_probe94 import CLIENT, MATCH, _probe
from seat_archive import _collect


def _once(data: bytes,old: bytes,new: bytes) -> bytes:
    if not old or data.count(old)!=1:
        raise ValueError("unexpected checkpoint script")
    return data.replace(old,new)


def _preview(game: Path) -> dict[str,bytes]:
    """用原始第 59 版选择器预览全部候选，同时采集换人前后读数。"""
    files=_probe(game)
    archive=_reference()[BODY]
    prefix,marker,_=archive.partition(b"-- Both isolated trials share")
    if not marker or b"local volley=" not in prefix or b"mixedRank" not in prefix or b"RequestOperation" in prefix:
        raise ValueError("unverified selector")
    panel=files["PlayerChange.lua"]
    food=_once((CLIENT/"lab_food.lua").read_bytes(),b"or GameConfiguration.IsSavedGame()",
               b"or GameConfiguration.IsSavedGame()~=true")
    files["PlayerChange.lua"]=panel+b"\n"+food
    _,marker,suffix=files["PairTrial.lua"].partition(b"local duel=(function()")
    if not marker:
        raise ValueError("missing preview context")
    script=prefix+b"\n"+(CLIENT/"lab_quit94.lua").read_bytes()+b"\n"+marker+suffix
    stop=b'print("Lab94|stop|"..reason)'
    script=_once(script,stop,stop+b'\n    if reason=="preview" then close94() end')
    finish=b'return finish94("preview")'
    files["PairTrial.lua"]=_once(script,finish,b'''for i,row in ipairs(shot.options) do
        print("Lab94|option|"..i.."|"..row)
    end
    return finish94("preview")''')
    return files


def _memory() -> bytes:
    session=json.loads((MATCH/"seats.json").read_bytes())["session"]
    history=(MATCH/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    hands=_collect(history,session,93)[-2:]
    expected=("6f7a20439a8fbd8ef77be2259467e64bd9eae574f9603104a5361dbff5d4f337",
              "ba4c4379b3c5cd29c153964d974f6b5b46919330a19affb1bc935818b8c1fd8b")
    chunks=[b"local decode94=(function()",(CLIENT/"read_memory.lua").read_bytes(),
            b"end)()",b"local function read94(id)"]
    for seat,hand in enumerate(hands):
        if (hand.turn!=93 or hand.seat!=seat or hand.sequence!=(10359,10489)[seat]
                or hashlib.sha256("\n".join(hand.pages).encode()).hexdigest()!=expected[seat]):
            raise ValueError("wrong checkpoint hand")
        pages=",".join(json.dumps(page) for page in hand.pages)
        chunks.append((f'if id=={seat} then return decode94({{{pages}}},"{session}",93,'
                       f'{seat},{hand.sequence},captureMemory) end').encode())
    chunks.append(b'error("no seat") end')
    return b"\n".join(chunks)


def _menu(options: list[str]) -> bytes:
    data=",".join(json.dumps(row) for row in options)
    return (f"local function sameMenu94(rows) local expected={{{data}}}\n"
            "if #rows~=#expected then return false end\n"
            "for i,v in ipairs(expected) do if rows[i]~=v then return false end end return true end").encode()


def _resume(game: Path) -> dict[str,bytes]:
    """从固定的原局副本恢复两边第 93 回合记忆，使用第 59 版决策。"""
    return _compose(game,94,_memory(),_verified_menu(),(CLIENT/"lab_resume94.lua").read_bytes())


def _stop_turn(turn: int) -> int:
    if turn in (94,117,130,142):
        return 151
    if turn in (151,173,186):
        return 201
    if turn in (201,241):
        return 301
    raise ValueError("unverified checkpoint")


def _compose(game: Path,turn: int,memory: bytes,options: list[str],resume: bytes) -> dict[str,bytes]:
    stop=_stop_turn(turn)
    if stop<=turn:
        raise ValueError("unverified checkpoint")
    def template(name: str) -> bytes:
        # Only the standalone turn numbers change. Preserve identifiers and map seeds.
        code=(CLIENT/name).read_bytes()
        if name=="lab_quit94.lua":
            code=_once(code,b"turn>151",f"turn>{stop}".encode())
        return re.sub(rb"\b9[34]\b",lambda m:str(turn+int(m[0])-94).encode(),code)
    files=_preview(game)
    files["PlayerChange.lua"]=_once(files["PlayerChange.lua"],b"if seat~=0 or turn~=94 then return end",
        f"if (seat~=0 and seat~=1) or turn<{turn} or turn>{stop} then return end".encode())
    archived=_reference()[BODY]
    guest=(CLIENT/"duo_guest.lua").read_bytes()
    if not archived.endswith(guest) or (CLIENT/"seat_memory.lua").read_bytes() not in archived:
        raise ValueError("unexpected guest or memory format")
    head=archived.removesuffix(guest).split(b"\n",1)[1]
    head=_once(head,b"trial.rounds=150",f"trial.rounds={stop-turn}\ntrial.turn={turn}".encode())
    head=_once(head,b"GameConfiguration.IsSavedGame()~=false",b"GameConfiguration.IsSavedGame()~=true")
    guest=_once(guest,b"local start=GameConfiguration.GetStartTurn()",f"local start={turn}".encode())
    if turn in (117,130,142,151,173,186,201,241):
        guest=(CLIENT/"lab_budget.lua").read_bytes()+b"\n"+guest
        guest=_once(guest,b"    commandCount=0",b'''    commandCount=0
    local units
    commandLimit,units=handLimit(Players[trial.seat],trial.seat)
    if not commandLimit then return finish("refuse|budget") end
    print(table.concat({"LabLimit",trial.turn,trial.seat,units,commandLimit},"|"))''')
        guest=_once(guest,b"if commandCount>=64 then",b"if commandCount>=commandLimit then")
    if turn in (130,142,151,173,186,201,241):
        guest=b"local clearExit=(function()\n"+(CLIENT/"lab_clear_exit.lua").read_bytes()+b"\nend)()\n"+guest
        marker=b"    local u=p:GetUnits():GetFirstReadyUnit()"
        guest=_once(guest,marker,b'''    expected.cleared=expected.cleared or {}
    local exit,helper,blocked,problem=clearExit(p,view,expected.cleared)
    if problem then return finish("refuse|"..problem) end
    if exit then
        expected.cleared[blocked]=true
        print(table.concat({"ClearExit",trial.turn,trial.seat,blocked,helper:GetID(),exit.id},"|"))
        return directUnit(helper,exit,view)
    end
'''+marker)
        mark=b"local function attack(p)"
        head=_once(head,mark,(CLIENT/"lab_city_trace.lua").read_bytes()+b"\n"+mark)
        point=b"        if ready(u) and u:GetAttacksRemaining()>0 then"
        campaign=b"local campaign=(function()"
        first,sep,tail=head.partition(campaign)
        if not sep:
            raise ValueError("missing campaign")
        gain=b"    local gain=math.min(hp,hit)+math.min(wall,breach)"
        tail=_once(tail,gain,gain+b'''
    if not ranged then
        print(table.concat({"CityPreview",trial.turn,trial.seat,u:GetID(),id,hp,wall,hit,breach,loss,left},"|"))
    end''')
        head=first+sep+_once(tail,point,b"        traceCity(u)\n"+point)
    guest=_once(guest,b'if state=="closed" and not p:IsTurnActiveComplete() then return end',
                b'if state=="closed" and (GameConfiguration.IsPaused() or not p:IsTurnActiveComplete()) then return end')
    guest=_once(guest,b"ContextPtr:ClearUpdate()",b"ContextPtr:ClearUpdate()\n    close94()")
    guest=_once(guest,b"seatState=memory[trial.seat]",b'''if turnCount<2 then
        local restored,seed=resume94(trial.seat)
        if not restored then return finish("refuse|checkpoint") end
        memory[trial.seat],productionSeeds[trial.seat]=restored,seed
    end
    seatState=memory[trial.seat]''')
    body=b"\n".join([template("lab_quit94.lua"),b"local function start94()",head,
                     memory,_menu(options),resume,guest,b"end",template("lab_enter94.lua")])
    files["PairTrial.lua"]=f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body
    return files
