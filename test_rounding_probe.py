"""近战预览取整对照。"""
import unittest

from rounding_probe import ROOT,audit,inspect,preview


class RoundingTests(unittest.TestCase):
    def test_should_compute_without_old_predictions(self) -> None:
        row="PairTrial: MeleeCheck|33|0|131073|720902|76|100|18|8|ignored|21|44|0|0|ignored"
        self.assertEqual(inspect([row])["only_precise"],1)
        self.assertEqual(inspect([row.replace("|21|","|20|")])["only_integer"],1)
        self.assertEqual(inspect([row.replace("|21|","|25|")])["neither"],1)
        self.assertEqual(preview(13,32,27,8,precise=True),(12,63))
        self.assertEqual(preview(20,20,12,12,precise=True),(19,30))

    def test_should_reject_missing_and_unsupported_rows(self) -> None:
        for rows in ([],["PairTrial: MeleeCheck|bad"]):
            with self.assertRaises(ValueError):
                inspect(rows)
        with self.assertRaises(ValueError):
            preview(50,50,1,50,precise=True)

    @unittest.skipUnless((ROOT/"runs/local-51a").is_dir(),"requires local captures")
    def test_should_compare_both_recorded_branches(self) -> None:
        for version,n,exact in ((50,37,23),(51,11,6)):
            self.assertEqual(audit(version),dict(rows=n,integer=exact,precise=n,
                                                only_integer=0,only_precise=n-exact,neither=0))
