"""把单击概率分布压缩为有限个等权代表点。只使用数值输入。"""
from random import Random
from functools import lru_cache

if __name__ != "code_probe":
    from code_probe import Q, _damage_rolls, _equal_strength_pairs, _surviving_hp


@lru_cache(maxsize=10241)
def bins(delta: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    return _damage_rolls(delta), _damage_rolls(-delta)


def outcomes(hp: int, enemy: int, delta: int) -> bytes:
    """每个样本的 144 个结果。0 双方生还，1 击杀，2 阵亡。"""
    hit, counter = bins(delta)
    result = bytearray()
    for dealt in hit:
        for taken in counter:
            a, b = _surviving_hp(hp, enemy, dealt, taken)
            result.append(1 if not b else 2 if not a else 0)
    return bytes(result)


def split() -> tuple[list[int], list[int]]:
    """留出所有整数战力差，并排除伤害档完全相同的非整数输入。"""
    test = list(range(-20 * Q, 20 * Q + 1, Q))
    reserved = {bins(d) for d in test}
    train = [d for d in range(-20 * Q, 20 * Q + 1) if bins(d) not in reserved]
    return train, test


def cases(seed: int, count: int, deltas: list[int]) -> list[tuple[int, int, int]]:
    rng = Random(seed)
    rows: list[tuple[int, int, int]] = []
    for k in range(count):
        delta = rng.choice(deltas)
        hit, counter = bins(delta)
        a, b = rng.randint(1, 100), rng.randint(1, 100)
        if k % 4 in (1, 3):
            a = rng.randint(counter[0], counter[-1])
        if k % 4 in (2, 3):
            b = rng.randint(hit[0], hit[-1])
        rows.append((a, b, delta))
    return rows


def reference() -> list[int]:
    freq = _equal_strength_pairs()
    weights = [freq[i+24, j+24] for i in range(12) for j in range(12)]
    if min(weights) <= 0 or sum(weights) != 2**32:
        raise ValueError("unexpected roll counts")
    return weights


def fit(rows: list[tuple[int, int, int]], weights: list[int], size: int) -> list[int]:
    """最小化三种结果的概率平方误差。先贪心选择，再逐点交换。"""
    if not rows or not 1 <= size < 144 or len(weights) != 144 or min(weights) <= 0:
        raise ValueError("invalid fit inputs")
    # Each column has one bit per (case, outcome). Gram entries count agreements.
    data = [outcomes(*row) for row in rows]
    columns = [int.from_bytes(bytes(1 << v for v in col), "little") for col in zip(*data)]
    gram = [[bin(x & y).count("1") for y in columns] for x in columns]
    target = [sum(n * w for n, w in zip(row, weights)) for row in gram]
    total = sum(weights)
    active: list[int] = []
    counts = [0] * 144

    def pick(n: int) -> int:
        return min(range(144), key=lambda i: total * counts[i] - n * target[i])

    def update(index: int, sign: int) -> None:
        for j, score in enumerate(gram[index]):
            counts[j] += sign * score

    for n in range(1, size + 1):
        best = pick(n)
        active.append(best)
        update(best, 1)
    for _ in range(30):
        changed = False
        for pos, old in enumerate(active):
            update(old, -1)
            new = pick(size)
            if total * (counts[new] - counts[old]) < size * (target[new] - target[old]):
                active[pos] = new
                changed = True
            update(active[pos], 1)
        if not changed:
            break
    return sorted(active)


def probability(labels: bytes, support: list[int]) -> tuple[float, float, float]:
    if not support or len(labels) != 144 or any(not 0 <= i < 144 for i in support):
        raise ValueError("invalid support or outcome count")
    subset = bytes(labels[i] for i in support)
    return tuple(subset.count(i) / len(subset) for i in range(3))


def evaluate(weights: list[int], support: list[int], test: list[int], groups: int) -> dict[str, object]:
    """同一攻方有三个可见候选的数值题，比较击杀概率减自身阵亡概率。"""
    rng = Random(62911)
    errors = [0.0, 0.0]
    regret = [0.0, 0.0]
    optimal = [0, 0]
    worst = 0.0
    distinct = 0
    for hp, enemy, delta in cases(62910, groups, test):
        menu = [(hp, enemy, delta)]
        for _ in range(2):
            d = rng.choice(test)
            hit, _ = bins(d)
            menu.append((hp, rng.randint(hit[0], hit[-1]), d))
        rng.shuffle(menu)
        exact: list[int] = []
        scores: list[list[float]] = [[], []]
        for row in menu:
            labels = outcomes(*row)
            truth = [0, 0, 0]
            for label, n in zip(labels, weights):
                truth[label] += n
            exact.append(truth[1]-truth[2])
            for k, points in enumerate(([6*12+6], support)):
                p = probability(labels, points)
                scores[k].append(round(p[1]-p[2], 12))
                diff = [abs(p[i]-truth[i]/2**32) for i in range(3)]
                errors[k] += sum(x*x for x in diff)
                if k == 1:
                    worst = max(worst, *diff)
        peak = max(exact)
        distinct += int(peak != min(exact))
        for k, values in enumerate(scores):
            selected = values.index(max(values))
            gap = peak - exact[selected]
            optimal[k] += int(gap == 0)
            regret[k] += gap / 2**32
    return dict(groups=groups, choices=groups*3, unequal=distinct, worst_abs=worst,
                metrics={label:dict(mse_sum=errors[i]/(3*groups), optimal=optimal[i],
                                    mean_regret=regret[i]/groups)
                         for i, label in enumerate(("preview", "learned"))})


def train() -> dict[str, object]:
    train_d, test_d = split()
    weights = reference()
    rows = cases(62909, 8192, train_d)
    support = fit(rows, weights, 24)
    return dict(train_count=len(rows), train_deltas=len(train_d), held_out=test_d,
                support=support, report=evaluate(weights, support, test_d, 4096),
                scope="single ordinary melee, synthetic only", games=0)
