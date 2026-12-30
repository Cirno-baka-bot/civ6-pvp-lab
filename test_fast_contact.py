"""独立检查加速路径的每刀选择和剩余血量。"""
import shutil
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import fast_contact as fc
from contact_fit import Setup,arena,fit


@unittest.skipUnless(shutil.which("g++"),"requires g++")
class FastContact(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        stack=ExitStack()
        cls.addClassCleanup(stack.close)
        cls.exe=fc.compile_kernel(Path(stack.enter_context(TemporaryDirectory())))
        cls.tables=fc.tables()

    def test_should_match_all_action_traces(self) -> None:
        cases=[arena(i) for i in range(9000000,9001000)]
        cases.extend(Setup((h,h,h,h),absent,(0,2**32-1,1,3)) for h in (1,20,100)
                     for absent in (-1,0,1,2,3))
        for a,b in (([0]*10,list(range(-5,5))),([2048]*10,[-2048]*10)):
            native,_=fc.evaluate(self.exe,self.tables,cases,a,b)
            self.assertEqual(native,fc.reference(cases,a,b))

    def test_should_reject_invalid_batches(self) -> None:
        for case in (Setup((0,2,3,4),-1,(1,2,3,4)),Setup((1,2,3,4),5,(1,2,3,4))):
            with self.assertRaises(ValueError):
                fc.evaluate(self.exe,self.tables,[case],[0]*10,[0]*10)
        with self.assertRaises(ValueError):
            fc.evaluate(self.exe,self.tables,[arena(1)],[1]*9,[1]*10)

    def test_should_reproduce_every_epoch_without_changing_original(self) -> None:
        self.assertEqual(fc.train(self.exe,self.tables,4,24),fit(4,24))
        with self.assertRaises(ValueError):
            fc.train(self.exe,self.tables,1,513)
