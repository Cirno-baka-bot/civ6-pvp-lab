"""生成独立验证脚本。保留原版选择器处理不适用的菜单。"""
import hashlib
import json
from pathlib import Path

from client.lab_branch68 import _seal
from client.lab_branch94 import CLIENT, _once
from client.lab_confirm75 import _TRAINED, _trees
from client.lab_escape75 import _rules
from client.lab_pack74 import _FOG, _both, _candidate74, _literal, _policy

_REPORT=_TRAINED.with_name("escape-confirm-75.json")


def _scorer(report: bytes) -> bytes:
    if hashlib.sha256(report).hexdigest()!="1cb023ec6bdf281dc69c40c1ffd90c045a767f8c94ca0d5b6f441cf942b4bdf1":
        raise ValueError("unrecognized evaluation")
    data=json.loads(report)["summary"]
    if data["clear"]["selected"]!="expanded" or data["fog"]["selected"]!="refit":
        raise ValueError("different policy selection")
    raw=_FOG.read_bytes()
    return _once(_both(raw),_literal(json.loads(raw)["tree"]),_literal(_trees()["fog"]))


def _module() -> bytes:
    return (b"local scorer=(function()\n"+_scorer(_REPORT.read_bytes())+b"\nend)()\n"
            +(CLIENT/"lab_escape75.lua").read_bytes())


def _decision() -> bytes:
    prefix=b"local escape=(function()\n"+_module()+b"\nend)()\n"
    marker=b"    local chase=hit.kill==4294967296"
    return prefix+_once(_policy(),marker,b"""    local picked,reason=escape.decide(u,hit,move)
    if reason then return nil,reason end
    if picked then return picked end
"""+marker)


def _candidate75(game: Path) -> dict[str,bytes]:
    _rules(game)
    files=_candidate74(game)
    body=files["PairTrial.lua"].partition(b"\n")[2]
    files["PairTrial.lua"]=_seal(_once(body,_policy(),_decision()))
    return files
