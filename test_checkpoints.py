"""版本存档不能覆盖工作成果或带入私人原档。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
import os

import checkpoints as cp


class SaveTests(unittest.TestCase):
    def test_should_preserve_timing_to_zip_resolution(self) -> None:
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            src=folder/"input"
            src.write_bytes(b"sample")
            os.utime(src,(1700000001,1700000001))
            with ZipFile(folder/"archive.zip","x") as z:
                z.write(src,"sample")
            with ZipFile(folder/"archive.zip") as z:
                dst=folder/"output"
                cp._extract(z,"sample",dst)
                self.assertLess(abs(dst.stat().st_mtime-src.stat().st_mtime),2)
                with self.assertRaises(FileExistsError):
                    cp._extract(z,"sample",dst)

    def test_should_keep_models_and_exclude_personal_files(self) -> None:
        with TemporaryDirectory() as temp:
            root=Path(temp)
            for name in ("runs/model.json","runs/local-51a/long/auto/AutoSave_0001.Civ6Save",
                         "runs/local-51a/original/old.Civ6Save","runs/check-profile-X/cookies",
                         "runs/local-51a/UserOptions.txt","runs/multi-79/private.json",
                         "runs/observer.json","runs/secret.env","runs/local-51a/long/auto/prev/x.Civ6Save"):
                path=root/name
                path.parent.mkdir(exist_ok=True,parents=True)
                path.write_bytes(b"test")
            self.assertEqual(sorted(cp.files(root)),["runs/local-51a/long/auto/AutoSave_0001.Civ6Save",
                                                     "runs/model.json"])

    def test_should_reject_paths_and_unsafe_names(self) -> None:
        for name in ("..","../test","a:b","-x","a\\b","a/b",""):
            with self.subTest(name=name),self.assertRaises(ValueError):
                cp.label(name)
        self.assertEqual(cp.label("v052-test"),"v052-test")
