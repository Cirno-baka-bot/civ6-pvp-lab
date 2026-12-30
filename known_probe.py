"""本机 XP2 已知研究与城市生产数据的只读验证。与训练器隔离。"""

import argparse
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET

from code_probe import MOD_DIGESTS, verify_inputs
from saves import LIMIT, timelines, unpack
from state_probe import _catalog, _groups, _name, _objects, _vision


@dataclass(frozen=True)
class _Tree:
    completed: frozenset[str]
    boosted: frozenset[str]
    progress_q8: dict[str, int]
    queue: tuple[str, ...]
    overflow_q8: int


@dataclass(frozen=True)
class _Production:
    queue: tuple[str, ...]
    progress_q8: dict[str, int]


@dataclass(frozen=True)
class _Known:
    tech: _Tree
    civic: _Tree
    cities: dict[int, _Production]


def _u32(data: bytes, p: int) -> int:
    if p < 0 or p + 4 > len(data):
        raise ValueError("字段超出记录范围")
    return struct.unpack_from("<I", data, p)[0]


def _array(data: bytes, p: int, size: int, flag: bool = False) -> dict[int, int]:
    """读取带数量和类型编号的定长表。"""
    row = struct.Struct("<IB" if flag else "<Ii")
    end = p + 4 + size * row.size
    if _u32(data, p) != size or end > len(data):
        raise ValueError("类型表长度不符")
    result = dict(row.iter_unpack(data[p + 4:end]))
    if len(result) != size or (flag and not set(result.values()) <= {0, 1}):
        raise ValueError("类型表重复或标记非法")
    return result


def _tree(data: bytes, catalog: dict[int, str], tech: bool) -> _Tree:
    n, head, prefix = (77, 0x38C528C5, "TECH") if tech else (61, 0x3B6076E0, "CIVIC")
    token = struct.pack("<II", n, head)
    stride = 4 + 5 * n
    starts = [m.start() for m in re.finditer(re.escape(token), data)
              if all(data.startswith(token, m.start() + i * stride) for i in (1, 2))]
    if len(starts) != 1:
        raise ValueError(f"{prefix} 三张状态表无法唯一定位")
    p = starts[0]
    done = _array(data, p, n, True)
    boosted = _array(data, p + stride, n, True)
    progress = _array(data, p + 2 * stride, n)
    if list(done) != list(boosted) or list(done) != list(progress):
        raise ValueError("研究类型顺序冲突")
    names = {key: _name(catalog, key, prefix) for key in done}
    if tech:
        # 科技队列位于三张表之前。按版本、长度、队列内容和尾部位置共同定位。
        candidates = [i for i in range(n + 1) if p >= 20 + i * 4
                      and struct.unpack_from("<II", data, p - 20 - i * 4) == (6, i)
                      and all(_u32(data, pos) in names for pos in range(p - 12 - i * 4, p - 12, 4))]
        if len(candidates) != 1:
            raise ValueError("科技队列定位歧义")
        count = candidates[0]
        q = p - 12 - count * 4
    else:
        after = p + 12 + 18 * n
        count = _u32(data, after)
        q = after + 4
    if count > n:
        raise ValueError("研究队列长度异常")
    ids = [_u32(data, q + 4 * i) for i in range(count)]
    if any(key not in names for key in ids):
        raise ValueError("研究队列含未知类型")
    overflow = _u32(data, q + 4 * count)
    if overflow >= 2**31 or any(v < 0 for v in progress.values()):
        raise ValueError("研究数值超出样本范围")
    return _Tree(frozenset(names[k] for k in done if done[k]),
                 frozenset(names[k] for k in boosted if boosted[k]),
                 {names[k]: v for k, v in progress.items()}, tuple(names[k] for k in ids), overflow)


_FEATURES = struct.pack("<II", 48, 0x52B57726)
_ORDER = struct.pack("<III", 0x2C0F4A46, 2, 0x2C0F4A46)
_KINDS = ("UNIT", "BUILDING", "DISTRICT", "PROJECT")


