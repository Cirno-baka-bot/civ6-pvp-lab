"""历史假设对照。两种分布均与本机 XP2 静态分析冲突，当前实验见 code_probe.py。"""

import argparse
from collections import Counter
from math import ceil, exp, floor
from pathlib import Path
from random import Random

BASE = 24
EXTRA = 12
SCALE = 0.04
RIVER_DEFENSE = 5
WARRIOR = 20
MAX_HP = 100
WOUNDED = 10

type Distribution = dict[int, float]


def strengths(crossing: bool) -> tuple[int, int]:
    """固定样例：100 HP 勇士攻击平地上 80 HP 勇士，无其他加成。"""
    penalty = (MAX_HP - 80) * WOUNDED // MAX_HP
    return WARRIOR, WARRIOR - penalty + (RIVER_DEFENSE if crossing else 0)


def damage_range(delta: int) -> tuple[float, float]:
    """给定造成伤害方减承伤方的战力差，返回连续模型取整前的范围。"""
    factor = exp(SCALE * delta)
    low, high = BASE * factor, (BASE + EXTRA) * factor
    if low < 1 or high > MAX_HP:
        raise ValueError("仅研究不涉及最低伤害与满血斩杀的范围")
    return low, high


def distribution(delta: int) -> Distribution:
    """按每个整数区间与连续均匀分布的重叠长度求概率。"""
    low, high = damage_range(delta)
    return {
        n: (min(high, n + 1) - max(low, n)) / (high - low)
        for n in range(floor(low), ceil(high))
    }


def integer_alternative(delta: int) -> Distribution:
    """敏感性对照，假设抽到 24 到 36 的每个整数等可能，含两端。"""
    damage_range(delta)
    counts = Counter(floor(n * exp(SCALE * delta)) for n in range(BASE, BASE + EXTRA + 1))
    return {n: count / (EXTRA + 1) for n, count in counts.items()}


def sample(delta: int, rng: Random, trials: int) -> Distribution:
    """独立生成连续基础伤害并向下取整，用频率核对解析结果。"""
    if trials < 1:
        raise ValueError("抽样次数必须为正")
    damage_range(delta)
    factor = exp(SCALE * delta)
    counts = Counter(floor((BASE + EXTRA * rng.random()) * factor) for _ in range(trials))
    return {n: count / trials for n, count in counts.items()}


def report(seed: int, trials: int) -> str:
    """比较两种抽样假设，按承伤方列出完整概率。"""
    rng = Random(seed)
    lines = [
        "# 历史假设对照（已被 XP2 代码核查否定，禁止用于训练）", "",
        f"每种情况每个方向抽样 {trials:,} 次，种子 {seed}。攻方 100 HP，守方 80 HP，守方平地。",
        "主模型为连续均匀抽样后缩放、向下取整。整数对照抽取 24 至 36（含两端）。",
        "概率来自假设模型，未用游戏逐击数据校准。各方向单独统计。", "",
        "|条件|攻方力|守方力|扣血方|模型|平均扣血|扣血至少 30 的概率|",
        "|---|---:|---:|---|---|---:|---:|",
    ]
    detail: list[str] = []
    for crossing in (True, False):
        name = "渡河" if crossing else "无河"
        attack, defense = strengths(crossing)
        for side, delta in (("守方", attack - defense), ("攻方", defense - attack)):
            theory = distribution(delta)
            measured = sample(delta, rng, trials)
            discrete = integer_alternative(delta)
            for model, pmf in (("连续解析", theory), ("连续抽样", measured), ("整数对照", discrete)):
                avg = sum(n * p for n, p in pmf.items())
                tail = sum(p for n, p in pmf.items() if n >= 30)
                lines.append(f"|{name}|{attack}|{defense}|{side}|{model}|{avg:.4f}|{tail:.4%}|")
            detail.extend(["", f"## {name}，{side}扣血", "",
                           "|扣血|连续解析|连续抽样|整数对照|", "|---:|---:|---:|---:|"])
            for n in sorted(theory.keys() | measured.keys() | discrete.keys()):
                detail.append(f"|{n}|{theory.get(n, 0):.4%}|{measured.get(n, 0):.4%}|"
                              f"{discrete.get(n, 0):.4%}|")
    return "\n".join(lines + detail) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="可选，新建 Markdown 报告")
    args = parser.parse_args()
    result = report(seed=20261227, trials=1_000_000)
    if args.out is None:
        print(result)
    else:
        try:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("x", encoding="utf-8") as file:
                file.write(result)
        except OSError as exc:
            parser.error(str(exc))
