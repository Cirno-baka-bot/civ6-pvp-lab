"""分析本地单局自动档，生成可核对的离线报告。"""

import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path

from forecast import Evaluation, evaluate
from saves import EVENTS, METRICS, Snapshot, read_match


def report(state: Snapshot, model: Evaluation) -> str:
    """生成中文报告，单列占城与失城，不推断城市名或交战关系。"""
    lines = [
        "# 联机存档研究报告", "",
        f"创意工坊编号候选：{', '.join(state.workshop)}。",
        f"已检查 {max(map(len, state.series.values())) + 1} 份连续存档，"
        f"共 {sum(map(len, state.series.values()))} 个历史指标值。"
        "各席位得分已与复盘表逐回合核对。", "",
        "## 各席位最后一次记录", "",
        "|席位|回合|得分|科技|文化|金币|信仰|科技数|市政数|建城|失城|占城|战斗|",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    seats = sorted(s for s, k in state.series if k == "Score")
    for s in seats:
        values = [s, len(state.series[s, "Score"])]
        values.extend(state.series[s, k][-1] for k in METRICS)
        values.extend(sum(v for (p, _, k), v in state.events.items() if p == s and k == e) for e in EVENTS)
        lines.append("|" + "|".join(map(str, values)) + "|")
    lines.extend(["", "## 城市易手记录", "",
                  "下表按事件分别列出。同回合出现的事件未必对应同一座城市。", "",
                  "|回合|席位|事件|数量|首次记录的自动档|", "|---|---|---|---|---|"])
    actions = {"TOTALCITIESLOST": "失城", "TOTALCITIESCAPTURED": "占城"}
    for (s, t, event), count in sorted(state.events.items(), key=lambda item: item[0][1]):
        if event in actions and count:
            lines.append(f"|T{t}|{s}|{actions[event]}|{count}|AutoSave_{t+1:04d}.Civ6Save|")
    lines.extend([
        "", "## 未来五回合新增科技数预测", "",
        f"训练标签截至 T{model.cutoff}（{model.train_count} 个窗口），"
        f"测试预测从 T{model.cutoff + 1} 开始（{model.test_count} 个窗口）。",
        "", "|方法|平均绝对误差（项，越低越好）|", "|---|---:|",
        f"|线性回归|{model.model_mae:.4f}|",
        f"|沿用前五回合增量|{model.previous_mae:.4f}|",
        f"|固定训练集均值|{model.mean_mae:.4f}|", "",
        "单局滚动窗口有重叠，不能代表跨局泛化能力。全局历史仅供复盘。"
        "此实验没有执行玩家行动、进行策略自博弈或生成可加载的游戏存档。", "",
    ])
    return "\n".join(lines)


def write_results(out: Path, state: Snapshot, model: Evaluation) -> None:
    """只写新目录，不覆盖已有实验。"""
    out.mkdir(parents=True, exist_ok=False)
    (out / "report.md").write_text(report(state, model), encoding="utf-8")
    (out / "forecast.json").write_text(json.dumps(asdict(model), indent=2) + "\n", encoding="utf-8")
    with (out / "history.csv").open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("seat", "turn", *METRICS, *EVENTS))
        for (seat, name), values in sorted(state.series.items()):
            if name == "Score":
                for i in range(len(values)):
                    writer.writerow((seat, i + 1, *(state.series[seat, k][i] for k in METRICS),
                                     *(state.events.get((seat, i + 1, k), 0) for k in EVENTS)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="单局联机自动存档目录")
    parser.add_argument("--out", type=Path, required=True, help="必须是新目录")
    parser.add_argument("--cutoff", type=int, default=55, help="训练标签末回合")
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(args.folder.resolve()):
        parser.error("输出目录必须放在输入目录之外")
    try:
        state = read_match(args.folder)
        model = evaluate(state.series, args.cutoff)
        write_results(args.out, state, model)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(args.out.resolve() / "report.md")


if __name__ == "__main__":
    main()