def _orders(data: bytes, end: int, catalog: dict[int, str]) -> tuple[str, ...]:
    # 本样本中队列版本为 16，队列后紧接十个 32 位字段。
    candidates: list[tuple[str, ...]] = []
    for m in re.compile(re.escape(struct.pack("<I", 16))).finditer(data, 0, end):
        count = _u32(data, m.start() + 4)
        p = m.start() + 8
        if not 36 * count <= end - p <= 40 * count:
            continue
        orders: list[str] = []
        for _ in range(count):
            if not data.startswith(_ORDER, p):
                break
            kind = _u32(data, p + 12)
            if kind >= len(_KINDS):
                raise ValueError("生产队列类别未知")
            orders.append(_name(catalog, _u32(data, p + 20), _KINDS[kind]))
            p += 40 if kind == 0 else 36
        if len(orders) == count and p == end:
            candidates.append(tuple(orders))
    if len(candidates) != 1:
        raise ValueError("生产队列无法唯一定位")
    return candidates[0]


def _production(data: bytes, catalog: dict[int, str]) -> _Production:
    anchors = [m.start() for m in re.finditer(re.escape(_FEATURES), data)
               if data.startswith(_FEATURES, m.start() + 388)]
    if len(anchors) != 1 or anchors[0] < 48:
        raise ValueError("城市生产表锚点不唯一")
    anchor = anchors[0]
    queue = _orders(data, anchor - 40, catalog)
    p = anchor + 2 * (4 + 48 * 8)
    progress: dict[str, int] = {}
    for prefix, count in (("BUILDING", 142), ("UNIT", 146), ("DISTRICT", 36), ("PROJECT", 40)):
        table = _array(data, p, count)
        for key, value in table.items():
            progress[_name(catalog, key, prefix)] = value
        p += 4 + count * 8
        if prefix == "BUILDING":
            # 另有同顺序的 16 位建筑属性，不能当作生产进度。
            if _u32(data, p) != count or any(_u32(data, p + 4 + 6 * i) != key for i, key in enumerate(table)):
                raise ValueError("建筑附表不匹配")
            p += 4 + count * 6
    # 保留有符号原值，负数另计，未验证其在游戏中的显示和结算方式。
    if any(name not in progress for name in queue):
        raise ValueError("队列与生产投入表冲突")
    return _Production(queue, progress)


def _players(data: bytes, catalog: dict[int, str]) -> dict[int, _Known]:
    seats = list(_vision(data))
    city, district, unit = (_groups(data, tag) for tag in (15, 8, 22))
    if not len(city) == len(unit) == len(seats):
        raise ValueError("席位与对象组无法配对")
    players: dict[int, _Known] = {}
    for seat, g, stop, next_g in zip(seats, city, unit, city[1:] + [len(data)], strict=True):
        boundaries = [j for j in district if g < j < stop]
        if len(boundaries) != 1 or stop >= next_g:
            raise ValueError("城市组边界异常")
        end = boundaries[0]
        entries = list(_objects(data, g, end, 51, catalog))
        cities: dict[int, _Production] = {}
        for i, (uid, p) in enumerate(entries):
            if _u32(data, p + 8) != seat:
                raise ValueError("生产信息持有者冲突")
            limit = entries[i + 1][1] - 12 if i + 1 < len(entries) else end
            cities[uid] = _production(data[p:limit], catalog)
        region = data[end:stop]
        players[seat] = _Known(_tree(region, catalog, True), _tree(region, catalog, False), cities)
    return players


