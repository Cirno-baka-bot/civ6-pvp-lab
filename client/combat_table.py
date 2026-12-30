"""生成实战预览及射击回执共用的 XP2 普通伤害表。训练探针保留原范围。"""
from bisect import bisect_right
from collections import Counter
import math

from code_probe import Q, _f32, damage_counts

LIMIT = 40 * Q
_SCALE = int(_f32(0.04) * Q)
_BASE = tuple(sorted(damage_counts(0).items()))
# XP2 366DFF → 366E05 → 36634E. The bound is max HP, not remaining HP.
_MAX_HIT_POINTS = 100


def _steps(limit: int=LIMIT) -> tuple[tuple[int,tuple[int,...]],...]:
    """按定点指数的跃迁点枚举，负数也向下取整。保留合并前的十二个随机档。"""
    rows: list[tuple[int,tuple[int,...]]] = []
    for exponent in range(-limit * _SCALE // Q, limit * _SCALE // Q + 1):
        start = max(-limit, -((-exponent * Q) // _SCALE))
        factor = _f32(math.exp(exponent / Q))
        values = tuple(min(_MAX_HIT_POINTS, math.floor(_f32(_f32(base * factor) + 0.5)))
                       for base, _ in _BASE)
        if not rows or values != rows[-1][1]:
            rows.append((start, values))
    return tuple(rows)


STEPS = _steps()
_STARTS = tuple(start for start, _ in STEPS)

# The archived training modules depend on the original table and its byte layout.
_BATTLE_LIMIT = 64 * Q
_BATTLE_STEPS = _steps(_BATTLE_LIMIT)
_BATTLE_STARTS = tuple(start for start, _ in _BATTLE_STEPS)


def _battle_rolls(q: int) -> tuple[int,...]:
    """新版实战预览，超出表范围时拒绝外推。"""
    if type(q) is not int or abs(q)>_BATTLE_LIMIT:
        raise ValueError("unsupported combat difference")
    return _BATTLE_STEPS[bisect_right(_BATTLE_STARTS,q)-1][1]


def rolls(q: int) -> tuple[int,...]:
    """按带符号的 1/256 战力差取档，禁止超界吸附。"""
    if type(q) is not int or abs(q) > LIMIT:
        raise ValueError("unsupported combat difference")
    return STEPS[bisect_right(_STARTS, q) - 1][1]


def counts(q: int) -> Counter[int]:
    """按原始档序合并相同伤害值的频数。"""
    return _weighted(rolls(q))


def _weighted(values: tuple[int,...]) -> Counter[int]:
    result: Counter[int] = Counter()
    for hit, (_, weight) in zip(values, _BASE, strict=True):
        result[hit] += weight
    return result
