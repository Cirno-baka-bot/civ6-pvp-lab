"""本机 CPU 自博弈。训练、选模、盲测分开，输出冻结的近战候选排序权重。"""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
from pathlib import Path
from random import Random
from statistics import mean

from code_probe import verify_inputs
from melee import Vector, _Case, _ZERO, _fight, _scenario, choose

_STEPS = (256, 4096, 16384, 81920)
_BATCH = 16
_WORKERS = 8
_VALID = 1 << 40
_TEST = 1 << 44
_SHIFT = 1 << 48
_VERSION = "visible-melee-v1"


class _Learner:
    def __init__(self) -> None:
        self.weights = _ZERO
        self.m = list(_ZERO)
        self.v = list(_ZERO)
        self.iterations = 0

    def update(self, reward_gradient: list[float]) -> None:
        self.iterations += 1
        t = self.iterations
        lr = 0.035 / math.sqrt(1 + t / 1500)
        rate = lr * math.sqrt(1 - 0.999**t) / (1 - 0.9**t)
        next_weights = list(self.weights)
        for k, value in enumerate(reward_gradient):
            g = value / _BATCH
            self.m[k] = 0.9 * self.m[k] + 0.1 * g
            self.v[k] = 0.999 * self.v[k] + 0.001 * g * g
            next_weights[k] += rate * self.m[k] / (math.sqrt(self.v[k]) + 1e-8)
        self.weights = tuple(next_weights)


def _train(job: int, steps: tuple[int, ...] = _STEPS) -> list[tuple[Vector, Vector]]:
    if (job not in range(_WORKERS) or not steps or steps != tuple(sorted(set(steps)))
            or any(n <= 0 or n % _BATCH or n >= 1 << 30 for n in steps)):
        raise ValueError("训练编号或局数无效")
    history: list[tuple[Vector, Vector]] = []
    learners = (_Learner(), _Learner())
    rng = Random(7654321 + job)
    for start in range(0, steps[-1], _BATCH):
        updates = [list(_ZERO), list(_ZERO)]
        for game in range(start, start + _BATCH):
            first = game % 2
            ids = (first, 1-first)
            policies = [learners[i].weights for i in ids]
            grads: list[list[float] | None] = [list(_ZERO), list(_ZERO)]
            if history and rng.random() < 0.3:
                frozen = rng.randrange(2)
                policies[frozen] = rng.choice(rng.choice(history))
                grads[frozen] = None
            result = _fight(_scenario((job << 30) + game),
                            (policies[0], policies[1]), (grads[0], grads[1]))
            for seat, grad in enumerate(grads):
                if grad is not None:
                    row = updates[ids[seat]]
                    reward = 1 if result == seat else -1
                    for k, value in enumerate(grad):
                        row[k] += reward * value
        for learner, update in zip(learners, updates, strict=True):
            learner.update(update)
        if start + _BATCH in steps:
            history.append((learners[0].weights, learners[1].weights))
    return history


def _pool(vectors: list[Vector]) -> Vector:
    return tuple(mean(col) for col in zip(*vectors, strict=True))


def _paired(job: tuple[Vector, Vector | None, int, int, int]) -> tuple[int, int, int]:
    """同一局面交换席位。-1 混合常规及相同阵容，0 常规，1 稀疏，2 相同阵容。"""
    challenger, opponent, start, count, kind = job
    if kind not in (-1, 0, 1, 2) or count < 1:
        raise ValueError("未知局面或局数无效")
    first = second = both = 0
    for i in range(count):
        case = _scenario(start+i, kind == 1)
        if kind == 2 or (kind == -1 and i % 2):
            army = case.forces[0]
            case = _Case((army, army), case.density, case.seed)
        a = _fight(case, (challenger, opponent)) == 0
        b = _fight(case, (opponent, challenger)) == 1
        first += a
        second += b
        both += a and b
    return first, second, both


def _load(path: Path) -> Vector:
    data = json.loads(path.read_text(encoding="utf8"))
    if data["format"] != _VERSION or not all(type(x) in (int, float) for x in data["weights"]):
        raise ValueError("近战模型格式不匹配")
    weights = tuple(data["weights"])
    choose([], weights)
    return weights


