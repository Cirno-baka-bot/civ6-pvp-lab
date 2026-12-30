"""原创双路线夺旗实验。双方仅收到各自观测和终局胜负，无外部数据。"""

from dataclasses import dataclass
import math
from random import Random
from statistics import mean

_SCOUT = 2
_SEEDS = (17, 23, 41, 53, 67)
_GAMES = 30_000


@dataclass(frozen=True)
class _View:
    defending: bool
    turns: int
    seen: int | None = None


def _observe(turns: int, route: int, scouted: bool) -> _View:
    """未侦察时，两条真实路线返回完全相同的输入。"""
    if turns not in (1, 2) or route not in (0, 1) or (scouted and turns != 2):
        raise ValueError("不合法的观察时机或路线")
    return _View(True, turns - int(scouted), route if scouted else None)


class _Agent:
    def __init__(self, allow_scout: bool) -> None:
        self.allow_scout = allow_scout
        self.weights: dict[_View, list[float]] = {}
        self.trace: list[tuple[_View, int, tuple[float, ...]]] = []

    def policy(self, view: _View) -> tuple[float, ...]:
        count = 3 if self.allow_scout and view.defending and view.seen is None else 2
        logits = self.weights.get(view, [0.0] * count)
        peak = max(logits)
        exp = [math.exp(x - peak) for x in logits]
        total = sum(exp)
        return tuple(x / total for x in exp)

    def act(self, view: _View, rng: Random) -> int:
        probs = self.policy(view)
        choice = rng.choices(range(len(probs)), weights=probs, k=1)[0]
        self.trace.append((view, choice, probs))
        return choice

    def finish(self, won: bool) -> None:
        """仅以本局终局回报更新已选择动作的对数概率梯度。"""
        step = 0.025 if won else -0.025
        for view, choice, probs in self.trace:
            row = self.weights.setdefault(view, [0.0] * len(probs))
            for i, p in enumerate(probs):
                row[i] += step * (int(i == choice) - p)
        self.trace.clear()


def _train(seed: int, games: int, allow_scout: bool) -> tuple[_Agent, _Agent]:
    if games < 0:
        raise ValueError("训练局数不能为负")
    env, rng_a, rng_b = Random(seed), Random(seed + 1000), Random(seed + 2000)
    a, b = _Agent(allow_scout), _Agent(allow_scout)
    for i in range(games):
        turns = env.choice((1, 2))
        runner, guard, attack_rng, defense_rng = (a, b, rng_a, rng_b) if i % 2 == 0 else (b, a, rng_b, rng_a)
        route = runner.act(_View(False, turns), attack_rng)
        move = guard.act(_observe(turns, route, False), defense_rng)
        if move == _SCOUT and turns == 2:
            move = guard.act(_observe(turns, route, True), defense_rng)
        # 剩一回合仍去侦察时，旗已被夺，无法再拦截。
        guard.finish(move == route)
        runner.finish(move != route)
    return a, b


def _evaluate(agent: _Agent) -> tuple[float, float, float]:
    """冻结策略，枚举两种距离和两条等概率路线，计算防守成功率。"""
    odds: list[float] = []
    scouting: list[float] = []
    for turns in (1, 2):
        for route in (0, 1):
            policy = agent.policy(_observe(turns, route, False))
            scout = policy[_SCOUT] if agent.allow_scout else 0.0
            scouting.append(scout)
            success = policy[route]
            if turns == 2 and scout:
                success += scout * agent.policy(_observe(turns, route, True))[route]
            odds.append(success)
    return mean(odds), scouting[0], scouting[2]


def _report() -> str:
    lines = [
        "# 迷雾双路线夺旗实验", "",
        "原创小实验。没有使用游戏文件、存档、预设策略或玩家记录。",
        f"每个种子两名独立学习者交替攻守，各组训练 {_GAMES:,} 局。只在终局更新。",
        "冻结策略后对固定等概率左右路线、等概率一或两回合，枚举防守成功率。", "",
        "|种子|未训练|禁侦察重训|允许侦察重训|剩一回合侦察率|剩两回合侦察率|",
        "|---|---:|---:|---:|---:|---:|",
    ]
    rows: list[tuple[float, ...]] = []
    for seed in _SEEDS:
        baseline = _evaluate(_Agent(True))[0]
        control = mean(_evaluate(agent)[0] for agent in _train(seed, _GAMES, False))
        scores = [_evaluate(agent) for agent in _train(seed, _GAMES, True)]
        rows.append((baseline, control, *(mean(column) for column in zip(*scores, strict=True))))
        lines.append(f"|{seed}|" + "|".join(f"{x:.2%}" for x in rows[-1]) + "|")
    lines.append("|均值|" + "|".join(f"{mean(col):.2%}" for col in zip(*rows, strict=True)) + "|")
    lines.extend(["", "只衡量这组规则下的防守决策。未测完整游戏胜率、陌生地图泛化或对真人表现。"])
    return "\n".join(lines)


if __name__ == "__main__":
    print(_report())
