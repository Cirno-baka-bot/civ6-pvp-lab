# 第 15 版热座启动和新旧策略换边

两席同用新版 [local]　新版先手 [local]　新版后手 [local]

三个包分别用于独立测试环境的新局，有相同的实验模组 ID，不能同时安装。只在工作区构建。游戏与地图种子为 841729 和 381629，两个主要文明分别为 0 和 1，双方为无密码人类席位，联机速度，自动结束回合关闭。实际执行可发出双方游戏命令。未在宿主机部署，真实对局、实机命令和整局训练仍为零。

## 从准备到首手

验证报告 [local]包含第 14 版在延迟加载场景下的超时复现记录。测试进程仅在固定文件摘要匹配时，将本机界面函数载入受限的 Lua 环境。游戏网络、窗口、玩家、随机结果与时间由测试提供，未接管真实界面。

1. 本机 Base/Assets/UI/FrontEnd/MainMenu.lua 的 OnHotSeat 选择热座，Multiplayer/LobbyTypes.lua 对应 HOTSEAT 和 SERVER_TYPE_HOTSEAT。HostGame.lua 中 OnConfirmClick 采用城邦选择完整的情况，测试中的 HostGame 只记录本地模式。
2. 3804214074 的 MultiplayerToolkits.modinfo 第 222–235 行替换 StagingRoom。原版及 MPT 的 OnReadyButton 在热座调用 SetLocalReady 后启动。测试核对实际调用顺序与本地席位，未替游戏设置参数或连接服务。
3. LoadScreen.lua 第 457–497 行在 IsAnyMultiplayer 返回真时直接进入。InGame.lua 第 115 行也在此判断内处理热座。若返回假且未启用自动开始，测试保留开始按钮，不发送命令。自动开始分支仅模拟其返回值，未修改用户设置。
4. LoadScreenClose 触发原版 PlayerChange。按 [交接检查](handoff.md) 等待首次显示及原生回车处理。第 14 版在加载超过 30 秒时可能提前停机。第 15 版只在长局第一次接受换人前允许等待 120 秒，接受后仍按 30 秒无进展停止，总时限 3600 秒。时间来自界面的更新回调，不能代表现实等待时间。
5. 原版、MPT、多等 45 秒、模拟自动进入四条路径各完成 300 手，动作日志与无原版界面的控制组相同。手动进入、密码保护、超过首手等待上限均为零下令。原版脚本未放入实验包。

## 规则与模组

打包前核对 XP2 二进制、六个工坊目录的脚本摘要及八份清单的 UUID。运行时在首席接受交接前与交接后检查一次。依据为 Civ6Common.lua 中的 IsExpansion2Active、LeaderScene.lua 对 GetActiveMods 返回项 Id 的访问，以及 MPT 的 InGameTopOptionsMenu_MPT.lua 和准备房间对安装项的识别。实验要求 RULESET_EXPANSION_2、XP2、PairTrial 与指定六个激活项齐全。额外激活项仅在安装清单明确为官方内容时允许。未按订阅情况推断实际启用，不读玩家账户。

缺失一个模组、重复条目、意外第三方模组、未知来源、清单格式无效、规则集错误或首手开门后配置变化均在发出首条游戏命令前停止。模拟合计 16 个拒绝分支。当前无法确认实机 GetActiveMods 是否列出全部纯 UI 模组。若缺失，记录失败类型，不自行绕过。运行时身份检查无法验证远端文件内容、装载次序或全部条件效果。

## 两个模型分坐两席

换边回归 [local]使用[末箭模型](exchange.md)。仅当最后一名可射击者有两个或三个目标且所有战力差位于 −16 到 16 时，指定一席额外用四个系数评分。另一席仍用原有排序。其他策略相同。两份包除会话摘要和 shotSeat 外逐文件比较。两局都复查每条射击指令、目标坐标、伤害结果、席位和已确认标记。

|第 11 轮的模拟场景|甲的行动|乙的行动|
|---|---|---|
|新版先手 [local]|射 91 号，51 → 22|射 92 号，73 → 42|
|新版后手 [local]|射 92 号，73 → 42|射 91 号，51 → 22|

两局均在确认宣战后提供相同菜单，分别给出 56 条已确认动作。其余记录一致。每个包另外通过九组模拟回归。测试指定敌军血量和结局，不能据此评价哪一版强。实际的成对对战还需确认地图、文明、领袖和设置完全一致。

## 复核

在项目目录设置 $game 为游戏根目录。以下前两条只需要工作区，第三条还要本机游戏与模组脚本。

```powershell
python -m unittest -q test_long test_swap
python -m client.check_duo runs/swap-15-1-fixture.log --long-archive runs/PairSwap-15-1.zip
@'
from pathlib import Path
import sys
from test_long import verify_archive
from test_swap import swap_probe
from client.opening_pack import scenario
from client.check_duo import inspect_long
from client.session_rules import verify
from research_path import load
g=Path(sys.argv[1])
verify(g)
r=Path("runs")
z=r/"PairLong-15.zip"
nodes=sorted(load(g).parents)
edges=scenario(g,r/"opening-01.json",1)[1]
print([inspect_long(s.splitlines(),z).seat_snapshots for s in verify_archive(z,nodes,edges,g)])
print(len(swap_probe((r/"PairSwap-15-0.zip",r/"PairSwap-15-1.zip"),nodes,edges)))
'@ | python - $game
```

构建同版双席可复用[末箭构建命令](exchange.md)。构建对调策略的两份包用不同文件名，保留所有其他参数。

```powershell
@'
import sys
from pathlib import Path
from client.duo_pack import _build
r=Path("runs")
for seat in [0,1]:
 _build(Path(sys.argv[1]),r/"opening-01.json",r/f"new-swap-{seat}.zip",841729,381629,150,
       r/"strike-01.json",r/"volley-refined-01.json",expansion=True,cards=r/"cards-01.json",
       builder=r/"builder-01.json",districts=r/"district-01.json",campaign=r/"advance-01.json",
       joint=r/"support-01.json",strategy=r/"strategy-01.json",long_game=True,
       explore=r/"explore-02.json",border=r/"border-01.json",team=r/"team-02.json",governor=r/"governor-01.json",exchange=r/"exchange-single-01.json",shot_seat=seat)
'@ | python - $game
```
