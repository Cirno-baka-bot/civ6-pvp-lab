"""在独立的同局面对照上，分开复核增加备选与重新训练的效果。"""
import hashlib
import json
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from client.lab_escape75 import _Menu, _Tree, _draw, _predict, _rules, _score
from client.lab_pack74 import _MODEL, _FOG, _both

_TRAINED=_MODEL.with_name("escape-75.json")
_DIGEST="28229d9902994d5537e7adecc0cf427ae6588c6c50dd7c7d9df3ef9fe93ab402"


def _trees() -> dict[str,_Tree]:
    raw=_TRAINED.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=_DIGEST:
        raise ValueError("unrecognized model")
    data=json.loads(raw)
    source=Path(__file__).with_name("lab_escape75.py")
    if data["source"]!=hashlib.sha256(source.read_bytes()).hexdigest():
        raise ValueError("changed training source")
    return data["models"]


def _gap(deltas: list[float]) -> dict[str,float]:
    return dict(mean=round(mean(deltas),6),twice_se=round(2*stdev(deltas)/sqrt(len(deltas)),6))


def _confirm(game: Path) -> dict[str,object]:
    _rules(game)
    _both(_FOG.read_bytes())
    models=_trees()
    summary: dict[str,object]={}
    for name in ("clear","fog"):
        old=json.loads((_FOG if name=="fog" else _MODEL).read_bytes())["tree"]
        rows=_draw(75300,65536,name=="fog",False)
        def gains(r: _Menu) -> tuple[float,float]:
            a,b=r.original,r.safer
            original=a.attack if _predict(old,a.features) else a.march
            expanded=b.attack if _predict(old,b.features) else b.march
            refit=b.attack if _predict(models[name],b.features) else b.march
            return expanded.net-original.net,refit.net-expanded.net
        menu,fit=(_gap(list(v)) for v in zip(*(gains(r) for r in rows),strict=True))
        selected="original"
        if menu["mean"]>menu["twice_se"]:
            selected="refit" if fit["mean"]>fit["twice_se"] else "expanded"
        summary[name]=dict(original=_score(rows,old,False),expanded=_score(rows,old,True),
                           refit=_score(rows,models[name],True),menu=menu,fit=fit,selected=selected)
    return dict(seed=75300,count=65536,model=_DIGEST,summary=summary)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_confirm(parser.parse_args().game),indent=2))
