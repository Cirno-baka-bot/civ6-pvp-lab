"""离线核对推荐图连续回合初档。双方信息限赛后审计。"""
import argparse
from collections import Counter
from collections.abc import Iterator
import json
from pathlib import Path

from client.live_summary import _verify_save
from code_probe import verify_inputs
from saves import read_match, unpack
from state_probe import _catalog, _parse, _State


def _states(folder: Path,catalog: dict[int,str]) -> Iterator[_State]:
    turns=[int(s.split("|")[2]) for s in
           (folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
           if s.startswith("PairTrial: PAIR5|") and s.endswith("|0|start")]
    paths=sorted((folder/"auto").glob("AutoSave_*.Civ6Save"))
    if not turns or turns!=list(range(1,len(paths)+1)):
        raise ValueError("turn starts and save count differ")
    read_match(folder/"auto")
    for path in paths:
        blob=path.read_bytes()
        _verify_save(blob,True)
        yield _parse(unpack(blob)[1],catalog,side=40)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folders",type=Path,nargs="+")
    args=parser.parse_args()
    verify_inputs(args.game)
    catalog=_catalog(args.game)
    for folder in args.folders:
        total: Counter[str]=Counter()
        for state in _states(folder,catalog):
            total.update(turns=1,cities=len(state.cities),districts=len(state.districts),units=len(state.units))
        print(json.dumps(dict(folder=str(folder),**total),ensure_ascii=False))
