"""用合成存档片段核对本席位研究和生产字段。"""

import struct
import unittest

from known_probe import _array, _compare, _Known, _orders, _production, _tree


def _words(*values: int) -> bytes:
    return struct.pack("<" + "I" * len(values), *values)


def _research(tech: bool, completed: bool = False) -> tuple[bytes, dict[int, str]]:
    n, first, prefix = (77, 0x38C528C5, "TECH") if tech else (61, 0x3B6076E0, "CIVIC")
    catalog = {first + i: f"{prefix}_{i}" for i in range(n)}
    flags = _words(n) + b"".join(struct.pack("<IB", key, int(completed and i == 0))
                                  for i, key in enumerate(catalog))
    boosts = _words(n) + b"".join(struct.pack("<IB", key, int(i == 1)) for i, key in enumerate(catalog))
    points = _words(n) + b"".join(_words(key, i * 256) for i, key in enumerate(catalog))
    arrays = flags + boosts + points
    payload = (_words(6, 2, first, first + 1, 42, 0, 0) + arrays if tech
               else arrays + _words(1, first, 15))
    return payload, catalog


def _city() -> tuple[bytes, dict[int, str]]:
    unit = _words(0x2C0F4A46, 2, 0x2C0F4A46, 0, 0, 2000, 0, 0, 0, 0)
    district = _words(0x2C0F4A46, 2, 0x2C0F4A46, 2, 0, 3000, 0, 1, 1)
    payload = _words(16, 2) + unit + district + bytes(40)
    payload += (_words(48, 0x52B57726) + bytes(380)) * 2
    catalog: dict[int, str] = {}
    for base, kind, count in ((1000, "BUILDING", 142), (2000, "UNIT", 146),
                              (3000, "DISTRICT", 36), (4000, "PROJECT", 40)):
        catalog.update({base + i: f"{kind}_{i}" for i in range(count)})
        payload += _words(count) + b"".join(struct.pack("<Ii", base + i, i * 256 - 17) for i in range(count))
        if kind == "BUILDING":
            payload += _words(count) + b"".join(struct.pack("<Ih", base + i, -1) for i in range(count))
    return payload, catalog


class KnownTests(unittest.TestCase):
    def test_two_research_layouts(self) -> None:
        tech = _tree(*_research(True, True), True)
        civic = _tree(*_research(False), False)
        self.assertEqual(tech.queue, ("TECH_0", "TECH_1"))
        self.assertEqual(tech.completed, {"TECH_0"})
        self.assertEqual(tech.boosted, {"TECH_1"})
        self.assertEqual(tech.progress_q8["TECH_3"], 768)
        self.assertEqual(civic.queue, ("CIVIC_0",))
        self.assertEqual((tech.overflow_q8, civic.overflow_q8), (42, 15))
        self.assertFalse(civic.completed)

    def test_empty_or_corrupt_research_queue(self) -> None:
        data, catalog = _research(True)
        self.assertEqual(_tree(_words(6, 0, 0, 0, 0) + data[28:], catalog, True).queue, ())
        for bad in (data[:-1], data + data, data[:8] + _words(999) + data[12:]):
            with self.assertRaises(ValueError):
                _tree(bad, catalog, True)
        with self.assertRaises(ValueError):
            _array(_words(2, 1, 0, 1, 2), 0, 2)

    def test_production_item_width_and_signed_values(self) -> None:
        data, catalog = _city()
        city = _production(data, catalog)
        self.assertEqual(city.queue, ("UNIT_0", "DISTRICT_0"))
        self.assertEqual(len(city.progress_q8), 364)
        self.assertEqual(city.progress_q8["UNIT_0"], -17)
        self.assertEqual(city.progress_q8["BUILDING_1"], 239)
        self.assertEqual(_orders(_words(16, 0), 8, catalog), ())

    def test_production_rejects_wrong_type_and_truncation(self) -> None:
        data, catalog = _city()
        for bad in (data[:-1], data[:28] + _words(1000) + data[32:], data[:8] + bytes(4) + data[12:]):
            with self.assertRaises(ValueError):
                _production(bad, catalog)

    def test_history_checks_previous_state_only(self) -> None:
        before = _Known(_tree(*_research(True), True), _tree(*_research(False), False), {})
        after = _Known(_tree(*_research(True, True), True), before.civic, {})
        counts = _compare({0: before}, {0: after}, {(1, "TechsAcquired"): 0})
        self.assertEqual(counts["research_done"], 1)
        with self.assertRaises(ValueError):
            _compare({0: before}, {0: after}, {(1, "TechsAcquired"): 1})
        with self.assertRaises(ValueError):
            _compare({0: before}, {1: after}, {})
