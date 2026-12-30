"""测试实机近战的输入、命令与日志对应关系。"""
import unittest

from damage_audit import ROOT,_attacks,audit,possible


class DamageTests(unittest.TestCase):
    def test_should_keep_overkill_and_resolve_double_death(self) -> None:
        self.assertIn((11,70),possible(13,32,27,8,True))
        self.assertNotIn((11,70),possible(13,32,27,8,False))
        pairs=possible(20,20,12,12,True)
        self.assertIn((19,30),pairs)
        self.assertIn((30,19),pairs)
        self.assertNotIn((30,30),pairs)

    def test_should_ignore_unselected_target_and_refuse_incomplete_actions(self) -> None:
        rows=["PairTrial: MeleeCheck|1|0|7|4|11|12|13|14|0|30|30|30|30|ok",
              "PairTrial: PAIR5|2|1|0|preview|7|5|21|21|0|0",
              "PairTrial: PAIR5|3|1|0|sent|melee|7,1,1,2,1|-",
              "PairTrial: PAIR5|4|1|0|effect|damage",
              "PairTrial: PAIR5|5|1|0|observed|melee|7,1,1,2,1"]
        self.assertEqual(_attacks(rows),{(1,0,7,5):()})
        for bad in (rows[:-1],rows+rows,rows[:-1]+[rows[-1]+"0"]):
            with self.assertRaises(ValueError):
                _attacks(bad)

    @unittest.skipUnless((ROOT/"runs/local-51a").is_dir(),"requires local captures")
    def test_should_reconcile_both_real_sessions(self) -> None:
        for version,checked,missing,coarse,extra in ((50,26,4,17,8),(51,7,3,2,3)):
            report=audit(ROOT/f"runs/local-{version}a/long")
            self.assertEqual(report["sent"],checked+missing)
            self.assertEqual(report["counts"],dict(checked=checked,precise=checked,integer=coarse,
                                                   missing_health=missing,overkill=extra))
