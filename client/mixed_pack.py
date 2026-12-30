"""将两批留出验证通过的固定混编模型装入独立的双席实验包。"""
import hashlib
import json
from pathlib import Path

from client.train_mixed import _RUNS,_program,ROOT

_SHA="e490ccc9321aa0f08973dfed11a506762e255a517029d8545febfd33d65f21be"


def _module(game: Path) -> str:
    raw=(_RUNS/"mixed-59.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=_SHA:
        raise ValueError("mixed report changed")
    data=json.loads(raw)
    source=_program(game)
    if (data["source_sha256"]!=hashlib.sha256(source.encode()).hexdigest() or
            data["scope"]!="mixed-fire-window" or data["games"] or not data["passed"] or
            [r["start"] for r in data["holdouts"]]!=[310000000,320000000] or
            any(r["pairs"]!=8192 or r["score"]-r["half95"]<=0.5 for r in data["holdouts"])):
        raise ValueError("unverified mixed policy")
    selector=(ROOT/"client/mixed_rank.lua").read_text(encoding="utf8")
    weights: list[int]=data["weights"]
    if source.count(selector)!=1 or len(weights)!=8 or any(type(x) is not int or abs(x)>256 for x in weights):
        raise ValueError("mixed selector changed")
    return ("local mixedWeights={"+",".join(map(str,weights))+"}\n"+
            "local mixedRank=(function()\n"+selector+"\nend)()\n")
