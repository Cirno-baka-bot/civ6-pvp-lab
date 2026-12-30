# 隔离长局的政体与政策

## 第 43 版改用游戏的政体确认标记

第 43 版实机日志 [local]从第 2 至 5042 条 PAIR5 与第 41 版相同。第 50 回合埃塞俄比亚换独裁、填卡后，换政体与换卡标记均为真、空槽为零，考虑政体标记仍为假。调用后收到 GovReviewed，接着有三座城的快照。第 5047、5048 条完成交棒，第 5165 条巴比伦结束行动。存档及指令复核 [local]确认 50 个整回合、100 手、1538 次指令。第 51 回合在[骑手近战](field-combat.md)前停止。客户端截图 [local]。

本机原版 Base/Assets/UI/Screens/GovernmentScreen.lua 第 629 行和工坊 3804214074 的 InGame/ExtendedPolicyCards/GovernmentScreen_MPT.lua 第 664 行都在刷新政体页时调用 `pPlayerCulture:SetGovernmentChangeConsidered(true)`。Base/Assets/UI/LaunchBar.lua 第 69 行读取 `GovernmentChangeConsidered()` 判断是否仍要提醒。本席开始本回合、更换政体、填满政策槽、考虑政体是不同状态。

第 43 版删除旧的尝试关闭通知逻辑。仅在本手政体和牌组均有回执、当前政体与牌组仍一致、空槽为零、两项变更标志均为真、当前阻塞仍是考虑更换政体且尚未确认时，调用上述方法一次。后续帧重查确认标记和阻塞，任一未完成均等待原有超时。不会请求跳过其他阻塞。GovReview 记录回合、席位、阻塞、当前政体、换政体、换卡、空槽、确认标记、预期政体及是否已确认牌组。GovReviewed 记录已回读的确认及阻塞消失。

[模拟信号](../client/test_government.lua)中关闭通知不可用时，旧包在第 2 回合停止。新包验证两席、不可重复、标记未回读、延迟与超时。运行 `python -m unittest -q test_long test_first` 检查，测试中的终局来自脚本。

## 实机政体提醒

第 41 版日志 [local]第 4950 和 4952 条分别确认独裁和四张政策。第 5043 条仍要求考虑更换政体。本机 Base/Assets/UI/Panels/NotificationPanel.lua 第 138、212、1087–1097、1288 行显示，左键开政体页，右键先检查本席和 CanUserDismiss。ActionPanel.lua 第 699–701 行使用 FindType 按玩家和类型查找通知。

第 42 版在[政体模块](../client/duo_government.lua)仅处理当前行动席已收到两条回执、仍处于该政体、卡槽全满且可由用户关闭的对应通知。请求一次后等待原引擎解除阻塞，保留原有超时和结束回合校验。用 `python -m unittest -q test_long test_first test_live_summary` 验证拒绝错席、错类型、不可关闭、通知缺失、延迟和持续阻塞。

第 42 版复测 [local]与上一版 PAIR5 第 2 至 5044 条完全相同。没有打印关闭提醒的请求。仅知道至少一项前提没有满足，现有日志无法区分通知缺失、不可关闭或状态标记不符。停测画面 [local]显示历史时刻，不能单凭截图确定阻塞原因。按重复失败规则暂停实机重试。下一步先逐项记录实际通知与权限，确认原版界面是否需要打开政体页。

## 早期实验

实验包 11 [local]只供独立游戏机使用。它会发出控制两个席位、宣战、移动和结束回合等命令。未安装到宿主游戏。七组回放复核 [local]均使用模拟接口，真实命令、实际对局、整局自博弈都为零。

## 原版与模组

