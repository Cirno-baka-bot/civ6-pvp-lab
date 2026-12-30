"""导出数值表和首击排序器，不修改已有近战包或任何游戏目录。"""
import hashlib
import json
import math
from pathlib import Path

from client.train_volley import ROOT, source
from code_probe import DLL_SHA256, MOD_DIGESTS, Q
from volley_fit import rolls


def lua_rank(weights: list[float]) -> str:
    return _selector(weights,False)


def _interval_rank(code: bytes) -> bytes:
    """两种战力差均匹配时，按较低一组的有效伤害保守排序。"""
    marker=b"        if r.delta < -16 or r.delta>10 then inside=false end"
    if code.count(marker)!=1:
        raise ValueError("unexpected volley selector")
    return code.replace(marker,marker+b"\n        if r.upper then inside,exchange=false,false end")


def _selector(weights: list[float],paired: bool) -> str:
    if (not isinstance(weights,list) or len(weights) not in (15,19) or
            any(type(w) not in (float,int) or not math.isfinite(w) or abs(w)>100 for w in weights)):
        raise ValueError("invalid ranged weights")
    lines=["local weights={"+",".join(map(str,weights))+"}",
           "local freq={"+",".join(str(w) for _,w in rolls(0))+"}","local damage={"]
    for d in range(-20,21):
        lines.append(f"[{d}]={{"+",".join(str(v) for v,_ in rolls(d*Q))+"},")
    rank=(ROOT/"client/volley_rank.lua").read_text(encoding="utf8")
    if not paired:
        lines.extend(["}","local selectShot=(function()",rank,"end)()"])
    else:
        if len(weights)!=19:
            raise ValueError("paired trial needs the qualified last-shot model")
        lines.extend(["}","local function makeSelector(weights)",rank,"end",
                      "local baseline={} for i=1,15 do baseline[i]=weights[i] end",
                      "local selectors={[trial.shotSeat]=makeSelector(weights),[1-trial.shotSeat]=makeSelector(baseline)}",
                      "local function selectShot(rows) return selectors[trial.seat](rows) end"])
    return "\n".join(lines)


def lua_module(weights: list[float]) -> str:
    return lua_rank(weights)+"\n"+(ROOT/"client/volley_guest.lua").read_text(encoding="utf8")


def paired_module(weights: list[float]) -> str:
    return _selector(weights,True)+"\n"+(ROOT/"client/volley_guest.lua").read_text(encoding="utf8")


def verified_weights(game: Path,path: Path) -> list[float]:
    data=json.loads(path.read_text(encoding="utf8"))
    if data.get("scope")=="ranged-regret":
        from client.refine_volley import refined_source
        script=refined_source(game)
    elif data.get("scope")=="ranged-first-choice":
        script=source(game)
    else:
        raise ValueError("unknown ranged model")
    if (data.get("source_sha256")!=hashlib.sha256(script).hexdigest()
            or data.get("dll")!=DLL_SHA256 or data.get("mods")!=MOD_DIGESTS):
        raise ValueError("unknown ranged training inputs")
    weights: list[float]=data["weights"]
    if not isinstance(weights,list) or len(weights)!=15:
        raise ValueError("expected original ranged weights")
    lua_rank(weights)
    return weights
