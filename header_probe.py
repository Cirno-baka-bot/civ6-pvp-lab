"""只读核对本机联机档头的两组固定设置，不解析战局和玩家记录。"""

import argparse
from pathlib import Path
import struct
import zlib

_MARKER = b"\x00\x00\x01\x00\x78\x9c"
_FLAGS = (
    "VICTORY_TECHNOLOGY", "VICTORY_CULTURE", "VICTORY_CONQUEST",
    "VICTORY_RELIGIOUS", "VICTORY_DIPLOMATIC", "VICTORY_SCORE", "MPT_NO_IDLE_RESEARCH",
)
_PHASES = ("TURNPHASE_SIMULTANEOUS", "TURNPHASE_DYNAMIC", "TURNPHASE_TWOPHASE",
           "TURNPHASE_SINGLEPLAYER")
_SPEEDS = ("GAMESPEED_ONLINE", "GAMESPEED_QUICK", "GAMESPEED_STANDARD",
           "GAMESPEED_EPIC", "GAMESPEED_MARATHON")


def _identifier(key: str) -> int:
    return zlib.crc32(key.encode("ascii")) ^ 0xFFFFFFFF


def _value(header: bytes, key: str, kind: int) -> int:
    """要求原始键恰好出现两次，标记、保留位及数值都相同。"""
    token = struct.pack("<I", _identifier(key))
    first, last = header.find(token), header.rfind(token)
    if first < 0 or last - first < 20 or header.count(token) != 2 or last + 20 > len(header):
        raise ValueError(f"{key} 缺少两份完整独立记录或存在额外匹配")
    if header[first:first + 20] != header[last:last + 20]:
        raise ValueError(f"{key} 两份记录冲突")
    tag, reserved, value = struct.unpack_from("<IQI", header, first + 4)
    if tag != kind or reserved or (kind == 1 and value not in (0, 1)):
        raise ValueError(f"{key} 记录布局或取值不支持")
    return value


def _settings(data: bytes) -> dict[str, str]:
    header, marker, _ = data.partition(_MARKER)
    if not marker or not header.startswith(b"CIV6"):
        raise ValueError("没有找到受支持的 CIV6 档头边界")
    result: dict[str, str] = {}
    for key, options in (("TURN_PHASE_TYPE", _PHASES), ("GAME_SPEED_TYPE", _SPEEDS)):
        value = _value(header, key, 2)
        names = {_identifier(name): name for name in options}
        if value not in names:
            raise ValueError(f"{key} 未知枚举 {value:#x}")
        result[key] = names[value]
    for key in _FLAGS:
        result[key] = str(_value(header, key, 1))
    return result


def _inspect(path: Path) -> str:
    files = sorted(path.glob("*.Civ6Save")) if path.is_dir() else [path]
    if not files:
        raise ValueError("没有找到存档")
    previous: dict[str, str] | None = None
    for file in files:
        with file.open("rb") as src:
            try:
                settings = _settings(src.read(1024 * 1024))
            except ValueError as exc:
                raise ValueError(f"{file.name} {exc}") from exc
        if previous is not None and previous != settings:
            raise ValueError(f"{file.name} 配置跨档变化，不能合并报告")
        previous = settings
    assert previous is not None
    return "\n".join([f"{len(files)} 份档头的指定记录一致",
                      *(f"{key} = {value}" for key, value in previous.items())])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="单个存档或同局目录")
    try:
        print(_inspect(parser.parse_args().path))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
