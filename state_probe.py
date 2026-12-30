"""离线检查本机 XP2 联机自动档的局面记录。仅报告结构与变化计数。"""

import argparse
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET
import zlib

from code_probe import MOD_DIGESTS, verify_inputs
from saves import LIMIT, timelines, unpack

_SIDE = 72
_N = _SIDE * _SIDE
_NONE = 0xFFFFFFFF
_LAYERS = (0x11351026, 0xF7A356CF, 0xD180288F, 0xA8A6F95C, 0xC1F3BEBD)
_TAGS = re.compile(
    rb"\b(?:UNIT|TERRAIN|FEATURE|RESOURCE|DISTRICT|IMPROVEMENT|TECH|CIVIC|PROJECT|BUILDING)_[A-Za-z0-9_]+\b"
)


def _catalog(game: Path) -> dict[int, str]:
    """从本机文件取类型标识，仅核对名称，不能用来判断效果是否启用。"""
    workshop = game.parents[1] / "workshop/content/289070"
    roots = [game / "Base/Assets/Gameplay", game / "DLC", *(workshop / m for m in MOD_DIGESTS)]
    names: set[bytes] = set()
    for root in roots:
        for file in root.rglob("*"):
            if file.suffix.lower() not in (".sql", ".xml"):
                continue
            if {"Text", "UI", "Art", "Platforms", "Animations", "Audio"}.intersection(file.parts):
                continue
            names.update(_TAGS.findall(file.read_bytes()))
    catalog = {zlib.crc32(name) ^ _NONE: name.decode("ascii") for name in names}
    if len(catalog) != len(names) or _NONE in catalog:
        raise ValueError("本机类型标识存在冲突")
    return catalog


def _name(catalog: dict[int, str], key: int, prefix: str) -> str:
    name = catalog.get(key)
    if not name or not name.startswith(prefix + "_"):
        raise ValueError(f"未识别的 {prefix} 类型 {key:08x}")
    return name


@dataclass(frozen=True)
class _Vision:
    explored: bytes
    direct: frozenset[int]


def _vision(data: bytes, side: int = _SIDE) -> dict[int, _Vision]:
    """读取探索字节及显式 TERRAIN 层。不要作为合并视野或单位可见性使用。"""
    area = side * side
    result: dict[int, _Vision] = {}
    signature = struct.pack("<5I", _LAYERS[0], 0, area, side, area)
    for match in re.finditer(re.escape(signature), data):
        pos = match.start()
        start = pos - area - 25
        if start < 0 or pos + len(_LAYERS) * (20 + 2 * area) > len(data):
            raise ValueError("视野记录截断")
        seat, version, owner, total, flag, size = struct.unpack_from("<4IBI", data, start)
        if not (seat == owner < 64 and seat not in result and version == 6 and not flag and size == area):
            raise ValueError("视野席位或版本异常")
        mask = data[start + 21:pos - 4]
        if mask.count(1) != total or mask.count(0) + total != area:
            raise ValueError("探索标记与累计数不符")
        if struct.unpack_from("<I", data, pos - 4)[0] != len(_LAYERS):
            raise ValueError("显式视野层数异常")
        for index, key in enumerate(_LAYERS):
            at = pos + index * (20 + 2 * area)
            if struct.unpack_from("<5I", data, at) != (key, index, area, side, area):
                raise ValueError("视野层布局异常")
        counts = struct.unpack_from(f"<{area}h", data, pos + 20)
        direct = frozenset(j for j, c in enumerate(counts) if c > 0)
        if min(counts) < 0 or any(not mask[j] for j in direct):
            raise ValueError("显式视野计数与探索记录冲突")
        result[seat] = _Vision(mask, direct)
    if not result or list(result) != sorted(result):
        raise ValueError("缺少有序视野记录")
    first = data.index(signature) - area - 25
    if first < 4 or struct.unpack_from("<I", data, first - 4)[0] != len(result):
        raise ValueError("视野记录数不符")
    return result


@dataclass(frozen=True)
class _Tile:
    terrain: str
    feature: str | None
    resource: str | None
    improvement: str | None
    owner: int | None
    city: int | None
    district: int | None


