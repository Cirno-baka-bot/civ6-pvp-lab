# 双席长局与万神殿

PairLong-03 [local] 含主动宣战、攻城、保留城市和结束双方回合的命令。只供独立游戏测试机使用。工作区内打包和核验无需启动游戏。真实客户端对局数仍为 0。

## 如何判断测试结果

复核摘要 [local]记录压缩包和每份日志的 SHA-256。以下四份日志均为模拟接口输入。指令由包内脚本选择，视野、回合变化、军队、产出和胜利回调由测试程序提供。它们用来验证执行顺序，禁止进入战绩和整局训练。脚本会重复等待，不能用这些回合数评价 AI 的水平。

|条件|预期行为与复核结果|
|---|---|
|敌城延迟出现 [local]|第 11 回合才见城并宣战。第 12 回合破墙、攻占并保留首都。第 13 回合保留另一城。收到征服事件时完成了 12 个双席轮次，另有甲的最后一手|
|文化胜利 [local]|乙方在第 12 轮交接后获胜，停止发令，无全占记录|
|指令中断 [local]|第 12 回合甲刚下达跳过指令就收到乙方胜利，末条指令保持未确认|
|无胜者 [local]|150 轮、300 手、326 次已确认动作。含 300 次跳过。第 151 轮入口截止，不给任一方记胜|

旧包继续按 PAIR1 至 PAIR4 和 1 至 10 轮核验。新增 PAIR5 只接受完整控制器和 11 至 150 轮。总时限为累计更新 3600 秒，每手 64 次决策检查，30 秒没有进展则停止。游戏更新暂停时不会累计时间。会记录已知阻塞枚举和原始值，未处理的弹窗保持原状。拒绝、超时、截断、混用版本和重复记录均无法通过完整对局校验。

首行记录两段 Lua 脚本的组合摘要、游戏和地图种子、轮数与独立探索序号。每方首次进入读自己的文明和领袖。日志核验需指定对应包，摘要用于发现错配，无来源认证能力。没有模拟标识的文件一律记为来源未核验。保留首都、所有已记录城市归属和引擎胜利分开统计。

## 本机代码对照

- 原版 Base/Assets/UI/LaunchBar.lua 第 138 行检查尚未成立和 CanCreatePantheon。原版 Choosers/PantheonChooser.lua 第 69、124 行和创意工坊 3804214074/InGame/BetterPantheonChooser/PantheonChooser.lua 第 279、355 行筛选类别、排除已属于万神殿或宗教的信条，传信条哈希和独占模式。
- 同一 Mod 的 Config_NoWaitPantheon.xml 默认关闭不排队。打开时依照脚本第 417 至 423 行比较本席信仰与动态门槛，未触碰弹窗。实际引擎能否在此时接受请求仍待实测。
- 由本席可选信条按标识排序，依据独立探索序号和席位取模选择。此处没有训练过信条强弱。请求前复查资格和占用，之后按本席 GetPantheon 对应的信条核对。错误、超时、提交前被抢、无可用选项均停止。
- test_long.verify_archive 使用指定版本原版与 Mod 文件摘要，取两个选择器的可选判断和确认函数，在内存中移除类型标注，用受限 Lua 环境对照夹具中的候选和请求。同时使用本机 XP2 解锁过滤脚本。未把游戏源码写入压缩包。

## 复核命令

在项目根目录使用游戏路径变量 $game，打包请选择新的文件名。

```powershell
python -m client.duo_pack $game runs/opening-01.json runs/new-long.zip --game-seed 841729 --map-seed 381629 --rounds 150 --long-game --choice-seed 0 --strike runs/strike-01.json --volley runs/volley-refined-01.json --expansion --cards runs/cards-01.json --builder runs/builder-01.json --districts runs/district-01.json --campaign runs/advance-01.json --support runs/support-01.json --strategy runs/strategy-01.json
python -m unittest -q test_long
python -m client.check_duo runs/long-03-conquest-fixture.log --long-archive runs/PairLong-03.zip
python -c "from pathlib import Path; import sys; from test_long import verify_archive; from client.opening_pack import scenario; from research_path import load; from client.check_duo import inspect_long; g=Path(sys.argv[1]); z=Path('runs/PairLong-03.zip'); print([inspect_long(s.splitlines(),z) for s in verify_archive(z,sorted(load(g).parents),scenario(g,Path('runs/opening-01.json'),1)[1],g)])" $game
```

最后一条命令使用固定的测试种子、探索序号 0 和上限 150。旧的 PairLong-01 是开发阶段输出，缺少独立探索字段，不参与本轮验收。

## 仍待实测

先在隔离游戏机 [local]核对首回合与双席十轮交接，再跑长局。需要检查真实玩家切换、战争迷雾、MPT 自动补选、万神殿请求、总督与政体通知和胜利结算。现有本机计算客机不能完成这些操作。未执行内置 AutoPlay，未动宿主 Steam、游戏或存档。
