"""验证实测比对流程，样本仅为接口测试。"""
import unittest

from client.growth_check import compare


class GrowthCheckTests(unittest.TestCase):
    def test_record_mismatches_without_rounding(self) -> None:
        records = ["SeatLab: SLG1|start|GAMESPEED_ONLINE",
                   "SLG1|city|10|0|12|1|7", "SLG1|city|10|0|14|1|7.25", "SLG1|end|2"]
        result = compare(records)
        self.assertEqual(result[0].expected, 7)
        self.assertEqual([r.matches for r in result], [True, False])
        self.assertEqual(result[1].observed, 7.25)

    def test_reject_invalid_runs(self) -> None:
        begin = "SLG1|start|GAMESPEED_ONLINE"
        row = "SLG1|city|10|0|12|1|7"
        end = "SLG1|end|1"
        for case in ([], [begin, end], [begin, row], [begin,row,row,end],
                     [begin, row, "SLG1|end|2"], [begin,row,end,begin],
                     [begin,row,"SLG1|city|11|0|13|1|7","SLG1|end|2"],
                     [begin,row.replace("|1|7", "|1|nan"),end],
                     [begin.replace("ONLINE","STANDARD"),row,end],
                     [begin, "SLG1|refuse|busy",end]):
            with self.subTest(case=case), self.assertRaises(ValueError):
                compare(case)