def _compare(before: dict[int, _Known], after: dict[int, _Known],
             latest: dict[tuple[int, str], int]) -> Counter[str]:
    """历史指标仅验证前一份快照，绝不作为下一步的决策输入。"""
    if before.keys() != after.keys():
        raise ValueError("席位集合变化")
    totals: Counter[str] = Counter()
    for seat, player in before.items():
        new = after[seat]
        for metric, old_tree, new_tree in (("TechsAcquired", player.tech, new.tech),
                                           ("CivicsAcquired", player.civic, new.civic)):
            if old_tree.progress_q8.keys() != new_tree.progress_q8.keys():
                raise ValueError("研究树节点发生变化")
            key = (seat + 1, metric)
            if key in latest:
                if len(old_tree.completed) != latest[key]:
                    raise ValueError(f"{metric} 与上一档完成数不符")
                totals[metric] += 1
            if old_tree.queue and old_tree.queue[0] in new_tree.completed - old_tree.completed:
                totals["research_done"] += 1
        for uid in player.cities.keys() & new.cities.keys():
            old, current = player.cities[uid], new.cities[uid]
            if not old.queue or not current.queue:
                continue
            item = old.queue[0]
            if current.queue[0] != item:
                totals["changed"] += 1
            elif current.progress_q8[item] > old.progress_q8[item] >= 0:
                totals["increased"] += 1
    return totals


def _report(folder: Path, catalog: dict[int, str]) -> str:
    paths = sorted(folder.glob("AutoSave_*.Civ6Save"))
    if len(paths) < 2:
        raise ValueError("至少需要两份连续自动档")
    totals: Counter[str] = Counter()
    previous: dict[int, _Known] | None = None
    for turn, path in enumerate(paths):
        if path.name != f"AutoSave_{turn + 1:04d}.Civ6Save":
            raise ValueError("自动档缺失或编号不符")
        try:
            with path.open("rb") as file:
                blob = file.read(LIMIT + 1)
            if len(blob) > LIMIT:
                raise ValueError("存档超过大小限制")
            header, data = unpack(blob)
            mods = {key.decode() for key in re.findall(rb"\x00([0-9]{9,11})\x00", header)}
            if mods != set(MOD_DIGESTS) or b"RULESET_EXPANSION_2" not in header or b"GAMESPEED_ONLINE" not in header:
                raise ValueError("规则或 Mod 清单不匹配")
            players = _players(data, catalog)
            if previous is not None:
                series = timelines(data, turn)
                latest = {key: row[-1] for key, row in series.items() if len(row) == turn}
                totals.update(_compare(previous, players, latest))
            for player in players.values():
                totals["seats"] += 1
                for city in player.cities.values():
                    totals["cities"] += 1
                    totals["negative"] += sum(v < 0 for v in city.progress_q8.values())
                    if not city.queue:
                        totals["empty"] += 1
                    elif len(city.queue) > 1:
                        totals["multiple"] += 1
                    else:
                        totals["single"] += 1
            previous = players
        except (ValueError, struct.error) as exc:
            raise ValueError(f"{path.name} — {exc}") from exc
    if not totals["TechsAcquired"] or not totals["CivicsAcquired"]:
        raise ValueError("没有可独立核对的研究历史")
    return "\n".join([
        "# 已知信息核查", "",
        f"共 {len(paths)} 份自动档，累计 {totals['seats']:,} 组席位快照。含系统席位，记录按档累计。",
        "每组分别解析 77 项科技、61 项市政的完成与加速标记、进度、队列和各自溢出字段。", "",
        "|核对项|记录数|", "|---|---:|",
        f"|城市生产队列|{totals['cities']:,}|",
        f"|空队列|{totals['empty']:,}|",
        f"|单项队列|{totals['single']:,}|",
        f"|多项队列|{totals['multiple']:,}|",
        f"|同城相邻档非空队首变化|{totals['changed']:,}|",
        f"|同城队首未变且非负投入增加|{totals['increased']:,}|",
        f"|生产表负值，单独保留|{totals['negative']:,}|",
        f"|与下一档当回合历史科技总数相符|{totals['TechsAcquired']:,}|",
        f"|与下一档当回合历史市政总数相符|{totals['CivicsAcquired']:,}|",
        f"|研究队首在下一档新完成|{totals['research_done']:,}|", "",
        "历史表只核对仍有该回合记录的主要席位。队首变化不能区分完工和主动切换。",
        "未确认负生产值的结算语义。未验证每项的界面显示、动态成本、全部前置条件或未来随机前置。"
    ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        verify_inputs(args.game)
        print(_report(args.folder, _catalog(args.game)))
    except (OSError, ValueError, ET.ParseError) as exc:
        parser.error(str(exc))
