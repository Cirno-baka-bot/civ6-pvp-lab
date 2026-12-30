"""独立离线实验脚本，仅在规则、模型和上版控制器一致时生成。"""
import hashlib
import json
from pathlib import Path

from client.lab_branch68 import _seal
from client.lab_branch94 import CLIENT, _once
from client.lab_buy73 import _certain, _certain73
from client.lab_pursuit74 import _verify

_MODEL=CLIENT.parent/"runs/pursuit-74.json"
_HASH="ab229460e8995fb5387e389b685f8f745325761a8718e1feceebb8fcb0fa0019"
_FOG=_MODEL.with_name("pursuit-fog-74.json")
_FOG_HASH="2045d8320d23f8f2cad178ce9a9a5da9c3357f36d80cebecc5f6bb4f23ae2c57"


def _literal(nodes: list[list[int]]) -> bytes:
    return ("{"+",".join("{"+",".join(map(str,row))+"}" for row in nodes)+"}").encode()


def _module(raw: bytes) -> bytes:
    if hashlib.sha256(raw).hexdigest()!=_HASH:
        raise ValueError("unexpected pursuit model")
    data=json.loads(raw)
    script=CLIENT/"lab_pursuit74.py"
    if not data["passed"] or data["source"]!=hashlib.sha256(script.read_bytes()).hexdigest():
        raise ValueError("unverified pursuit model")
    return _once((CLIENT/"lab_pursuit74.lua").read_bytes(),b"PURSUIT_TREE",_literal(data["tree"]))


def _both(fog: bytes) -> bytes:
    if hashlib.sha256(fog).hexdigest()!=_FOG_HASH:
        raise ValueError("unexpected fog policy")
    data=json.loads(fog)
    if (not data["passed"] or data["base"]!=_HASH
            or data["source"]!=hashlib.sha256((CLIENT/"lab_fog74.py").read_bytes()).hexdigest()):
        raise ValueError("unverified fog policy")
    return _once(_module(_MODEL.read_bytes()),b"FOG_TREE",_literal(data["tree"]))


def _policy() -> bytes:
    base=_certain((CLIENT/"lab_before73.lua").read_bytes())
    script=_once(base,b"    if hit.kill~=4294967296 then",b'''    local chase=hit.kill==4294967296
    local inputs,fog=pursuit.features(u,hit,move)
    if not gate() or Game.GetLocalPlayer()~=trial.seat or Game.GetCurrentGameTurn()~=trial.turn then
        return nil,"stale"
    end
    if inputs then
        chase=pursuit.choose(inputs,fog)
        print(table.concat({"Pursuit74",trial.turn,trial.seat,u:GetID(),hit.target,
            table.concat(inputs,","),chase and 1 or 0,fog and "fog" or "clear"},"|"))
    else
        print(table.concat({"PursuitSkip74",trial.turn,trial.seat,u:GetID(),hit.target},"|"))
    end
    if not chase then''')
    return b"local pursuit=(function()\n"+_both(_FOG.read_bytes())+b"\nend)()\n"+script


def _candidate74(game: Path) -> dict[str,bytes]:
    _verify(game)
    files=_certain73(game)
    body=files["PairTrial.lua"].partition(b"\n")[2]
    before=_certain((CLIENT/"lab_before73.lua").read_bytes())
    files["PairTrial.lua"]=_seal(_once(body,before,_policy()))
    return files
