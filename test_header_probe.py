"""合成配置块，不保留原档或对局数据。"""

from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from header_probe import _FLAGS, _identifier, _inspect, _settings, _value


def _fixture(idle: int = 1) -> bytes:
    block = struct.pack("<IIQI", _identifier("TURN_PHASE_TYPE"), 2, 0, 0x9AABB6BF)
    block += struct.pack("<IIQI", _identifier("GAME_SPEED_TYPE"), 2, 0, 0x9DADED50)
    for key in _FLAGS:
        value = idle if key == "MPT_NO_IDLE_RESEARCH" else int(key != "VICTORY_RELIGIOUS")
        block += struct.pack("<IIQI", _identifier(key), 1, 0, value)
    return b"CIV6" + block * 2 + b"\x00\x00\x01\x00\x78\x9c" + block


class HeaderTests(unittest.TestCase):
    def test_reads_two_copies_and_ignores_payload(self) -> None:
        settings = _settings(_fixture())
        self.assertEqual(settings["TURN_PHASE_TYPE"], "TURNPHASE_SIMULTANEOUS")
        self.assertEqual(settings["GAME_SPEED_TYPE"], "GAMESPEED_ONLINE")
        self.assertEqual(settings["VICTORY_RELIGIOUS"], "0")
        self.assertEqual(settings["MPT_NO_IDLE_RESEARCH"], "1")

    def test_rejects_unknown_flags_types_and_duplicate_mismatch(self) -> None:
        key = "MPT_NO_IDLE_RESEARCH"
        record = bytes.fromhex("532b672b 01000000 00000000 00000000 01000000")
        self.assertEqual(_value(record * 2, key, 1), 1)
        for header in (record, record * 3, record + record[:-1], record + record[:-4] + bytes(4),
                       (record[:8] + b"\x01" + record[9:]) * 2):
            with self.assertRaises(ValueError):
                _value(header, key, 1)
        with self.assertRaises(ValueError):
            _value(record * 2, key, 2)
        for data in (_fixture(2), _fixture()[:50], _fixture()[4:],
                     _fixture().replace(bytes.fromhex("bfb6ab9a"), bytes(4))):
            with self.assertRaises(ValueError):
                _settings(data)

    def test_directory_config_changes_fail_closed(self) -> None:
        with TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(ValueError):
                _inspect(root)
            (root / "a.Civ6Save").write_bytes(_fixture())
            self.assertIn("1 份", _inspect(root))
            (root / "b.Civ6Save").write_bytes(_fixture(0))
            with self.assertRaisesRegex(ValueError, "跨档变化"):
                _inspect(root)
