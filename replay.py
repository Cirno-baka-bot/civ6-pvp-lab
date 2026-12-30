"""用两份冻结近战策略生成独立的本地 HTML 战报。"""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from melee import Vector, _Case, _Strike, _fight, _scenario
from train_melee import _load

_HERE = Path(__file__).resolve().parent


def _duel(first: Vector, second: Vector, seed: int = 10034) -> str:
    """双方镜像初始阵容并交换行动顺序，颜色始终跟随模型。"""
    base = _scenario(seed)
    army = base.forces[0]
    if len(army) != 4:
        raise ValueError("回放需要双方各四队")
    case = _Case((army, army), base.density, base.seed)
    games: list[dict[str, object]] = []
    for opening in (0, 1):
        trace: list[_Strike] = []
        pair = (first, second) if opening == 0 else (second, first)
        winner = _fight(case, pair, record=trace)
        actions = [asdict(x) | {"side": x.side ^ opening} for x in trace]
        games.append({"winner": winner ^ opening, "actions": actions})
    return json.dumps({"army": army, "games": games}, separators=(",", ":"))


def _build(runs: Path, output: Path) -> None:
    data = _duel(_load(runs / "melee-02/policy.json"), _load(runs / "melee-01/policy.json"))
    template = (_HERE / "replay.template.html").read_text(encoding="utf8")
    if template.count("__DUEL__") != 1:
        raise ValueError("缺少唯一回放数据位置")
    with output.open("x", encoding="utf8") as file:
        file.write(template.replace("__DUEL__", data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    _build(_HERE / "runs", args.output)
