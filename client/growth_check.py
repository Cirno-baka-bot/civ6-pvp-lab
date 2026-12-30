"""对照独立客户端报告的单次人口阈值，不把等值当成整回合正确。"""
import argparse
from dataclasses import dataclass
from pathlib import Path
import re

from code_probe import growth_food


@dataclass(frozen=True)
class Reading:
    turn: int
    seat: int
    city: int
    population: int
    observed: float
    expected: int

    @property
    def matches(self) -> bool:
        return self.observed == self.expected


def compare(lines: list[str]) -> list[Reading]:
    """只接受一次已结束的在线速度采样，拒绝不一致的席位、档号与城市。"""
    records = [s.partition("SLG1|")[2].strip() for s in lines if "SLG1|" in s]
    if len(records) < 3 or records[0] != "start|GAMESPEED_ONLINE":
        raise ValueError("没有完整的联机速度采样")
    if records[-1] != f"end|{len(records)-2}":
        raise ValueError("采样未完成或数量不一致")
    rows: list[Reading] = []
    seen: set[int] = set()
    for text in records[1:-1]:
        match = re.fullmatch(r"city\|(\d+)\|(\d+)\|(\d+)\|([1-9]\d{0,3})\|(\d{1,9}(?:\.\d+)?)", text)
        if not match:
            raise ValueError("记录格式异常或混入其他会话")
        turn, seat, city, population = map(int, match.groups()[:4])
        if city in seen or (rows and (turn, seat) != (rows[0].turn, rows[0].seat)):
            raise ValueError("重复城市或混合时点")
        seen.add(city)
        rows.append(Reading(turn, seat, city, population, float(match[5]), growth_food(population)))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    try:
        with args.log.open(encoding="utf-8-sig", errors="replace") as stream:
            rows = compare([s for s in stream if "SLG1|" in s])
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    for item in rows:
        print(f"T{item.turn} 席位 {item.seat} 城市 {item.city} 人口 {item.population} "
              f"基础预测 {item.expected} 实测 {item.observed} {'一致' if item.matches else '有差异'}")
    raise SystemExit(0 if all(row.matches for row in rows) else 1)
