"""将已冻结权重导出为一个离线 Lua 选择函数，不安装或加载 Mod。"""

import argparse
from pathlib import Path

from train_melee import _load


def _export(model: Path, target: Path) -> None:
    weights = _load(model)
    template = Path(__file__).with_name("melee_policy.lua").read_text(encoding="utf8")
    marker = "--[[WEIGHTS]]"
    if template.count(marker) != 1:
        raise ValueError("模型占位符数量异常")
    with target.open("x", encoding="utf8") as f:
        f.write(template.replace(marker, ", ".join(map(repr, weights))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    _export(args.model, args.target)
