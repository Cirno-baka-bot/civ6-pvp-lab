"""局部普通近战的候选排序与合成交战。策略只接收可见的候选预览。"""

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
import math
from random import Random

from code_probe import Q, _damage_rolls, _surviving_hp, wound_q8

type Vector = tuple[float, ...]
type Army = tuple[tuple[int, int], ...]  # 血量、未扣伤势的有效战力
type Decision = tuple[Vector, ...]
_WIDTH = 20
_ZERO = (0.0,) * _WIDTH
_WOUNDS = (0, *(wound_q8(hp) for hp in range(1, 101)))
_rolls = lru_cache(maxsize=10241)(_damage_rolls)


@dataclass(frozen=True, slots=True)
class Preview:
    """一项已确认合法且可见的普通近战。伤害均为预览新增承伤。"""

    source: int
    target: int
    own_hp: int
    enemy_hp: int
    taken: int
    dealt: int

    def __post_init__(self) -> None:
        for key in (self.source, self.target):
            if type(key) is not int or key < 0:
                raise ValueError("单位标识应为非负整数")
        for hp, damage in ((self.own_hp, self.taken), (self.enemy_hp, self.dealt)):
            if type(hp) is not int or type(damage) is not int or not (1 <= hp <= 100 and 0 <= damage <= 100):
                raise ValueError("普通近战血量或伤害超出范围")


def _features(p: Preview, alternatives: int, attackers: int) -> Vector:
    a, b = p.own_hp / 100, p.enemy_hp / 100
    x, y = p.taken / 50, p.dealt / 50
    u, v = a - x / 2, b - y / 2
    return (a, b, x, y, a*a, b*b, a*b, a*x, b*y, a*y, b*x, x*y,
            float(p.taken >= p.own_hp), float(p.dealt >= p.enemy_hp),
            math.tanh(10*u), math.tanh(10*v), abs(u), abs(v),
            1 / alternatives, 1 / attackers)


def _encode(menu: list[Preview]) -> Decision:
    outgoing = Counter(p.source for p in menu)
    incoming = Counter(p.target for p in menu)
    return tuple(_features(p, outgoing[p.source], incoming[p.target]) for p in menu)


def _best(rows: Decision, weights: Vector) -> int:
    return max(range(len(rows)), key=lambda i: math.sumprod(rows[i], weights))


def choose(menu: list[Preview], weights: Vector) -> Preview | None:
    """在给定的合法预览中选择一次攻击。每次结算后须重新提供候选。"""
    if len(weights) != _WIDTH or not all(math.isfinite(v) and abs(v) <= 1e6 for v in weights):
        raise ValueError("模型尺寸或权重不合法")
    if not menu:
        return None
    if len({(p.source, p.target) for p in menu}) != len(menu):
        raise ValueError("重复候选")
    for pairs in ([(p.source, p.own_hp) for p in menu], [(p.target, p.enemy_hp) for p in menu]):
        if len(set(pairs)) != len(dict(pairs)):
            raise ValueError("同一单位血量不一致")
    return menu[_best(_encode(menu), weights)]


def _sample(rows: Decision, weights: Vector, rng: Random, gradient: list[float]) -> int:
    scores = [math.sumprod(row, weights) for row in rows]
    top = max(scores)
    mass = [math.exp(s - top) for s in scores]
    total = sum(mass)
    pick = rng.choices(range(len(rows)), weights=mass)[0]
    for i, row in enumerate(rows):
        coeff = (i == pick) - mass[i] / total
        for k, value in enumerate(row):
            gradient[k] += coeff * value
    return pick


def _exchange(a: int, b: int, delta: int, state: int | None) -> tuple[int, int]:
    """预览取中档。实际交战用一对连续抽样，返回交战后血量。"""
    i = j = 6
    if state is not None:
        i = ((state >> 16) * 12) >> 16
        second = (state * 1103515245 + 12345) & 0xFFFFFFFF
        j = ((second >> 16) * 12) >> 16
    return _surviving_hp(a, b, _rolls(delta)[i], _rolls(-delta)[j])


@dataclass(frozen=True)
class _Case:
    forces: tuple[Army, Army]
    density: float
    seed: int


def _scenario(seed: int, shift: bool = False) -> _Case:
    rng = Random(seed)
    n = rng.randint(5, 6) if shift else rng.randint(2, 4)
    gap = 5 if shift else 3

    def army() -> Army:
        return tuple((rng.randint(10, 100), 20 + rng.randint(-gap, gap)) for _ in range(n))

    return _Case((army(), army()), rng.uniform(0.15, 0.35) if shift else rng.uniform(.4, .9),
                 rng.getrandbits(64))


@dataclass(frozen=True)
class _Strike:
    turn: int
    side: int
    options: tuple[Preview, ...]
    index: int
    remaining: tuple[int, int]


def _fight(case: _Case, policies: tuple[Vector | None, Vector | None],
           gradients: tuple[list[float] | None, list[float] | None] = (None, None),
           *, record: list[_Strike] | None = None) -> int:
    """双方轮流出手，每人每轮每单位至多一次。返回胜方席位。"""
    a, b = case.forces
    hp = [[v for v, _ in a], [v for v, _ in b]]
    power = [[p * Q for _, p in a], [p * Q for _, p in b]]
    rolls = Random(case.seed)
    contacts = Random(case.seed ^ 0xC0DE)
    pickers = (Random(case.seed ^ 0xA11), Random(case.seed ^ 0xB22))
    side = 0
    # 每次至少扣一血。所有单位初始血量之和是交战次数的上界。
    for turn in range(sum(map(sum, hp))):
        own, enemy = hp[side], hp[1-side]
        targets = [j for j, value in enumerate(enemy) if value]
        edges: list[tuple[int, int]] = []
        for i, value in enumerate(own):
            if value:
                near = [j for j in targets if contacts.random() < case.density]
                edges.extend((i, j) for j in near or [contacts.choice(targets)])
        while edges:
            deltas = [power[side][i] - power[1-side][j] - _WOUNDS[own[i]] + _WOUNDS[enemy[j]]
                      for i, j in edges]
            policy, grad = policies[side], gradients[side]
            menu: list[Preview] = []
            if record is not None or (len(edges) > 1 and policy is not None):
                for (i, j), delta in zip(edges, deltas, strict=True):
                    left, right = _exchange(own[i], enemy[j], delta, None)
                    menu.append(Preview(i, j, own[i], enemy[j], own[i] - left, enemy[j] - right))
            if len(edges) == 1:
                index = 0
            elif policy is None:
                index = pickers[side].randrange(len(edges))
            else:
                rows = _encode(menu)
                index = _best(rows, policy) if grad is None else _sample(rows, policy, pickers[side], grad)
            i, j = edges[index]
            own[i], enemy[j] = _exchange(own[i], enemy[j], deltas[index], rolls.getrandbits(32))
            if record is not None:
                record.append(_Strike(turn, side, tuple(menu), index, (own[i], enemy[j])))
            if not any(enemy):
                return side
            if not any(own):
                return 1-side
            edges = [(x, y) for x, y in edges if x != i and enemy[y]]
        side = 1 - side
    raise RuntimeError("近战未能终止")
