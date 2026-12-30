"""在同一个离线游戏接口中重建整个控制器，核对重启前后的动作记录。"""
import shutil
import subprocess
import unittest
import zipfile

from client.first_trial import BODY,CHANGE,ROOT
from client.opening_pack import scenario
from research_path import load
from test_duel import GAME
from test_volley_guest import _run_extra

TRIAL=ROOT/"runs/PairDuel-57.zip"


def _restart_fixture(source: str) -> str:
    """只在临时测试脚本中插入重启点，不修改游戏入口或身份检查。"""
    replacements={
        "if not privateTrial() then return end":"""
if prior then trial.turn=prior.turn end
if not privateTrial() then return end""",
        "local function checkTrial()":"""
local pages={}
if prior then
    local read=dofile("client/read_memory.lua")
    trial.turn=prior.turn
    assert(Game.GetCurrentGameTurn()==trial.turn and Game.GetLocalPlayer()==0)
    turnCount=(trial.turn-start)*2
    elapsed=prior.elapsed
    sequence=prior[1].sequence
    assert(prior[0].sequence<sequence)
    for seat=0,1 do
        memory[seat],productionSeeds[seat]=read(prior[seat].lines,longTrial,trial.turn-1,seat,
                                               prior[seat].sequence,captureMemory)
    end
    print("FixtureRestored|"..trial.turn)
end
local function checkTrial()""",
        "for _,part in ipairs(parts) do print(part) end":"""
pages[trial.seat]={sequence=sequence+1,lines=parts}
for _,part in ipairs(parts) do print(part) end""",
        "    UI.RequestAction(ActionTypes.ACTION_ENDTURN)\nend\n\nlocal function directUnit":"""
    UI.RequestAction(ActionTypes.ACTION_ENDTURN)
    if trial.seat==0 and (trial.turn==5 or trial.turn==11 or trial.turn==83) then
        assert(not pending and state=="wait" and trial.turn==Game.GetCurrentGameTurn())
        campaign.close()
        people.close()
        upgrade.close()
        LuaEvents.PvpLabPair_Opening.Remove(opening)
        LuaEvents.PlayerChange_Close.Remove(closed)
        ContextPtr:ClearUpdate()
        pages.turn=trial.turn
        pages.elapsed=elapsed
        restart(pages)
    end
end

local function directUnit"""}
    for needle,new in replacements.items():
        if source.count(needle)!=1:
            raise ValueError("controller fixture boundary changed")
        source=source.replace(needle,new)
    return "local function restart(prior)\n"+source+"\nend\nrestart(nil)\n"


@unittest.skipUnless(shutil.which("texlua"),"requires Lua")
class MemoryTests(unittest.TestCase):
    def test_should_refuse_wrong_seat_session_turn_order_or_unfinished_state(self) -> None:
        result=subprocess.run(["texlua","client/test_seat_memory.lua"],cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(result.stdout.strip(),"memory ok")

    @unittest.skipUnless(TRIAL.is_file() and GAME.is_dir(),"local controller and game data")
    def test_fresh_controller_matches_every_continuous_order_and_resource_report(self) -> None:
        with zipfile.ZipFile(TRIAL) as z:
            body=z.read(BODY).decode()
            change=z.read(CHANGE).decode()
        self.assertNotIn("read_memory.lua",body)
        self.assertIn((ROOT/"client/seat_memory.lua").read_text(encoding="utf8"),body)
        self.assertIn((ROOT/"client/duo_economy.lua").read_text(encoding="utf8"),body)
        nodes=sorted(load(GAME).parents)
        edges=scenario(GAME,ROOT/"runs/opening-01.json",1)[1]

        def run(script: str) -> str:
            return _run_extra(script,change,nodes,edges,"long","test_campaign.lua")

        continuous=run(body)
        restarted=run(_restart_fixture(body))
        long=restarted.split("#SESSION#")[0]
        self.assertEqual([v for v in long.splitlines() if v.startswith("FixtureRestored|")],
                         ["FixtureRestored|5","FixtureRestored|11","FixtureRestored|83"])
        self.assertNotIn("SeatMemoryRejected",restarted)
        self.assertEqual(long.count("|end_requested"),300)
        self.assertIn("Resource56|83|0|peace|reported|-|RESOURCE_IRON=107|RESOURCE_IRON=-1",long)
        self.assertIn("|83|0|begin",long)
        self.assertEqual([s for s in restarted.splitlines() if not s.startswith("FixtureRestored|")],
                         continuous.splitlines())