def _save(path: Path, weights: Vector) -> Vector:
    with path.open("x", encoding="utf8") as f:
        json.dump({"format": _VERSION, "weights": weights}, f, allow_nan=False)
    restored = _load(path)
    if restored != weights:
        raise ValueError("重载权重不一致")
    return restored


def _train_all(out: Path, pool: ProcessPoolExecutor) -> list[Vector]:
    jobs = list(pool.map(_train, range(_WORKERS)))
    checkpoints: list[Vector] = []
    for step, group in zip(_STEPS, zip(*jobs, strict=True), strict=True):
        vectors = [v for pair in group for v in pair]
        checkpoints.append(_save(out / f"step-{step}.json", _pool(vectors)))
    with (out / "individuals.json").open("x", encoding="utf8") as f:
        json.dump(jobs, f, allow_nan=False)
    return checkpoints


def _interval(first: int, second: int, both: int, n: int) -> tuple[float, float, float]:
    # 同一个局面换边的两局是一个独立样本。每个样本取 0、0.5 或 1。
    rate = (first + second) / (2*n)
    squares = both + (first + second - 2*both) / 4
    margin = 1.96 * math.sqrt(max(0, squares - n*rate**2) / (n * (n - 1)))
    return rate, max(0, rate-margin), min(1, rate+margin)


def _evaluate(out: Path, checkpoints: list[Vector], pool: ProcessPoolExecutor) -> None:
    n = 1600
    pairs = [(i, j) for i in range(len(checkpoints)) for j in range(i)]
    scores = [0] * len(checkpoints)
    validation = [(checkpoints[i], checkpoints[j], _VALID, n, 0) for i, j in pairs]
    for (i, j), (a, b, _) in zip(pairs, pool.map(_paired, validation), strict=True):
        scores[i] += a+b
        scores[j] += 2*n-a-b
    winner = max(range(len(scores)), key=scores.__getitem__)
    best = _save(out / "policy.json", checkpoints[winner])
    lines = ["# 普通近战排序盲测", "",
             f"{_WORKERS} 组各 {_STEPS[-1]:,} 局，共 {_WORKERS*_STEPS[-1]:,} 局训练。每组两个独立学习者。",
             "各阶段平均 16 份线性权重。单独验证集两两换边，按总胜局选模。", "",
             "|每组训练局数|验证胜局|验证局数|", "|---:|---:|---:|"]
    for step, score in zip(_STEPS, scores, strict=True):
        lines.append(f"|{step}|{score}|{2*n*(len(scores)-1)}|")
    lines += ["", f"冻结每组 {_STEPS[winner]:,} 局的合并模型。每行用 10,000 个未参与训练及选模的局面，每个局面各执一方。",
              "区间按局面配对，正态近似 95%。相同行组复用局面。", "",
              "|测试|对手|先手胜|后手胜|双胜局面|总胜率|区间|",
              "|---|---|---:|---:|---:|---:|---:|"]
    enemies: list[tuple[str, Vector | None]] = [("随机", None)]
    enemies.extend((f"{step} 局版", w) for step, w in zip(_STEPS, checkpoints, strict=True) if w != best)
    for label, start in (("常规", _TEST), ("更大且稀疏", _SHIFT)):
        jobs = [(best, enemy, start + k*1000, 1000, int(start == _SHIFT))
                for _, enemy in enemies for k in range(10)]
        results = list(pool.map(_paired, jobs))
        for i, (name, _) in enumerate(enemies):
            a, b, both = (sum(x) for x in zip(*results[10*i:10*i+10], strict=True))
            rate, lo, hi = _interval(a, b, both, 10000)
            lines.append(f"|{label}|{name}|{a}|{b}|{both}|{rate:.2%}|{lo:.2%}–{hi:.2%}|")
    lines += ["", "单项任务仅在给定攻击候选中选人和目标，双方须出手，消灭对方获胜。",
              "局面、接战范围与初始战力为合成数据。未测试城市、移动、完整 Mod 效果、实机或真人胜率。"]
    with (out / "results.md").open("x", encoding="utf8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    verify_inputs(args.game)
    args.out.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=_WORKERS) as pool:
        checkpoints = _train_all(args.out, pool)
        print("训练完成，开始选模与盲测", flush=True)
        _evaluate(args.out, checkpoints, pool)


if __name__ == "__main__":
    main()
