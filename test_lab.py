"""完整的离线读档、训练、报告测试，不依赖实际游戏。"""

import csv
from pathlib import Path
import random
import struct
from tempfile import TemporaryDirectory
import unittest

from forecast import evaluate
from lab import write_results
from saves import EVENTS, METRICS, label, read_match
from test_saves import chunked


def sample(turn: int) -> bytes:
    payload = bytearray(random.Random(5).randbytes(70000))
    if turn:
        for name in METRICS:
            payload.extend(label(name) + struct.pack("<III", 1, 0, turn))
            for i in range(1, turn + 1):
                payload.extend(struct.pack("<II", i, i))
    for name in ("SCOREPERTURN", *EVENTS):
        rows: list[tuple[int, int, int]] = []
        if name == "SCOREPERTURN":
            rows = [(0, t, t * 256) for t in range(1, turn + 1)]
        if name == "TOTALCITIESBUILT" and turn >= 2:
            rows = [(0, 2, 256)]
        payload.extend(label("REPLAYDATASET_" + name) + label("text") + bytes(9))
        payload.extend(struct.pack("<I", len(rows)))
        for row in rows:
            payload.extend(struct.pack("<III", *row))
    header = b"CIV6\0GAMESPEED_ONLINE\0RULESET_EXPANSION_2\0"
    return header + chunked(bytes(payload))[4:]


class LabTests(unittest.TestCase):
    def test_full_history_and_output_protection(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for turn in range(19):
                (root / f"AutoSave_{turn + 1:04d}.Civ6Save").write_bytes(sample(turn))
            state = read_match(root)
            model = evaluate(state.series, 12)
            out = root / "out"
            write_results(out, state, model)
            with (out / "history.csv").open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 18)
            self.assertEqual(rows[1]["TOTALCITIESBUILT"], "1")
            self.assertEqual(rows[2]["TOTALCITIESBUILT"], "0")
            with self.assertRaises(FileExistsError):
                write_results(out, state, model)

    def test_gap_or_wrong_turn_rejected(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AutoSave_0001.Civ6Save").write_bytes(sample(0))
            (root / "AutoSave_0003.Civ6Save").write_bytes(sample(2))
            with self.assertRaisesRegex(ValueError, "缺失"):
                read_match(root)
            (root / "AutoSave_0002.Civ6Save").write_bytes(sample(2))
            with self.assertRaisesRegex(ValueError, "0002"):
                read_match(root)
