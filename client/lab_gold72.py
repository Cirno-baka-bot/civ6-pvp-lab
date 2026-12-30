"""第 201 回合埃塞金币菜单实验。构建阶段不会启动游戏。"""
import hashlib
from pathlib import Path

from client.lab_branch68 import _seal
from client.lab_branch94 import CLIENT, _once
from client.lab_branch201 import _resume70c


def _panels(game: Path) -> None:
    base=game/"Base/Assets/UI/Panels/ProductionPanel.lua"
    patch=game.parents[1]/"workshop/content/289070/3344571433/UI/ProductionPanel_BugFix.lua"
    for path,expected in (
        (base,"1527d2fd8b2c82d38c228ba2dd75153b3c0bf721c934d1f7cc9cc9ddf98d337f"),
        (patch,"4c523c34821e81f4943f003e0321dd5f76a087bb45247c9f37ab3575c9f95794"),
    ):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError("unexpected production panel")


def _base72(game: Path) -> tuple[dict[str,bytes],bytes]:
    _panels(game)
    files=_resume70c(game)
    code=files["PairTrial.lua"].partition(b"\n")[2]
    menu=(CLIENT/"lab_gold72.lua").read_bytes()
    point=b"local function active()"
    code=_once(code,point,b"local menu72=(function()\n"+menu+b"\nend)()\n"+point)
    return files,code


def _buy72(game: Path) -> dict[str,bytes]:
    files,code=_base72(game)
    point=b"local function active()"
    action=(CLIENT/"lab_buy72.lua").read_bytes()
    code=_once(code,point,b"local buy72=(function()\n"+action+b"\nend)()\n"+point)
    marker=b"    local p=Players[trial.seat]\n    local city,view"
    code=_once(code,marker,b"    local p=Players[trial.seat]\n    if buy72(p) then return end\n    local city,view")
    end=b"        if turnCount==trial.rounds*2 then"
    code=_once(code,end,b'        if turnCount==20 then return finish("refuse|comparison_end") end\n'+end)
    files["PairTrial.lua"]=_seal(code)
    return files


def _probe72(game: Path) -> dict[str,bytes]:
    files,code=_base72(game)
    point=b"local function active()"
    start=code.index(b"    local city,view",code.index(point))
    end=code.index(b"\nend\n",start)
    code=code[:start]+b'''    if trial.turn~=201 or trial.seat~=0 or pending or commandCount~=0 then
        return finish("refuse|gold_scope")
    end
    if expected.stamp and elapsed-expected.stamp<1 then return end
    local menu=menu72(p,trial.seat)
    local mode=GameConfiguration.GetValue("GAME_TURN_LIMIT")
    local label="unknown"
    for _,key in ipairs({"TURNLIMIT_NONE","TURNLIMIT_CUSTOM","TURNLIMIT_GAMESPEED"}) do
        if mode==DB.MakeHash(key) or mode==key then label=key end
    end
    local configured=GameConfiguration.GetValue("GAME_MAX_TURNS")
    local effective=GameConfiguration.GetMaxTurns()
    local score=Game.IsVictoryEnabled("VICTORY_SCORE")
    print(table.concat({"Limits72",label,tostring(mode),tostring(configured),
        tostring(effective),tostring(score)},"|"))
    print(table.concat({"Gold72","begin",trial.turn,trial.seat,menu.balance,#menu.choices},"|"))
    for _,s in ipairs(menu.rows) do print("Gold72|"..s) end
    print("Gold72|end")
    if expected.stamp then return finish("refuse|gold_sampled") end
    expected.stamp=elapsed'''+code[end:]
    files["PairTrial.lua"]=_seal(code)
    return files


def _measure72(game: Path) -> dict[str,bytes]:
    """只测一笔下单后的状态变化，绝不继续行动。"""
    files=_buy72(game)
    body=files["PairTrial.lua"].partition(b"\n")[2]
    start=body.index(b"local function observe(p)\n    local target=before.target")
    end=body.index(b"\nend\n",start)
    code=(CLIENT/"lab_measure72.lua").read_bytes()
    files["PairTrial.lua"]=_seal(body[:start]+b"local function observe(p)\n"+code+body[end:])
    return files
