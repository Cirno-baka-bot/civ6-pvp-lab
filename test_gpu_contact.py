"""GPU 与 Python 对照，以及实验记录异常路径。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import struct
import unittest

import fast_contact as cpu
import gpu_contact as gpu
from contact_review import outcomes,repeat
from contact_fit import arena,fit


class JournalTests(unittest.TestCase):
    def test_should_change_rolls_only_and_count_first_seat(self) -> None:
        cases=repeat(130000019,3)
        self.assertEqual(cases,repeat(130000019,3))
        self.assertEqual(len({s.rolls for s in cases}),3)
        self.assertTrue(all(s[:2]==arena(130000019)[:2] for s in cases))
        self.assertEqual(outcomes(struct.pack("<16xI16xI",0,2)),[-1])
        with self.assertRaises(ValueError):
            outcomes(bytes(39))
        with self.assertRaises(ValueError):
            repeat(1,0)

    def test_should_keep_failure_and_never_overwrite(self) -> None:
        with TemporaryDirectory() as temp:
            path=Path(temp)/"trial.log"
            with self.assertRaises(ValueError):
                with gpu.Journal(path) as log:
                    log.record("sample",count=4)
                    raise ValueError("changed")
            rows=[json.loads(s) for s in path.read_text(encoding="utf8").splitlines()]
            self.assertEqual([r["event"] for r in rows],["start","sample","failed"])
            with self.assertRaises(FileExistsError):
                with gpu.Journal(path):
                    pass

    def test_should_reject_malformed_scenarios(self) -> None:
        with self.assertRaises(ValueError):
            gpu.pack([])
        with self.assertRaises(ValueError):
            gpu.pack([arena(1)._replace(absent=4)])
        with self.assertRaises(ValueError):
            gpu.Device(bytes(1120000))

    def test_should_score_seats_as_pairs(self) -> None:
        def pair(a: int,b: int) -> bytes:
            return struct.pack("<16xI16xI",a,b)
        result=gpu.score(pair(2,0)+pair(1,1))
        self.assertEqual((result["wins"],result["ties"],result["losses"]),(2,2,0))
        self.assertEqual(result["score"],0.75)
        self.assertAlmostEqual(result["half95"],0.49)
        for buf in (pair(2,1),pair(1,1)+pair(1,3)):
            with self.assertRaises(ValueError):
                gpu.score(buf)


@unittest.skipUnless(os.environ.get("LAB_GPU_TEST")=="1","explicit RTX 4080 run")
class GPUComparison(unittest.TestCase):
    def test_should_match_every_strike_and_epoch(self) -> None:
        with gpu.Device(cpu.tables()) as device:
            cases=[arena(i) for i in range(1025)]
            a,b=[0]*10,[2048,-2048]*5
            device.upload(gpu.pack(cases))
            self.assertEqual(device.traces(a,b),cpu.reference(cases,a,b))
            with self.assertRaises(ValueError):
                device.traces(a,[0]*11)
            with TemporaryDirectory() as temp:
                with gpu.Journal(Path(temp)/"trial.log") as log:
                    self.assertEqual(gpu.train(device,log,4,24),fit(4,24))
