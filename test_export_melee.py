"""独立 Lua 解释器对照 Python 推理，模拟可见性和战斗预览接口。"""

from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from export_melee import _export
from melee import Preview, Vector, _exchange, choose
from train_melee import _load, _save


_HARNESS = """
local choose = dofile('policy.lua')
local busy, hidden, invalid, calls = false, false, false, 0
UI = {IsGameCoreBusy=function() return busy end}
Game = {GetLocalPlayer=function() return 0 end}
PlayersVisibility = {[0]={
    IsUnitVisible=function(self,u) return not hidden and not u.hidden end,
    IsVisible=function() return true end
}}
CombatTypes = {MELEE=5}
CombatResultParameters = {COMBAT_TYPE=1, ATTACKER=2, DEFENDER=3, DAMAGE_TO=4}
CombatManager = {SimulateAttackVersus=function(a,b)
    assert(not hidden and not b.hidden)
    calls = calls + 1
    if invalid then return nil end
    return {5, {[4]=a.damage}, {[4]=b.damage}}
end}
local unit = {}
function unit:GetOwner() return self.owner end
function unit:GetID() return self.id end
function unit:GetX() return 1 end
function unit:GetY() return 2 end
function unit:GetComponentID() return self end
function unit:GetMaxDamage() return 100 end
function unit:GetDamage() return 100-self.hp end
function unit:GetAttacksRemaining() return 1 end
function unit:IsEmbarked() return false end
function unit:GetCombat() return 20 end
local function new(owner,id,hp,damage)
    return setmetatable({owner=owner,id=id,hp=hp,damage=damage},{__index=unit})
end
local function run(expected, data)
    local options = {}
    for _,r in ipairs(data) do
        options[#options+1] = {source=new(0,r[1],r[3],r[5]),target=new(1,r[2],r[4],r[6])}
    end
    calls = 0
    busy = true
    assert(choose(options) == nil and calls == 0)
    busy, hidden = false, true
    assert(choose(options) == nil and calls == 0)
    hidden, invalid = false, true
    assert(choose(options) == nil)
    invalid, calls = false, 0
    local invisible = new(1,99,1,1)
    invisible.hidden = true
    options[#options+1] = {source=new(0,90,100,0),target=invisible}
    assert(choose(options) == options[expected] and calls == #data)
    assert(choose({options[1],options[1]}) == nil)
end
assert(choose({}) == nil)
"""


def _cases(weights: Vector, n: int) -> str:
    rng = Random(341987)
    lines = [_HARNESS]
    for _ in range(n):
        menu: list[Preview] = []
        enemy = [rng.randint(1, 100) for _ in range(rng.randint(2, 5))]
        for i in range(rng.randint(1, 4)):
            a = rng.randint(1, 100)
            for j, b in enumerate(enemy):
                u, v = _exchange(a, b, rng.randint(-5120, 5120), None)
                menu.append(Preview(i, j, a, b, a-u, b-v))
        selected = choose(menu, weights)
        assert selected is not None
        rows = ",".join("{%d,%d,%d,%d,%d,%d}" % (p.source, p.target, p.own_hp, p.enemy_hp,
                                                    p.taken, p.dealt) for p in menu)
        lines.append("run(%d,{%s})" % (menu.index(selected)+1, rows))
    return "\n".join(lines)


def _compare(exported: Path, weights: Vector, n: int) -> None:
    with TemporaryDirectory() as folder:
        root = Path(folder)
        shutil.copyfile(exported, root / "policy.lua")
        (root / "check.lua").write_text(_cases(weights, n), encoding="utf8")
        subprocess.run(["texlua", "check.lua"], cwd=root, check=True, timeout=30)


class ExportTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"), "跨语言核对需要 texlua")
    def test_visible_previews_match_python(self) -> None:
        with TemporaryDirectory() as folder:
            path = Path(folder)
            model = path / "m.json"
            rng = Random(4)
            w = _save(model, tuple(rng.uniform(-2, 2) for _ in range(20)))
            _export(model, path / "policy.lua")
            _compare(path / "policy.lua", w, 100)
            with self.assertRaises(FileExistsError):
                _export(model, path / "policy.lua")


if __name__ == "__main__":
    import sys
    _compare(Path(sys.argv[2]), _load(Path(sys.argv[1])), 1000)
    print("1000 menus OK")