def _tiles(data: bytes, catalog: dict[int, str], side: int = _SIDE) -> list[_Tile]:
    signature = struct.pack("<4I", 14, 15, 6, side * side)
    if data.count(signature) != 1:
        raise ValueError("无法唯一定位本机地图")
    pos = data.index(signature) + len(signature)
    tiles: list[_Tile] = []
    for _ in range(side * side):
        if pos + 55 > len(data):
            raise ValueError("地块截断")
        terrain, feature, resource, improvement = struct.unpack_from("<II7xI2xI", data, pos + 12)
        count = struct.unpack_from("<I", data, pos + 51)[0]
        has_ownership_record = bool(data[pos + 49] & 64)
        pos += 55
        if count:
            if pos + 4 + count * 20 > len(data) or struct.unpack_from("<I", data, pos)[0] != count:
                raise ValueError("地块附加记录数无效")
            pos += 4 + count * 20
        owner: int | None = None
        city: int | None = None
        district: int | None = None
        if has_ownership_record:
            if pos + 17 > len(data):
                raise ValueError("地块归属记录截断")
            # XP2 can serialize an empty ownership record even on unassigned land.
            if data[pos:pos + 17] != b"\xff" * 17:
                city, _, district, owner = struct.unpack_from("<IIIB", data, pos)
            pos += 17
        tiles.append(_Tile(
            _name(catalog, terrain, "TERRAIN"),
            None if feature == _NONE else _name(catalog, feature, "FEATURE"),
            None if resource == _NONE else _name(catalog, resource, "RESOURCE"),
            None if improvement == _NONE else _name(catalog, improvement, "IMPROVEMENT"),
            owner, None if city == _NONE else city, None if district == _NONE else district,
        ))
    if not data.startswith(struct.pack("<3I", 1, side, side), pos):
        raise ValueError("地图尾部尺寸不符")
    return tiles


@dataclass(frozen=True)
class _Unit:
    kind: str
    plot: int | None
    damage: int
    moves_q8: int
    attacks: int


@dataclass(frozen=True)
class _District:
    kind: str
    cost: int
    complete: bool


@dataclass(frozen=True)
class _State:
    vision: dict[int, _Vision]
    tiles: list[_Tile]
    cities: dict[int, tuple[int, int, int]]
    districts: dict[int, _District]
    units: dict[tuple[int, int], _Unit]


def _plot(x: int, y: int, side: int = _SIDE) -> int:
    if not (0 <= x < side and 0 <= y < side):
        raise ValueError("地块坐标越界")
    return y * side + x


def _groups(data: bytes, key: int) -> list[int]:
    token = struct.pack("<3I", key, 65537, 16)
    return [match.start() for match in re.finditer(re.escape(token), data)]


def _objects(data: bytes, start: int, stop: int, version: int,
             catalog: dict[int, str], side: int = _SIDE) -> Iterator[tuple[int, int]]:
    """在单个对象组内验证版本、槽号、类型、声明总数和首条边界。"""
    if not 0 <= start < start + 20 <= stop <= len(data):
        raise ValueError("对象组范围无效")
    capacity, count = struct.unpack_from("<II", data, start + 12)
    if capacity % 8 or not count <= capacity <= side * side:
        raise ValueError("对象组容量异常")
    if not count:
        return
    offsets: list[tuple[int, int]] = []
    length = {51: 32, 15: 37, 28: 77}[version]
    token = struct.pack("<I", version)
    for match in re.compile(re.escape(token)).finditer(data, start + 24, stop):
        p = match.start() + 8
        if p + length > stop:
            continue
        slot, _, uid = struct.unpack_from("<III", data, p - 12)
        if not (slot < capacity and slot == (uid & 65535) and uid >> 16):
            continue
        if version == 51 and struct.unpack_from("<I", data, p + 24)[0] != uid:
            continue
        if version != 51:
            key = struct.unpack_from("<I", data, p + (12 if version == 15 else 0))[0]
            prefix = "DISTRICT_" if version == 15 else "UNIT_"
            if not catalog.get(key, "").startswith(prefix):
                continue
        offsets.append((uid, p))
    if len(offsets) != count or offsets[0][1] != start + 32:
        raise ValueError(f"版本 {version} 对象组数量或首条位置不符，声明 {count}，识别 {len(offsets)}")
    slots = [uid & 65535 for uid, _ in offsets]
    if slots != sorted(set(slots)) or any(b < a + length + 12 for (_, a), (_, b) in zip(offsets, offsets[1:])):
        raise ValueError("对象槽号重复、逆序或记录重叠")
    yield from offsets


def _unit(data: bytes, p: int, seat: int, catalog: dict[int, str], side: int = _SIDE) -> _Unit:
    key, x, y, owner = struct.unpack_from("<I16xii4xI", data, p)
    damage, moves, attacks = struct.unpack_from("<i8xii", data, p + 57)
    if owner != seat or damage < 0 or attacks < 0 or moves < 0:
        raise ValueError("单位持有者或战斗数值异常")
    plot = None if (x, y) == (-9999, -9999) else _plot(x, y, side)
    return _Unit(_name(catalog, key, "UNIT"), plot, damage, moves, attacks)


