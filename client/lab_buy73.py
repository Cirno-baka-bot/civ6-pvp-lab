"""同档更换步兵购买城市的决策，沿用第 72 版的单笔下单和十回合限制。"""
import hashlib
import json
from pathlib import Path

from client.lab_branch68 import _seal
from client.lab_branch94 import CLIENT, _once
from client.lab_branch241 import _interval
from client.lab_gold72 import _buy72

MODEL=CLIENT.parent/"runs/contact-73.json"


def _weights() -> list[int]:
    raw=MODEL.read_bytes()
    if hashlib.sha256(raw).hexdigest()!="3a7cf1406fcd0c75ae2852e5ea67ddc0bb3ed0bb87d55ff5ddd81d3d1a2c5d25":
        raise ValueError("unexpected contact model")
    data=json.loads(raw)
    if not data["passed"] or data["source"]!=hashlib.sha256((CLIENT/"lab_contact73.py").read_bytes()).hexdigest():
        raise ValueError("unverified contact model")
    return data["weights"]


def _selector() -> bytes:
    literal="{"+",".join(map(str,_weights()))+"}"
    return _once((CLIENT/"lab_contact73.lua").read_bytes(),b"CONTACT_WEIGHTS",literal.encode())


def _order() -> bytes:
    old=(CLIENT/"lab_buy72.lua").read_bytes()
    begin=old.index(b"    local target\n")
    end=old.index(b"    if not target or",begin)
    body=old[:begin]+b"    local target=selectCity73(p,trial.seat,menu)\n"+old[end:]
    body=_once(body,b" or target.city:GetID()~=65536",b"")
    body=_once(body,b"if tail or locked+",b"if tail or locked~=40 or locked+")
    begin=body.index(b"    -- Same capital")
    end=body.index(b"    if (gold~=",begin)
    body=body[:begin]+body[end:]
    body=_once(body,b"(stock~=target.stock and stock~=expectedStock)",
               b"(stock%1~=0 or stock>target.stock or stock<target.stock-target.cost)")
    body=_once(body,b" or stock~=expectedStock then return end",b''' or stock==target.stock then return end
    local state=table.concat({added:GetID(),added:GetX(),added:GetY(),stock,gold},",")
    if not before.seen then before.seen=state;before.at=elapsed;return end
    if state~=before.seen then return finish("refuse|buy_unstable") end
    if elapsed-before.at<1 then return end''')
    return b"local selectCity73=(function()\n"+_selector()+b"\nend)()\n"+body


def _buy73(game: Path) -> dict[str,bytes]:
    files=_buy72(game)
    body=files["PairTrial.lua"].partition(b"\n")[2]
    files["PairTrial.lua"]=_seal(_once(body,(CLIENT/"lab_buy72.lua").read_bytes(),_order()))
    return files


def _before73(game: Path) -> dict[str,bytes]:
    files=_buy73(game)
    body=files["PairTrial.lua"].partition(b"\n")[2]
    marker=b"local function active()"
    head=(CLIENT/"lab_before73.lua").read_bytes()
    body=_once(body,marker,b"local before73=(function()\n"+head+b"\nend)()\n"+marker)
    call=b"        action,source=campaign.move(p,seatState)"
    body=_once(body,call,call+b'''
        if action then
            local checked,why=before73(source,action)
            if not checked then return finish("refuse|before_"..why) end
            action=checked
        end''')
    files["PairTrial.lua"]=_seal(body)
    return files


def _second73(game: Path) -> dict[str,bytes]:
    """保留先判近战的分支，启用第 71 版远程伤害上下界。"""
    files=_before73(game)
    files["PairTrial.lua"]=_seal(_interval(files["PairTrial.lua"].partition(b"\n")[2]))
    return files


def _certain(code: bytes) -> bytes:
    marker=b'    print(table.concat({"Before73"'
    return _once(code,marker,b'''    if hit.kill~=4294967296 then
        print(table.concat({"Pass73",trial.turn,trial.seat,u:GetID(),u:GetX(),u:GetY(),
            move.x,move.y,hit.x,hit.y,hit.target,hit.kill,hit.loss},"|"))
        return move
    end
'''+marker)


def _certain73(game: Path) -> dict[str,bytes]:
    files=_second73(game)
    files["PairTrial.lua"]=_seal(_certain(files["PairTrial.lua"].partition(b"\n")[2]))
    return files
