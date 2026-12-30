"""在计算虚拟机独立训练一个最易出错首击的排序候选。"""
import argparse
from pathlib import Path

from client.train_volley import ROOT, _source, _train


def refined_source(game: Path) -> bytes:
    return _source(game,(ROOT/"volley_refine.py").read_text(encoding="utf8"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    _train(refined_source(args.game),args.target)
