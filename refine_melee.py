"""同局换边比较相反的参数扰动。独立选模并在未用过的局面中评估。"""

import argparse
from concurrent.futures import ProcessPoolExecutor
import math
from pathlib import Path
from random import Random

from code_probe import verify_inputs
from melee import Vector, _ZERO
from train_melee import _interval, _load, _paired, _save, _WORKERS

_ROUNDS = (0, 32, 96, 192, 320)
_DIRECTIONS = 32
_PAIRS = 96
_START = 1 << 35
_SELECT = 1 << 38
_HOLDOUT = 1 << 41
_KINDS = ("常规", "更大且稀疏", "相同阵容")


def _normalized(weights: Vector) -> Vector:
    scale = math.sqrt(math.sumprod(weights, weights) / len(weights))
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("权重无法归一化")
    return tuple(x / scale for x in weights)


def _step(current: Vector, momentum: Vector, generation: int,
          pool: ProcessPoolExecutor) -> tuple[Vector, Vector]:
    rng = Random(generation + 8901)
    noise = [tuple(rng.gauss(0, 1) for _ in current) for _ in range(_DIRECTIONS)]
    decay = 1 / math.sqrt(1 + generation / 45)
    sigma = 0.22 * decay
    jobs: list[tuple[Vector, Vector, int, int, int]] = []
    for d, direction in enumerate(noise):
        offset = _START + (generation * _DIRECTIONS + d) * _PAIRS
        plus = tuple(w + sigma*r for w, r in zip(current, direction, strict=True))
        minus = tuple(w - sigma*r for w, r in zip(current, direction, strict=True))
        jobs.append((plus, minus, offset, _PAIRS, -1))
    diffs = [a+b-_PAIRS for a, b, _ in pool.map(_paired, jobs)]
    gradient = tuple(math.sumprod(row, diffs) for row in zip(*noise, strict=True))
    if not any(gradient):
        return current, momentum
    velocity = tuple(0.80*m + 0.20*g for m, g in zip(momentum, _normalized(gradient), strict=True))
    candidate = tuple(w + 0.16*decay*v for w, v in zip(current, velocity, strict=True))
    return _normalized(candidate), velocity


def _train(seed: Vector, out: Path, pool: ProcessPoolExecutor) -> list[Vector]:
    history = [_save(out / "round-0.json", seed)]
    current, momentum = _normalized(seed), _ZERO
    for generation in range(_ROUNDS[-1]):
        current, momentum = _step(current, momentum, generation, pool)
        if generation+1 in _ROUNDS:
            history.append(_save(out / f"round-{generation+1}.json", current))
            print("已完成换边训练轮数", generation+1, flush=True)
    return history


def _evaluate(pool: ProcessPoolExecutor, out: Path, history: list[Vector]) -> None:
    pairs = [(i, j) for i in range(len(history)) for j in range(i)]
    scores = [0] * len(history)
    jobs = [(history[i], history[j], _SELECT, 2400, -1) for i, j in pairs]
    for (i, j), (a, b, _) in zip(pairs, pool.map(_paired, jobs), strict=True):
        scores[i] += a+b
        scores[j] += 4800-a-b
    idx = max(range(len(history)), key=scores.__getitem__)
    best = _save(out / "policy.json", history[idx])
    lines = ["# 第二轮近战策略评估", "",
             f"从首轮冻结策略继续，新增 {_ROUNDS[-1]*_DIRECTIONS*_PAIRS*2:,} 局。"
             "仅使用同一局面交换先后手后的净胜局更新权重。", "",
             "|轮数|独立验证胜局|验证局数|", "|---:|---:|---:|"]
    lines += [f"|{t}|{score}|{4800*(len(history)-1)}|" for t, score in zip(_ROUNDS, scores, strict=True)]
    lines += ["", f"冻结第 {_ROUNDS[idx]} 轮。每行 10,000 个新局面、各换边一次，共 20,000 局。",
              "区间按局面配对计算，正态近似 95%。各对手共用同一组局面。", "",
              "|局面|对手|先手胜|后手胜|双胜局面|总胜率|区间|",
              "|---|---|---:|---:|---:|---:|"]
    opponents: list[tuple[str, Vector | None]] = [("随机", None), ("首轮冻结版", history[0])]
    if idx > 1:
        opponents.append((f"第 {_ROUNDS[idx-1]} 轮", history[idx-1]))
    for kind, label in enumerate(_KINDS):
        tasks = [(best, enemy, _HOLDOUT + kind*100000 + k*1000, 1000, kind)
                 for _, enemy in opponents for k in range(10)]
        results = list(pool.map(_paired, tasks))
        for j, (name, _) in enumerate(opponents):
            a, b, both = (sum(col) for col in zip(*results[j*10:j*10+10], strict=True))
            rate, lo, hi = _interval(a, b, both, 10000)
            lines.append(f"|{label}|{name}|{a}|{b}|{both}|{rate:.2%}|{lo:.2%}–{hi:.2%}|")
    lines += ["", "相同阵容指初始血量与战力逐项相同，接战与每次伤害仍有随机性。",
              "这些是合成近战测试。没有实机行动、城防、行军、整局胜负或真人表现的数据。"]
    with (out / "results.md").open("x", encoding="utf8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("seed", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    verify_inputs(args.game)
    seed = _load(args.seed)
    args.out.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=_WORKERS) as pool:
        history = _train(seed, args.out, pool)
        _evaluate(pool, args.out, history)


if __name__ == "__main__":
    main()