def _parse(data: bytes, catalog: dict[int, str], *, side: int = _SIDE) -> _State:
    if side not in (40, 72):
        raise ValueError("unsupported map dimensions")
    vision = _vision(data, side)
    tiles = _tiles(data, catalog, side)
    city_groups = _groups(data, 15)
    district_groups = _groups(data, 8)
    unit_groups = _groups(data, 22)
    if not len(city_groups) == len(unit_groups) == len(vision):
        raise ValueError("对象组与席位数量不符")
    cities: dict[int, tuple[int, int, int]] = {}
    districts: dict[int, _District] = {}
    units: dict[tuple[int, int], _Unit] = {}
    for seat, cg, ug, end in zip(vision, city_groups, unit_groups, city_groups[1:] + [len(data)], strict=True):
        middle = [g for g in district_groups if cg < g < ug]
        if len(middle) != 1 or ug >= end:
            raise ValueError("对象组顺序异常")
        dg = middle[0]
        for uid, p in _objects(data, cg, dg, 51, catalog, side):
            x, y, owner, population = struct.unpack_from("<III16xI", data, p)
            j = _plot(x, y, side)
            if (owner != seat or tiles[j].owner != seat or tiles[j].city != uid
                    or j in cities or not population):
                raise ValueError("城市与地块记录冲突")
            cities[j] = seat, uid, population
        for uid, p in _objects(data, dg, ug, 15, catalog, side):
            x, y, city_id, key = struct.unpack_from("<4I", data, p)
            j = _plot(x, y, side)
            if tiles[j].owner != seat or tiles[j].district != uid or j in districts:
                raise ValueError("区域与地块记录冲突")
            kind = _name(catalog, key, "DISTRICT")
            if kind == "DISTRICT_CITY_CENTER" and (j not in cities or cities[j][:2] != (seat, city_id)):
                raise ValueError("市中心与城市编号冲突")
            cost, complete = struct.unpack_from("<iB", data, p + 32)
            if cost < 0 or complete not in (0, 1):
                raise ValueError("区域成本或完成标记异常")
            districts[j] = _District(kind, cost, bool(complete))
        for uid, p in _objects(data, ug, end, 28, catalog, side):
            unit = _unit(data, p, seat, catalog, side)
            if unit.plot is not None and unit.plot not in vision[seat].direct:
                raise ValueError("单位坐标与自身显式地形视野不符")
            units[seat, uid] = unit
    if any(j not in districts or districts[j].kind != "DISTRICT_CITY_CENTER" for j in cities):
        raise ValueError("城市缺少对应市中心")
    city_keys = {(owner, uid) for owner, uid, _ in cities.values()}
    for j, tile in enumerate(tiles):
        if tile.owner is not None and (tile.owner, tile.city) not in city_keys:
            raise ValueError("有归属地块找不到对应城市")
        if tile.district is not None and j not in districts:
            raise ValueError("地块引用的区域缺失")
    return _State(vision, tiles, cities, districts, units)


def _population_evidence(data: bytes, previous: _State, turn: int) -> Counter[str]:
    """按历史行 ID 关联地块，再核对上一档同一持有者及城市的对象值。"""
    refs: dict[int, tuple[int, int, int]] = {}
    for m in re.finditer(re.escape(struct.pack("<I", 4) + b"City"), data):
        p = m.end()
        if p < 16 or p + 4 > len(data):
            raise ValueError("历史城市索引截断")
        row_id, seat = struct.unpack_from("<II", data, p - 16)
        pos = p + 4 + struct.unpack_from("<I", data, p)[0]
        if pos + 12 > len(data):
            raise ValueError("历史城市索引长度异常")
        owner, kind, uid, plot = struct.unpack_from("<HHII", data, pos)
        if seat != owner or kind != 2 or plot >= _N or row_id in refs:
            raise ValueError("历史城市索引冲突")
        refs[row_id] = owner, uid, plot
    result: Counter[str] = Counter()
    seen: set[int] = set()
    for m in re.finditer(re.escape(struct.pack("<I", 10) + b"Population"), data):
        p = m.end()
        if p + 12 > len(data):
            raise ValueError("历史人口表头截断")
        row_id, flag, count = struct.unpack_from("<III", data, p)
        if row_id not in refs or row_id in seen or flag or not 1 <= count <= turn or p + 12 + count * 8 > len(data):
            raise ValueError("历史人口记录异常")
        seen.add(row_id)
        last, value = struct.unpack_from("<II", data, p + 4 + 8 * count)
        owner, uid, plot = refs[row_id]
        city = previous.cities.get(plot)
        if last != turn or city is None or city[:2] != (owner, uid):
            result["excluded"] += 1
        elif city[2] == value:
            result["matched"] += 1
        else:
            result["different"] += 1
    return result


