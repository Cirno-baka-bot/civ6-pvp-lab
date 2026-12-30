"""只读解析本机联机自动档里的历史表，格式不匹配时停止。"""

from dataclasses import dataclass
from pathlib import Path
import re
import struct
import zlib

BLOCK = 65536
LIMIT = 64 * 1024 * 1024
METRICS = ("Score", "Science", "Culture", "Gold", "Faith", "TechsAcquired", "CivicsAcquired")
EVENTS = ("TOTALCITIESBUILT", "TOTALCITIESLOST", "TOTALCITIESCAPTURED", "TOTALCOMBATS")
type Series = dict[tuple[int, str], tuple[int, ...]]
type Counts = dict[tuple[int, int, str], int]


@dataclass(frozen=True)
class Snapshot:
    workshop: tuple[str, ...]
    content_ids: frozenset[bytes]
    series: Series
    events: Counts


def unpack(blob: bytes, limit: int = LIMIT) -> tuple[bytes, bytes]:
    """读取带长度前缀的连续 zlib 分块，支持末尾同步刷新。"""
    if not blob.startswith(b"CIV6"):
        raise ValueError("不是 CIV6 存档")
    start = blob.find(b"\x00\x00\x01\x00\x78\x9c")
    if start < 0:
        raise ValueError("不支持的压缩区格式")
    stream = zlib.decompressobj()
    out = bytearray()
    pos = start
    while True:
        if pos + 4 > len(blob):
            raise ValueError("缺少压缩块长度")
        size = struct.unpack_from("<I", blob, pos)[0]
        pos += 4
        if not 0 < size <= BLOCK or pos + size > len(blob):
            raise ValueError("压缩块截断或长度异常")
        block = blob[pos:pos + size]
        pos += size
        try:
            out.extend(stream.decompress(block, limit - len(out) + 1))
        except zlib.error as exc:
            raise ValueError("存档解压失败") from exc
        if len(out) > limit or stream.unused_data:
            raise ValueError("解压超限或存在多余压缩数据")
        if stream.eof or size < BLOCK:
            if not stream.eof and not block.endswith(b"\x00\x00\xff\xff"):
                raise ValueError("不完整的压缩区")
            return blob[:start], bytes(out)


def label(name: str) -> bytes:
    return struct.pack("<I", len(name)) + name.encode("ascii")


def timelines(data: bytes, turn: int) -> Series:
    """提取从 T1 连续记录的主要席位历史，允许某个席位提前结束。"""
    result: Series = {}
    for name in METRICS:
        for match in re.finditer(re.escape(label(name)), data):
            pos = match.end()
            if pos + 12 > len(data):
                raise ValueError("历史表头截断")
            seat, flag, n = struct.unpack_from("<III", data, pos)
            # Gold 等名称也出现在单座城市的统计表中。
            if name != "Score" and (seat, "Score") not in result:
                continue
            if flag or not 1 <= seat <= 64 or not n:
                raise ValueError(f"{name} 历史表头异常")
            pos += 12
            if n > turn or pos + n * 8 > len(data):
                raise ValueError(f"{name} 历史表长度异常")
            rows = struct.iter_unpack("<Ii", data[pos:pos + n * 8])
            values: list[int] = []
            for expected, (t, value) in enumerate(rows, 1):
                if t != expected:
                    raise ValueError(f"{name} 历史回合不连续")
                values.append(value)
            if (seat, name) in result:
                raise ValueError(f"重复历史表 {seat} {name}")
            result[seat, name] = tuple(values)
    seats = {s for s, _ in result}
    if max(map(len, result.values()), default=0) != turn:
        raise ValueError("历史末回合与自动存档编号不符")
    for seat in seats:
        lengths = {len(result.get((seat, name), ())) for name in METRICS}
        if len(lengths) != 1 or 0 in lengths:
            raise ValueError(f"席位 {seat} 指标不齐")
    return result


