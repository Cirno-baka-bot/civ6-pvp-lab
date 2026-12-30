"""核对一次只读热座观测，拒绝拼接多次加载或漏掉席位的记录。"""
import argparse
from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class Check:
    seats: tuple[int, ...]
    first_turn: int
    last_turn: int
    observed: int
    rounds: int
    cities: int
    units: int


_UNIT = re.compile(r"U:(\d+):UNIT_[A-Za-z0-9_]+:(?:unsupported|no_moves|\d+,\d+,\d+)")
_CITY = re.compile(r"C:(\d+):(?:UNIT_[A-Za-z0-9_]+(?:,UNIT_[A-Za-z0-9_]+)*)?")


def inspect(lines: list[str]) -> Check:
    """核对按先手、后手顺序开始的两人局。返回观测统计，不判定胜负。"""
    loaded = False
    seats: list[int] = []
    order: list[tuple[int, int]] = []
    cities = units = 0
    for line in lines:
        if "SLAB1|" not in line:
            continue
        record = line.partition("SLAB1|")[2].strip()
        if record == "loaded" and not loaded:
            loaded = True
            continue
        found = re.fullmatch(r"snapshot\|(\d+)\|(\d+)\|(.+)", record)
        if not loaded or not found:
            raise ValueError(f"观测中止或重复加载 {record[:80]}")
        turn, seat = int(found[1]), int(found[2])
        objects: set[tuple[str, int]] = set()
        for item in found[3].split(";"):
            obj = _CITY.fullmatch(item) or _UNIT.fullmatch(item)
            if not obj or (item[0], int(obj[1])) in objects:
                raise ValueError("对象重复或格式不符")
            objects.add((item[0], int(obj[1])))
            cities += int(item[0] == "C")
            units += int(item[0] == "U")
        if order and order[-1] == (turn, seat):
            continue
        if seat not in seats:
            seats.append(seat)
        if len(seats) > 2 or (order and (
            turn != order[0][0] + len(order) // 2 or
            seat == order[-1][1] or seat != seats[len(order) % 2]
        )):
            raise ValueError(f"席位或回合不连续 T{turn} / {seat}")
        order.append((turn, seat))
    if not order:
        raise ValueError("没有本局可用的席位观测")
    return Check(tuple(seats), order[0][0], order[-1][0], len(order), len(order)//2, cities, units)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    print(inspect(args.log.read_text(encoding="utf8-sig", errors="replace").splitlines()))