- 原版 Base/Assets/UI/Screens/GovernmentScreen.lua 859–920 和模组 3804214074 的 InGame/ExtendedPolicyCards/GovernmentScreen_MPT.lua 894–957，均用本地回合、CanChangeGovernmentAtAll、GovernmentChangeMade、IsAllowStrategicCommands 和完成市政检查切换窗口。IsGovernmentUnlocked 使用哈希，GetAnarchyTurns 使用索引，RequestChangeGovernment 使用哈希。MPT 的替换入口位于 MultiplayerToolkits.modinfo 828–839。
- XP2 Data/Expansion1_Governments.xml 29–44 及 Expansion2_Governments.xml 9–11、68–70 声明层级和排序。酋邦没有 Tier，实验按零级处理。3475004450 的 KublaiKhan_Vietnam.sql 449–450 与 602–604 改写独裁和寡头的军事与外交槽。实际加载还受配置和其他脚本影响。
- 以原版 OnConfirmPolicies 和 MPT 同名函数核对清空槽位与按零起始槽号填入政策哈希的参数。运行时根据本席 GetSlotType、GetSlotPolicy 和 GetNumPolicySlots 读取实际槽位，不写死数量和顺序。

## 实验决策

只考虑已解锁、级别更高、没有动乱且免费换卡的时机。按最高可用层级构造菜单，按名称排序，用独立试验种子和席位在菜单中取一项。这个安排用于探索不同选择，尚未通过胜负学习政体优劣。提交前重查菜单、席位和权限。请求失败则停止，不支付金币或信仰。当前政体和变更标记均确认且出现槽位后才继续。随后重新读卡槽，先填受限槽再填通配槽，等完整牌组确认再结束本席行动。动乱、锁定、收费或原因不明的阻塞不会强行跳过。

## 复现和结果

旧包 09 在模拟的第 2 轮甲方因 ENDTURN_BLOCKING_CONSIDER_GOVERNMENT_CHANGE 停止。新版同一条件日志 [local]中，第 54–57 条确认独裁和新政策，第 71–74 条确认寡头和新政策。甲方新槽包括两个军事槽，乙方包括一个军事槽和一个外交槽。两席均从酋邦的两个槽变成四个槽。测试规定了两个选项、解锁、动乱、卡槽、可用政策和结局。这里的回合和胜者没有实战意义。

带本机游戏路径的验证会检查两份脚本的 SHA-256，摘取四个界面函数，在受限的模拟环境内执行。原版和 MPT 分别检查允许切换、动乱查询、切换请求和政策提交。测试还包括反馈延迟、拒绝、丢失、错误政体和胜利中断。普通单元测试无需游戏安装。

```powershell
python -m unittest -q test_long test_card_fit test_card_guest
python -c "from pathlib import Path; import sys; from test_long import government_probe; from client.opening_pack import scenario; from research_path import load; from client.check_duo import inspect_long; g=Path(sys.argv[1]); z=Path('runs/PairLong-11.zip'); print(inspect_long(government_probe(z,sorted(load(g).parents),scenario(g,Path('runs/opening-01.json'),1)[1],g).splitlines(),z))" $game
```

## 本轮包的复核构建

在项目根执行。以下示例改用新文件名，以免覆盖已有结果。保留常规打包命令，双兵候选仅由本次实验显式加入。[双兵训练和路径回归](team.md)另列。

```powershell
@'
import sys
from pathlib import Path
from client.duo_pack import _build
r=Path("runs")
_build(Path(sys.argv[1]),r/"opening-01.json",r/"new-team-long.zip",841729,381629,150,
       r/"strike-01.json",r/"volley-refined-01.json",expansion=True,cards=r/"cards-01.json",
       builder=r/"builder-01.json",districts=r/"district-01.json",campaign=r/"advance-01.json",
       joint=r/"support-01.json",strategy=r/"strategy-01.json",long_game=True,
       explore=r/"explore-02.json",border=r/"border-01.json",team=r/"team-02.json")
'@ | python - $game
```

## 尚未覆盖的部分

真实引擎可能在不同帧先后更新政体、槽位和换卡资格。仍需在隔离游戏里核对，尤其是文明额外槽位、政策失效和换卡窗口。总督、使者、时代献词、大人物与世界议会等仍可能阻塞交接。