def replay_table(data: bytes, name: str, turn: int) -> Counts:
    """读取复盘数据的整数计数，复盘玩家编号从 0 开始。"""
    key = label("REPLAYDATASET_" + name)
    pos = data.find(key)
    if pos < 0 or data.find(key, pos + 1) >= 0:
        raise ValueError(f"缺少或重复复盘表 {name}")
    pos += len(key)
    if pos + 4 > len(data):
        raise ValueError("复盘标签截断")
    pos += 4 + struct.unpack_from("<I", data, pos)[0]
    if pos + 13 > len(data):
        raise ValueError("复盘表头截断")
    n = struct.unpack_from("<I", data, pos + 9)[0]
    pos += 13
    if n > 64 * turn or pos + n * 12 > len(data):
        raise ValueError(f"{name} 复盘表长度异常")
    result: Counts = {}
    for player, t, raw in struct.iter_unpack("<IIi", data[pos:pos + n * 12]):
        row = (player + 1, t, name)
        if player >= 64 or not 1 <= t <= turn or raw % 256 or row in result:
            raise ValueError(f"无效复盘记录 {row}")
        result[row] = raw // 256
    return result


def read_save(path: Path, turn: int) -> Snapshot:
    """读取一个已知末回合的样本，不解析聊天、玩家昵称或账号。"""
    with path.open("rb") as source:
        blob = source.read(LIMIT + 1)
    if len(blob) > LIMIT:
        raise ValueError("存档超过读取上限")
    header, data = unpack(blob)
    if b"GAMESPEED_ONLINE" not in header or b"RULESET_EXPANSION_2" not in header:
        raise ValueError("首轮只支持风云变幻联机速度")
    workshop = tuple(sorted({s.decode() for s in re.findall(rb"\x00([0-9]{9,11})\x00", header)}))
    ids = frozenset(re.findall(rb"(?i)[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}", header))
    series = timelines(data, turn)
    scores = replay_table(data, "SCOREPERTURN", turn)
    seats = {s for s, _ in series}
    expected = {(s, t, "SCOREPERTURN"): v for s in seats
                for t, v in enumerate(series[s, "Score"], 1)}
    if expected != {k: v for k, v in scores.items() if k[0] in seats}:
        raise ValueError("复盘得分与席位历史不一致")
    events: Counts = {}
    for name in EVENTS:
        for key, value in replay_table(data, name, turn).items():
            if key[0] in seats:
                if key[1] > len(series[key[0], "Score"]) or value < 0:
                    raise ValueError(f"事件超出席位范围 {key}")
                events[key] = value
    return Snapshot(workshop, ids, series, events)


def check_step(before: Snapshot, after: Snapshot, turn: int) -> None:
    """相邻自动档只允许追加当前回合的数据。"""
    if before.workshop != after.workshop or before.content_ids != after.content_ids:
        raise ValueError("存档内容标识发生变化")
    if turn > 1 and before.series.keys() != after.series.keys():
        raise ValueError("席位集合变化")
    for key, old in before.series.items():
        new = after.series[key]
        if new[:len(old)] != old or len(new) - len(old) > 1 or (len(new) > len(old) and len(new) != turn):
            raise ValueError(f"历史改写或跳回合 {key}")
    if before.events != {key: v for key, v in after.events.items() if key[1] < turn}:
        raise ValueError("已记录的复盘事件发生变化")


def read_match(folder: Path) -> Snapshot:
    """逐份验证从 0001 开始的单局自动档，返回最终完整历史。"""
    paths = sorted(folder.glob("AutoSave_*.Civ6Save"))
    if len(paths) < 2:
        raise ValueError("需要至少两份连续自动档")
    prev: Snapshot | None = None
    for turn, path in enumerate(paths):
        if path.name != f"AutoSave_{turn + 1:04d}.Civ6Save":
            raise ValueError(f"自动档缺失或编号不符，预期 {turn + 1:04d}")
        try:
            current = read_save(path, turn)
            if prev is not None:
                check_step(prev, current, turn)
        except ValueError as exc:
            raise ValueError(f"{path.name} - {exc}") from exc
        prev = current
    assert prev is not None
    return prev
