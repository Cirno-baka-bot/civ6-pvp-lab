"""只用合成数据测试读档边界。"""

from dataclasses import replace
import random
import struct
import unittest
import zlib

from saves import BLOCK, METRICS, Snapshot, check_step, label, replay_table, timelines, unpack


def chunked(payload: bytes) -> bytes:
    stream = zlib.compressobj()
    data = stream.compress(payload) + stream.flush(zlib.Z_SYNC_FLUSH)
    return b"CIV6" + b"".join(
        struct.pack("<I", len(data[i:i + BLOCK])) + data[i:i + BLOCK]
        for i in range(0, len(data), BLOCK)
    )


class SaveTests(unittest.TestCase):
    def test_chunk_boundaries_and_failures(self) -> None:
        payload = random.Random(42).randbytes(134500)
        raw = chunked(payload)
        self.assertEqual(unpack(raw), (b"CIV6", payload))
        for invalid in (b"", b"CIV6", raw[:-1], raw[:BLOCK + 9]):
            with self.subTest(length=len(invalid)), self.assertRaises(ValueError):
                unpack(invalid)
        with self.assertRaises(ValueError):
            unpack(raw, limit=100)

    def test_exclude_non_player_science_and_check_turns(self) -> None:
        player = b"".join(label(s) + struct.pack("<7I", 1, 0, 2, 1, 4, 2, 7) for s in METRICS)
        city = label("Science") + struct.pack("<5I", 9, 0, 1, 2, 3)
        self.assertEqual(timelines(player + city, 2)[1, "Science"], (4, 7))
        with self.assertRaises(ValueError):
            timelines(player + player, 2)
        with self.assertRaises(ValueError):
            timelines(player[:-8] + struct.pack("<II", 3, 6), 2)

    def test_replay_seat_conversion_and_bad_count(self) -> None:
        key = "TOTALCITIESLOST"
        row = label("REPLAYDATASET_" + key) + label("test") + bytes(9) + struct.pack("<4I", 1, 3, 59, 256)
        self.assertEqual(replay_table(row, key, 59), {(4, 59, key): 1})
        for data in (row[:-1], row + row, row[:-4] + struct.pack("<I", 257)):
            with self.assertRaises(ValueError):
                replay_table(data, key, 59)

    def test_ended_seat_and_rewritten_history(self) -> None:
        old = Snapshot(("123",), frozenset(), {(1, "Score"): (7,), (2, "Score"): (6,)},
                       {(1, 1, "TOTALCITIESBUILT"): 1})
        new = replace(old, series={(1, "Score"): (7, 8), (2, "Score"): (6,)})
        check_step(old, new, 2)
        for bad in (replace(new, events={}), replace(new, workshop=()),
                    replace(new, series={(1, "Score"): (5, 8), (2, "Score"): (6,)})):
            with self.assertRaises(ValueError):
                check_step(old, bad, 2)
