"""核对历史存档观战导出，不读取本机玩家数据。"""

import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from known_probe import _Tree
from observer import _cities, _render, _tree


class ObserverTests(unittest.TestCase):
    def test_current_queue_investment(self) -> None:
        tree = _Tree(frozenset({"A"}), frozenset({"B"}), {"A": 220, "B": 109, "C": 40},
                     ("B", "C"), 123)
        data = _tree(tree)
        self.assertEqual((data["q"], data["v"], data["boost"], data["n"]), (("B", "C"), 109, True, 1))
        empty = _tree(_Tree(frozenset(), frozenset(), {}, (), 300))
        self.assertIsNone(empty["v"])
        self.assertFalse(empty["boost"])

    def test_city_identity_and_reject_ambiguous(self) -> None:
        tag = b"LOC_CITY_NAME_TEST"
        blob = bytes(44) + struct.pack("<I", len(tag)) + tag
        with patch("observer._groups", side_effect=lambda d, tag: [0] if tag == 15 else [len(d)]), \
                patch("observer._objects", return_value=[(65536, 12)]):
            self.assertEqual(_cities(blob, {}), {(0, 65536): tag.decode()})
            for malformed in (blob + blob, blob[:-1], bytes(33), bytes(20) + b"\x01" + blob[21:]):
                with self.assertRaises(ValueError):
                    _cities(malformed, {})

    def test_default_view_contains_only_historical_saves(self) -> None:
        template = Path(__file__).with_name("observer.template.html").read_text(encoding="utf8")
        for forbidden in ("__SOLO__", "setupDuel", "__BATTLE__", "solo?", "AI 近战"):
            self.assertNotIn(forbidden, template, forbidden)
        self.assertIn("六人历史局", template)

    def test_embedded_archive_and_no_overwrite(self) -> None:
        with TemporaryDirectory() as folder:
            path = Path(folder)
            data = path / "data.json"
            html = path / "view.html"
            data.write_text(json.dumps({"names": {"a": "</script>"}}), encoding="utf8")
            (path / "observer.template.html").write_text("__HISTORY__ __EVIDENCE__", encoding="utf8")
            with patch("observer._PATH", path):
                _render(data, html)
                self.assertNotIn("</script>", html.read_text(encoding="utf8"))
                with self.assertRaises(FileExistsError):
                    _render(data, html)
