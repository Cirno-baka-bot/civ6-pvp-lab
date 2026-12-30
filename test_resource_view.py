"""针对本机全球资源报告，在内存中执行原版取数函数并对照可显示的项目。"""
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from test_duel import GAME

ROOT=Path(__file__).parent
UI=GAME/"Base/Assets/UI"
NATIVE=UI/"Screens/GlobalResourcePopup.lua"


@unittest.skipUnless(NATIVE.is_file() and shutil.which("texlua"),"local resource UI and Lua")
class ReportTests(unittest.TestCase):
    def test_visible_resources_match_native_report_without_requesting_deals(self) -> None:
        for path,digest in (
                (NATIVE,"c62d04c76deca0175e08c24186625b9cadbf2bb2204be054573e6590b24fd759"),
                (UI/"PartialScreens/ReportsList.lua","bd3e16739ead2391fe5c2ac1e008b002574796c0938e18b97c17fd9f0bd03b57"),
                (UI/"Scripts/GameCapabilities.lua","0e81de39aa32033e4b3ed0660e72f6ca63f3f3bec28ec35d3b61ef780f1ceb0c")):
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),digest)
        native=NATIVE.read_text(encoding="utf-8-sig")
        subset=native[native.index("function IsAliveMajorCiv"):native.index("function RealizeRow")]
        lua=re.sub(r":(?:table|number|boolean|string)\b","",subset)
        self.assertIn("elseif kPlayerEntry.isMet or kPlayerEntry.isSelf then",native)
        self.assertIn("AmountLabel:SetText(kPlayerEntry.amount)",native)
        with TemporaryDirectory() as tmp:
            script=Path(tmp)/"check.lua"
            script.write_text(lua+"\n"+(ROOT/"client/test_resource_view.lua").read_text(encoding="utf8"),
                              encoding="utf8")
            run=subprocess.run(["texlua",str(script)],cwd=ROOT,text=True,capture_output=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertTrue(run.stdout.strip().endswith("resource view ok"))
            self.assertEqual(run.stdout.count("Resource56|9|0|war|reported|IRON=3,TEA=2|IRON=7|IRON=-10"),1)
            self.assertIn("Resource56|10|0|war|no_rows|IRON=3,TEA=2|-|-",run.stdout)
            self.assertIn("Resource56|11|0|war|reported|IRON=3,TEA=2|IRON=20|-",run.stdout)
