"""核对离线观测日志的时序、缺失和拒绝分支。"""
import unittest

from client.check_session import inspect


class ClientSessionTests(unittest.TestCase):
    def test_alternating_pairs_and_repeated_snapshots(self) -> None:
        lines = ["SeatLab: SLAB1|loaded"]
        for turn in range(3,13):
            for seat in (4,0):
                lines.extend([f"SeatLab: SLAB1|snapshot|{turn}|{seat}|U:7:UNIT_WARRIOR:5,1,0",
                              f"SLAB1|snapshot|{turn}|{seat}|C:4:UNIT_SCOUT,UNIT_BUILDER"])
        result = inspect(lines)
        self.assertEqual((result.seats, result.rounds, result.observed), ((4,0), 10, 20))
        self.assertEqual((result.units, result.cities), (20,20))

    def test_reject_missing_or_ambiguous_turns(self) -> None:
        start = ["SLAB1|loaded", "SLAB1|snapshot|3|4|C:1:"]
        self.assertEqual(inspect(start).rounds, 0)
        for seq in ([], start[1:], start[:1], start + ["SLAB1|loaded"],
                    start + ["SLAB1|refuse|overlap"], start + ["SLAB1|snapshot|4|0|C:1:"],
                    start + ["SLAB1|snapshot|3|0|C:1:;C:1:"],
                    start + ["SLAB1|snapshot|3|0|C:1:", "SLAB1|snapshot|4|2|C:1:"],
                    start + ["SLAB1|snapshot|3|0|U:4:UNIT_SCOUT:???"]):
            with self.assertRaises(ValueError):
                inspect(seq)