def _changes(before: _State, after: _State) -> Counter[str]:
    if before.vision.keys() != after.vision.keys():
        raise ValueError("视野席位集合变化")
    for seat, old in before.vision.items():
        new = after.vision[seat]
        if any(x > y for x, y in zip(old.explored, new.explored, strict=True)):
            raise ValueError("探索标记倒退，不能合并这组档案")
    if any(x.terrain != y.terrain for x, y in zip(before.tiles, after.tiles, strict=True)):
        raise ValueError("基础地形变化，超出本轮核查范围")
    result: Counter[str] = Counter()
    for plot in before.districts.keys() & after.districts.keys():
        old_tile, new_tile = before.tiles[plot], after.tiles[plot]
        first, second = before.districts[plot], after.districts[plot]
        if first.complete or first.cost <= 0 or first.kind != second.kind:
            continue
        if (old_tile.owner, old_tile.city, old_tile.district) != (new_tile.owner, new_tile.city, new_tile.district):
            continue
        result["construction"] += 1
        result["cost_changed"] += first.cost != second.cost
        result["completed"] += second.complete
    for key in before.units.keys() & after.units.keys():
        a, b = before.units[key], after.units[key]
        if a.kind != b.kind or a.plot is None or b.plot is None:
            continue
        result["paired"] += 1
        result["moved"] += a.plot != b.plot
        result["damage_changed"] += a.damage != b.damage
    return result


def _report(folder: Path, catalog: dict[int, str]) -> str:
    paths = sorted(folder.glob("AutoSave_*.Civ6Save"))
    if not paths:
        raise ValueError("未找到联机自动档")
    previous: _State | None = None
    totals: Counter[str] = Counter()
    for index, path in enumerate(paths, 1):
        if path.name != f"AutoSave_{index:04d}.Civ6Save":
            raise ValueError(f"缺少第 {index} 份自动档")
        try:
            with path.open("rb") as source:
                blob = source.read(LIMIT + 1)
            if len(blob) > LIMIT:
                raise ValueError("原始文件超过限制")
            header, data = unpack(blob)
            workshop = {s.decode() for s in re.findall(rb"\x00([0-9]{9,11})\x00", header)}
            if workshop != set(MOD_DIGESTS) or b"RULESET_EXPANSION_2" not in header or b"GAMESPEED_ONLINE" not in header:
                raise ValueError("规则集、速度或 Mod 清单不匹配")
            timelines(data, index - 1)
            current = _parse(data, catalog)
            if previous is not None:
                totals.update(_changes(previous, current))
                totals.update(_population_evidence(data, previous, index - 1))
            totals["units"] += len(current.units)
            totals["cities"] += len(current.cities)
            totals["districts"] += len(current.districts)
            totals["vision"] += len(current.vision)
            totals["off_map"] += sum(u.plot is None for u in current.units.values())
            previous = current
        except (ValueError, struct.error) as exc:
            raise ValueError(f"{path.name} — {exc}") from exc
    return "\n".join([
        "# XP2 自动档结构核查", "",
        f"共 {len(paths)} 份自动档，{len(paths) - 1} 组相邻档。每档 {_SIDE}×{_SIDE}，累计 {len(paths) * _N:,} 条地块记录。",
        "统计量按档累计，同一对象可以重复出现。无玩家操作、坐标清单或策略输出。", "",
        "|核对项目|记录数|", "|---|---:|",
        f"|探索掩码与显式地形层|{totals['vision']:,}|",
        f"|城市与市中心、归属地块相符|{totals['cities']:,}|",
        f"|区域与地块编号相符|{totals['districts']:,}|",
        f"|上档在建、正成本且下一档身份相同的区域对|{totals['construction']:,}|",
        f"|其中转为完工|{totals['completed']:,}|",
        f"|其中对象记录的成本改变|{totals['cost_changed']:,}|",
        f"|单位|{totals['units']:,}|",
        f"|其中无地图坐标|{totals['off_map']:,}|",
        f"|有坐标且位于所属席位显式地形层内|{totals['units'] - totals['off_map']:,}|",
        f"|相邻档同席位、同编号、同类型且都有坐标的单位对|{totals['paired']:,}|",
        f"|其中坐标变化|{totals['moved']:,}|",
        f"|其中累计伤害变化|{totals['damage_changed']:,}|",
        f"|历史人口与上一档对象相符|{totals['matched']:,}|",
        f"|历史人口与上一档对象不符|{totals['different']:,}|",
        f"|未满足历史人口配对条件|{totals['excluded']:,}|", "",
        "历史人口只比较回合、地块、席位与城市编号可对应的记录。未配对行不参与符合率计算。",
        "状态差异无法唯一确定中间操作。显式地形层不包含完整共享视野或隐形单位判定。",
    ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, help="游戏安装目录")
    parser.add_argument("folder", type=Path, help="从 0001 开始的同一局自动存档目录")
    args = parser.parse_args()
    try:
        verify_inputs(args.game)
        print(_report(args.folder, _catalog(args.game)))
    except (ValueError, OSError, ET.ParseError) as exc:
        parser.error(str(exc))
