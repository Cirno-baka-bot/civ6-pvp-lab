"""首箭损失训练、留出集和导出验证。"""
import json
from pathlib import Path
from random import Random
import shutil
from tempfile import TemporaryDirectory
import unittest

from client.compare_volley import challenge, compare, score
from client.volley_pack import verified_weights
from test_volley_fit import cross
from volley_refine import holdout, refine, unseen_menu


class RegretTest(unittest.TestCase):
    def test_should_exclude_training_and_reproduce_weights(self) -> None:
        seen: set[str]=set()
        weights=refine(80,seen)
        self.assertEqual(weights,refine(80,set()))
        self.assertEqual(len(seen),80)
        self.assertEqual(len(weights),15)
        self.assertTrue(any(weights))
        rng=Random(729401)
        self.assertNotIn(repr(unseen_menu(rng,2,seen.copy())),seen)
        self.assertFalse(set(map(repr,holdout(seen.copy(),60))) & seen)
        self.assertEqual(len(seen),80)
        for bad in (0,-1,True):
            with self.assertRaises(ValueError):
                refine(bad,set())

    def test_should_reject_unknown_source_and_bad_holdout(self) -> None:
        with TemporaryDirectory() as folder:
            path=Path(folder)/"model.json"
            path.write_text(json.dumps(dict(scope="other")),encoding="utf8")
            with self.assertRaises(ValueError):
                verified_weights(Path(folder),path)
        with self.assertRaisesRegex(ValueError,"holdout changed"):
            challenge("corrupt")

    def test_paired_summary(self) -> None:
        with self.assertRaises(ValueError):
            compare([(0.0,0.0)])
        summary=compare([(0.5,1.0),(1.0,0.5)])
        self.assertEqual((summary["gain"],summary["paired_se"],summary["better"],summary["worse"]),
                         (0.0,0.5,1,1))

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_agree_with_lua_and_detect_equal_policies(self) -> None:
        seen: set[str]=set()
        w=refine(64,seen)
        cross(w,32)
        metrics=score(holdout(seen,16),w,w)
        for group in metrics.values():
            self.assertIsInstance(group,dict)
            if isinstance(group,dict):
                self.assertEqual(group["total"]["gain"],0.0)
                self.assertEqual(group["total"]["n"],16)
