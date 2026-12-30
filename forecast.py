"""仅用本席位的历史统计预测未来五回合新增科技数。"""

from dataclasses import dataclass
from statistics import mean

from saves import Series

WINDOW = 5
type Features = tuple[float, ...]


@dataclass(frozen=True)
class Evaluation:
    cutoff: int
    train_count: int
    test_count: int
    weights: list[float]
    train_mean: float
    model_mae: float
    previous_mae: float
    mean_mae: float


def features(series: Series, seat: int, t: int) -> Features:
    """使用截至 T 的数据，回合从 1 起算。"""
    if t <= WINDOW:
        raise ValueError("历史窗口不足")
    i = t - 1
    techs = series[seat, "TechsAcquired"]
    return (
        1.0, t / 50, series[seat, "Science"][i] / 100, series[seat, "Culture"][i] / 100,
        techs[i] / 20, series[seat, "CivicsAcquired"][i] / 20,
        (techs[i] - techs[i - WINDOW]) / 4,
    )


def predict(x: Features, weights: list[float]) -> float:
    return sum(a * b for a, b in zip(x, weights, strict=True))


def evaluate(series: Series, cutoff: int) -> Evaluation:
    """按目标结束回合切训练集，按预测起点切测试集，跳过跨界窗口。"""
    train: list[tuple[Features, int]] = []
    test: list[tuple[Features, int, int]] = []
    for (seat, name), counts in sorted(series.items()):
        if name != "TechsAcquired":
            continue
        for t in range(WINDOW + 1, len(counts) - WINDOW + 1):
            i = t - 1
            y = counts[i + WINDOW] - counts[i]
            x = features(series, seat, t)
            if t + WINDOW <= cutoff:
                train.append((x, y))
            elif t > cutoff:
                test.append((x, y, counts[i] - counts[i - WINDOW]))
    if not train or not test:
        raise ValueError("切分后训练集或测试集为空")
    # 固定步长的 L2 正则线性回归，复现首轮内存实验。
    weights = [0.0] * len(train[0][0])
    for _ in range(600):
        errors = [predict(x, weights) - y for x, y in train]
        for j, w in enumerate(weights):
            gradient = sum(e * x[j] for e, (x, _) in zip(errors, train, strict=True))
            weights[j] -= 0.15 * (gradient / len(train) + 0.01 * w)
    avg = mean(y for _, y in train)
    return Evaluation(
        cutoff, len(train), len(test), weights, avg,
        mean(abs(predict(x, weights) - y) for x, y, _ in test),
        mean(abs(prev - y) for _, y, prev in test),
        mean(abs(avg - y) for _, y, _ in test),
    )
