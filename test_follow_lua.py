"""Lua 导出排序与 Python 的独立抽样核验。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from client.check_follow import CHECK,evaluate,module


class FollowLuaTests(unittest.TestCase):
    def test_should_match_both_seats_and_refuse_malformed_menus(self) -> None:
        models=([0]*10,list(range(-4,6)))
        code=module(2,models)
        extra="""
local rows={{actor=1,enemy=1,health=37,hp=51,delta=-1}}
local _,reason=rank(rows,true,false)
assert(reason=="unsupported")
rows[2]=rows[1]
_,reason=rank(rows,false,true)
assert(reason=="unsupported")
rows[2]=nil
rows[1].health=500
_,reason=rank(rows,false,true)
assert(reason=="unsupported")
"""
        with TemporaryDirectory() as tmp:
            script=Path(tmp)/"check.lua"
            script.write_text("local rank=(function()\n"+code+"\nend)()\n"+extra+CHECK,encoding="utf8")
            result=evaluate(script,2,models,180000000,512)
            checked,holds=result["checked"],result["holds"]
            assert isinstance(checked,int) and isinstance(holds,int)
            self.assertGreater(checked,512)
            self.assertGreater(holds,0)
            with self.assertRaises(ValueError):
                evaluate(script,2,models,1,8)
        with self.assertRaises(ValueError):
            module(0,models)
