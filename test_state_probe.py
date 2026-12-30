"""合成小型对象组和 72×72 空白地形，不读取对局。"""

from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

import state_probe as probe

_CATALOG = {1: "TERRAIN_GRASS", 2: "UNIT_WARRIOR", 3: "DISTRICT_CITY_CENTER"}
_SIZE = 5184
_ID = 65536


def _words(*values: int) -> bytes:
    return struct.pack("<" + "I" * len(values), *values)


def _layer(direct: int = 1) -> bytes:
    block = bytearray(_words(1, 0, 6, 0, 1) + b"\0" + _words(_SIZE))
    block += b"\x01" + bytes(_SIZE - 1) + _words(5)
    for i, key in enumerate((0x11351026, 0xF7A356CF, 0xD180288F, 0xA8A6F95C, 0xC1F3BEBD)):
        block += _words(key, i, _SIZE, 72, _SIZE)
        block += struct.pack("<h", direct if i == 0 else 0) + bytes(2 * _SIZE - 2)
    return bytes(block)


def _map(city: int = _ID) -> bytes:
    plain = bytearray(55)
    for at, val in ((12, 1), (16, -1), (27, -1), (33, -1)):
        struct.pack_into("<i", plain, at, val)
    center = plain.copy()
    center[49] = 64
    center[51] = 1
    center += _words(1) + bytes(20) + _words(city, city, _ID) + bytes(5)
    return _words(14, 15, 6, _SIZE) + center + plain * (_SIZE - 1) + _words(1, 72, 72)


def _group(key: int, version: int, body: bytes) -> bytes:
    return _words(key, 65537, 16, 8, 1, 0, version, _ID) + body


def _fixture(x: int = 0, y: int = 0, city: int = _ID) -> bytes:
    unit = bytearray(77)
    struct.pack_into("<I16xii4xI", unit, 0, 2, x, y, 0)
    struct.pack_into("<i8xii", unit, 57, 24, 384, 1)
    return (_layer() + _map(city) + _group(15, 51, _words(0, 0, 0, 0, 0, 0, _ID, 4))
            + _group(8, 15, _words(0, 0, _ID, 3) + bytes(20) + b"\x01") + _group(22, 28, bytes(unit)))


class StateTests(unittest.TestCase):
    def test_should_only_treat_an_entirely_empty_ownership_extension_as_unassigned(self) -> None:
        original = _fixture()
        offset = original.index(_map()) + 16 + 55 + 24 + 17
        prefix = bytearray(original[:offset + 55])
        prefix[offset + 49] |= 64
        suffix = original[offset + 55:]
        empty = b"\xff" * 17
        self.assertEqual(probe._parse(bytes(prefix) + empty + suffix, _CATALOG),
                         probe._parse(original, _CATALOG))
        for i in (0, 4, 8, 12, 13, 16):
            changed = bytearray(empty)
            changed[i] = 0
            with self.assertRaises(ValueError):
                probe._parse(bytes(prefix) + changed + suffix, _CATALOG)

    def test_consistent_tile_city_district_and_unit(self) -> None:
        state = probe._parse(_fixture(), _CATALOG)
        self.assertEqual(len(state.tiles), 5184)
        self.assertEqual(state.tiles[0].city, _ID)
        self.assertIsNone(state.tiles[1].owner)
        self.assertEqual(state.cities[0], (0, _ID, 4))
        self.assertEqual(state.districts[0], probe._District("DISTRICT_CITY_CENTER", 0, True))
        self.assertEqual(state.units[0, _ID], probe._Unit("UNIT_WARRIOR", 0, 24, 384, 1))

    def test_zero_current_count_does_not_remove_exploration(self) -> None:
        view = probe._vision(_layer(0))[0]
        self.assertTrue(view.explored[0])
        self.assertFalse(view.direct)
        for data in (_layer(-1), _layer()[:-1], _layer() + _layer()):
            with self.assertRaises(ValueError):
                probe._vision(data)

    def test_absent_coordinate_pair_excluded_from_motion(self) -> None:
        before = probe._parse(_fixture(), _CATALOG)
        after = probe._parse(_fixture(-9999, -9999), _CATALOG)
        self.assertIsNone(after.units[0, _ID].plot)
        self.assertEqual(probe._changes(before, after)["paired"], 0)
        for x in (-9999, -1, 72, 1):
            with self.assertRaises(ValueError):
                probe._parse(_fixture(x, 0), _CATALOG)

    def test_conflicting_city_or_missing_record_is_rejected(self) -> None:
        for data in (_fixture(city=42), _fixture()[:-1], _fixture() + _fixture()):
            with self.assertRaises(ValueError):
                probe._parse(data, _CATALOG)
        with self.assertRaises(ValueError):
            probe._parse(_fixture(), {1: "TERRAIN_GRASS", 3: "DISTRICT_CITY_CENTER"})

    def test_truncated_tile_or_wrong_extension_count_is_rejected(self) -> None:
        for data in (_map()[:-3], _map()[:76], _map()[:71] + _words(2) + _map()[75:]):
            with self.assertRaises(ValueError):
                probe._tiles(data, _CATALOG)

    def test_population_pairing_checks_owner_id_and_turn(self) -> None:
        state = probe._parse(_fixture(), _CATALOG)
        row = _words(7, 0, 4) + b"City" + _words(1) + b"X" + _words(2 << 16, _ID, 0)
        history = row + _words(10) + b"Population" + _words(7, 0, 1, 6, 4)
        self.assertEqual(probe._population_evidence(history, state, 6)["matched"], 1)
        self.assertEqual(probe._population_evidence(history, state, 7)["excluded"], 1)
        state.cities[0] = (0, _ID, 5)
        self.assertEqual(probe._population_evidence(history, state, 6)["different"], 1)
        state.cities[0] = (1, _ID, 4)
        self.assertEqual(probe._population_evidence(history, state, 6)["excluded"], 1)
        with self.assertRaises(ValueError):
            probe._population_evidence(history[:-1], state, 6)

    def test_changed_exploration_or_identity_is_not_silently_paired(self) -> None:
        before = probe._parse(_fixture(), _CATALOG)
        after = probe._parse(_fixture(), _CATALOG)
        after.units[0, _ID] = probe._Unit("UNIT_SCOUT", 1, 0, 256, 1)
        self.assertEqual(probe._changes(before, after)["paired"], 0)
        after.units[0, _ID] = probe._Unit("UNIT_WARRIOR", 1, 0, 256, 1)
        self.assertEqual(probe._changes(before, after), {"paired": 1, "moved": 1, "damage_changed": 1})
        after.vision[0] = probe._Vision(bytes(_SIZE), frozenset())
        with self.assertRaises(ValueError):
            probe._changes(before, after)

    def test_district_cost_comparison_excludes_different_types(self) -> None:
        before = probe._parse(_fixture(), _CATALOG)
        after = probe._parse(_fixture(), _CATALOG)
        before.districts[0] = probe._District("DISTRICT_CAMPUS", 51, False)
        self.assertEqual(probe._changes(before, after)["construction"], 0)
        after.districts[0] = probe._District("DISTRICT_CAMPUS", 51, True)
        counts = probe._changes(before, after)
        self.assertEqual((counts["construction"], counts["completed"], counts["cost_changed"]), (1, 1, 0))
        after.districts[0] = probe._District("DISTRICT_CAMPUS", 60, False)
        self.assertEqual(probe._changes(before, after)["cost_changed"], 1)

    def test_missing_first_save_is_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "AutoSave_0002.Civ6Save").touch()
            with self.assertRaisesRegex(ValueError, "缺少第 1"):
                probe._report(folder, _CATALOG)
