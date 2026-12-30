"""实机实验双分支对照。"""
import unittest

import production_probe as probe


class ProductionProbe(unittest.TestCase):
    def test_should_only_credit_the_supported_capital_item(self) -> None:
        self.assertEqual(probe.credit("DISTRICT_CAMPUS",True,10,6,1),17)
        self.assertEqual(probe.credit("DISTRICT_CAMPUS",False,10,6,1),16)
        self.assertEqual(probe.credit("UNIT_SLINGER",True,10,6,1),16)
        with self.assertRaises(ValueError):
            probe.credit("BUILDING_UNKNOWN",True,10,6,1)

    def test_should_not_confuse_a_reference_with_an_instance(self) -> None:
        self.assertEqual(probe.instance(b"ModifierId"+probe.NAME.encode()),0)
        with self.assertRaises(ValueError):
            probe.instance(b"\x03="+bytes(3)+probe.NAME.encode()+b"wrong")

    @unittest.skipUnless(probe.DB.exists() and (probe.ROOT/"runs/local-51a").is_dir(),"requires local captures")
    def test_should_reconcile_turn_24_against_two_independent_counters(self) -> None:
        results=probe.audit()
        self.assertEqual([r["predicted"] for r in results],[16,17])
        self.assertEqual([r["total"] for r in results],[15,16])
