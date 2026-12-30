"""验证仅供隔离实验的菜单入口，不在普通包启用。"""
import hashlib
from pathlib import Path
import shutil
import subprocess
import unittest

from test_duel import GAME

ROOT = Path(__file__).resolve().parent
MENU = GAME / "Base/Assets/UI/FrontEnd/MainMenu.lua"


class MenuTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_open_only_one_local_hotseat_from_fresh_menu(self) -> None:
        result = subprocess.run(["texlua","client/test_lab_menu.lua"],check=True,capture_output=True,
                                cwd=ROOT,text=True)
        self.assertEqual(result.stdout.splitlines(),["LabMenu54|refused"]*10+["LabMenu54|enter"])

    @unittest.skipUnless(MENU.exists(),"local main menu")
    def test_should_use_native_hotseat_event_order(self) -> None:
        self.assertEqual(hashlib.sha256(MENU.read_bytes()).hexdigest(),
                         "e3e4a92efe63d09c3ffefd49f1a8c09767751ea192395e5ffcec6552fdcfdce9")
        native = MENU.read_text(encoding="utf-8-sig")
        show = native.split("function OnShow()",1)[1].split("function OnHide()",1)[0]
        self.assertLess(show.index("GameConfiguration.SetToDefaults()"),show.index("LuaEvents.UpdateFiraxisLiveState()"))
        callbacks = native.split("function OnHotSeat()",1)[1].split("Close()",1)[0]
        hook = (ROOT/"client/lab_menu.lua").read_text(encoding="utf8")
        self.assertEqual([s.strip().rstrip(";") for s in callbacks.splitlines() if s.strip()],
                         [s.strip() for s in hook.splitlines() if s.strip().startswith("LuaEvents.")][1:])
