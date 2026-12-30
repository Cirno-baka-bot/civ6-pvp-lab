# 热座首手与交接

## 第 50 版普通会议

实机投票 [local] · 控制器记录 [local] · [整局复盘](conquest.md)

client/duo_congress.lua 只在请求结束第二席行动后才接手。按 XP2 的 Game.GetCurrentTurnSegment() 区分普通会议与特别会议。用实际回合、阶段和席位防重，保持下一手的正常编号不变。重用原版换人窗口、暂停与权限检查。在本席菜单内按种子选方向和目标，按原始目标索引减一，按投票限制过滤讨论。单项只投一张免费票，检查费用、选项和席位后再提交。缺少合法依据时停止。投票选择未按胜率优化。

第 61 回合两方对雇佣兵公司和移民条约各投一票。确认两项决议在游戏日志中结算，两方在第 62 回合各自生产和移动，第 63 回合初存档存在。投票日志的目标 ID 与命令使用的菜单下标语义不同，回归核对议案、方向、席位与票数。特别会议只做离线注入。赛后打开观看时仍见议会介绍弹窗，实际投票和回合交接已经完成。

离线把两个议会阶段插入第 61 回合后，调用本机原版 PlayerChange.lua 和模拟引擎。304 次弹窗交接，300 手普通行动，四次议会提交，常规决策记录与无会议对照组一致。运行 `python -m unittest -v test_congress test_first`。

## 第 49 版世界议会中断

第 61 回合两席均已请求结束。第 6403 条记录后，原版 PlayerChange 再次显示第 61 回合。控制器预期第 62 回合第一席，在等候 30 秒后停止。原始记录 [local] · 停测画面 [local] · 归档核验 [local]。122 手、1873 条已确认指令、61 份回合初存档。rounds 表示双方提交结束请求的轮数，不能证明议会结算完成。

停测归档后手动打开玩家 1 的换人窗口，出现世界议会 [local]。打开投票页 [local]后未投票，退出游戏。当前试验已关闭外交胜利，仍进入议会。六个启用工坊目录的 modinfo 与 Lua 中未查到替换 WorldCongressPopup 或两个阶段事件的脚本。XP2 的 UI/Additions/WorldCongressIntro.lua 第 150–151 行监听阶段，WorldCongressBetweenTurns.lua 第 163、223–224 行更新玩家阶段。WorldCongressPopup.lua 第 2224–2271 行分开处理决议和讨论，提交议会行动后请求结束。尚未采集当前两席的实际事件顺序。

client/duo_guest.lua 在请求结束前推进预期回合。归档器仅在第二席结束后、下一手尚未开始且超时的情况下，检查两个事件之间原版换人日志的唯一回合号。显示上一回合且没有下一份档才按上一回合核验。缺失、矛盾、重复记录均拒绝。保留原始停止行，禁用训练。该修正只解决归档，不自动投票。

[第 15 版](launch.md)将验证范围扩展至本机主菜单、准备房间和加载页的回调，首手接受换人前独立计时。

实验包 08 [local]只限独立图形测试机，未装入宿主。长局参数见[边境寻城](border.md)。复核结果 [local]按每组已记录席位快照、确认指令计数。

本机 Base/Assets/UI/InGame.xml 初始隐藏 PlayerChange。Popups/PlayerChange.lua 中关闭加载画面、本地回合开始和显示换人控件分开执行，显示事件也可能早于按钮就绪。对六项模组清单的检查未发现替换这一界面。

- 原版代码在测试进程内执行，文件摘要由 test_long.py 校验。控件、网络、暂停和引擎由 test_handoff.lua 模拟。旧包 06 在首手等待超时。新版每约四分之一秒复查可用性，只有界面接受后才执行一次原版回车处理，等同一席位、同一回合的关闭事件后行动。30 秒无进展停止。
- 拒绝存档、地图编辑器、密码保护和过早的关闭事件。仅用于专用新局。加载页能否在热座自动进入仍待实测。
- 08 的 150 轮模拟中，原版脚本交接的日志与基础测试完全一致。另核对了文化胜利、指令被胜利中断、看到城市再进攻及接触边境后进攻。胜利由测试注入。尚无真实游戏指令、胜负或整局训练。

在项目目录运行，$game 为本机安装根目录。仅传入游戏路径时才会检查原版脚本。

```powershell
python -c "from pathlib import Path; import sys; from test_long import verify_archive; from client.opening_pack import scenario; from research_path import load; from client.check_duo import inspect_long; g=Path(sys.argv[1]); z=Path('runs/PairLong-08.zip'); print([inspect_long(s.splitlines(),z).seat_snapshots for s in verify_archive(z,sorted(load(g).parents),scenario(g,Path('runs/opening-01.json'),1)[1],g)])" $game
```
