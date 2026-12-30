# 把研究选择和生产接起来

## 长局包 09 的补选复核

本机模组 3804214074 的 MultiplayerToolkits.modinfo 1098–1110 以 MPT_NO_IDLE_RESEARCH 控制补选脚本和针对 3475004450 的同名脚本覆盖。开启后，NoIdleResearch_Gameplay.lua 在首轮以外检查有对应产出的真人席位。空槽优先选可研究且剩余投入最大的项目。市政的具体比较依据随可用接口变化。关闭时平衡模组自身的 exploits/culture_fix.lua 也可能按索引填空。实际加载优先级尚待实机核实。

新版 [local]只在长局、开关明确开启、上次记录的研究已完成、当前项目不同且进度为零、队列只含该项时重新比较。下令前复查，收到目标一致的回执后再处理下一项。不能从队列证明谁选了这一项。保留有进度或来源条件不足的项目。旧包和短局不变。依据是原版 Screens/TechTree.lua 与 CivicsTree.lua 的队列索引，以及 Choosers/ResearchChooser.lua 和 CivicsChooser.lua 的单项替换请求。

在模拟第二轮提供候选与费用，本机补选脚本选了航海术和对外贸易。08 [local]原样保留，09 [local]根据当前单位解锁和政策需求改选箭术与技艺。此测试刻意限制候选，未模拟真实耗时，末尾注入的胜利无评估价值。另测多项排队、进度、开关关闭、队列未知、上一项未完成、队列突然改变、错误与超时回执。

```powershell
python -c "from pathlib import Path; import sys; from test_long import idle_probe; from client.opening_pack import scenario; from research_path import load; from client.check_duo import inspect_long; g=Path(sys.argv[1]); z=Path('runs/PairLong-09.zip'); print(inspect_long(idle_probe(z,sorted(load(g).parents),scenario(g,Path('runs/opening-01.json'),1)[1],g).splitlines(),z))" $game
```

## 原先的短局逻辑

双席试验包 04 [local]启用了科文与生产联动。仅存放在工作区，禁止安装到日常电脑。它在指定隔离热座局会发出研究、生产、移动、宣战、攻城和结束回合等请求。沿用[十轮限制](campaign.md)，尚无实机对战。包内没有游戏 UI 源码和游戏素材。

## 从玩家能看到的信息出发

旧的开局排序器给每席抽六个目标，每项研究算一步。在新的 `--strategy` 模式中，实际决策不再接收这些随机目标。打包入口仍核对旧开局参数，保留旧命令兼容性。每次科技或市政空闲时执行以下步骤。

1. 调用本机游戏自带的 GetFilteredUnlockableItems，只传当前行动席位。它依据文明、领袖特性、替代和排除关系过滤候选。读取实际 PrereqTech 与 PrereqCivic。这里只表示能解锁，执行生产还要逐城核对 CanProduce、库存与队列。
2. 统计已有陆军和城市队首在造单位。目前优先关注能提升近战、远程和攻城能力的单位，兼顾普通建筑、支持的区域、三张可用生产政策及相邻可见自有空地上的资源改良需求。每项通常计一份需求，尚未拥有该兵种时计两份。数量与权重是试验策略，仍需依靠胜负检验。
3. 从科文图扣除已完成项目，使用当前席位的费用减已投入进度。按每份需求的剩余投入选出至多六个候选。模型提出顺序，动态规划复核。共享前置只支付一次，嵌套目标按实际完成时间计分。没有受支持的解锁时在可选固定节点中继续比较。不对隐藏或随机前置作猜测。
4. 每次只提交一项引擎允许的研究。进手时已有研究就记录并保留，等待下次空闲。每城队首非空不改。空城优先补齐近战和远程，战时考虑攻城单位和兵种数量差。两座空城同时评估时不会重复给相同的缺兵需求计分。确认第一条指令后重新读队列与库存。

## 一次离线检查

接口记录 [local]的第一席从畜牧业走向箭术，模拟反馈授予箭术后才选择弓箭手。第二席的青铜器只差两点，先完成青铜器。第五轮第二席的两座城都空闲，首都生产弓箭手，分城生产开拓者。测试故意让菜单在铁不足时仍提供剑士，控制器未选。另有战时试验。

这些进度和回合均由测试夹具指定，不能据此推断在真实游戏中第三轮就能造弓箭手。记录共 44 条成对回执、20 个席位快照阶段。三项未归因的队首变化包括双方各一次已有的制陶术，以及分城出现的初始生产。核对器未将它们列为 AI 命令。

核对时将本机基础版与 XP2 的解锁筛选脚本送入限制可见函数的 texlua 环境，先校验文件摘要，仅在内存去掉一处 Lua 类型标注。用受控数据验证希腊席位只保留希腊重装步兵，罗马席位只保留普通枪兵。游戏对象、文明表子集、费用与动作反馈仍由夹具提供。没有运行游戏进程或加载整份数据库。

## 模型评估

训练输出 [local]来自 PvPLab-Calc。16,000 组训练，另有 4,000 组测试，六目标组合不重叠。费用基础来自本机 XML 的 124 个固定节点。已完成集合、部分进度与需求权重由程序生成，不含玩家档案。目标是在给定目标集上，让每项完成前累计消耗的研究量乘对应需求权重，合计尽量小。

|六个目标下的第一选择|达到最小代价的题数|
|---|---:|
|前置项目数量最少|2,642 / 4,000|
|剩余投入最低|3,525 / 4,000|
|每份需求的成本最低|3,908 / 4,000|
|学习排序，未经动态规划复核|3,943 / 4,000|

完整路径比较 [local]另选 256 组科技、256 组市政，每组五个目标，从空集合开始。两版均由 Lua 逐项选择，Python 逐步检查合法前置并独立枚举每组 120 个顺序。两版各走 18,775 步。旧排序有 311 组达到最优，新版含精确复核有 512 组达到最优。这个对比只说明固定目标、费用和需求条件下的研究顺序。它没有测量目标本身选得好不好，也没有模拟未来加速或游戏胜负。

## 本机证据与限制

- Base/Assets/UI/TechAndCivicUnlockables.lua 第 10、56、97、162 行和 XP2 对应加载器给出领袖与文明特性、替代和候选过滤。Base/Assets/UI/Screens/TechTree.lua 第 534 行调用同一接口。两个研究树和选择面板提供当前队列、费用与单项选择。
- Base/Assets/Gameplay/Data 下 Technologies、Civics、Units 和 Civilizations 的 XML，XP2 的删除、增加及费用修订，以及六项 Mod 指纹在本机核查。技术依赖使用[已有解析](opening.md)。3475004450 的 updataFourMonth.sql 第 20 行将希腊重装步兵基础战斗力改为 25，civs_sql.sql 第 287、297、299 行修改弓箭手、枪兵或希腊重装步兵的成本或淘汰条件。
- 3804214074 的 Config_NoIdleResearch.xml 注释与 DefaultValue 不一致，读取 GameConfiguration 实际开关。NoIdleResearch_Gameplay.lua 第 277 至 312 行在满足条件时可自动填入研究。界面只凭队首变化无法证明具体来源。日志 research 记录进入席位时的科文和开关，intent 记录模型首选、复核目标、需求数、总剩余量、下令项目和该项剩余量。自动补选可能使 AI 后续不再遇到空槽，仍需实机确认。
- 队首之外的在造单位、建筑与区域的全部后续条件、特殊文明技能收益和战争时机没有完整纳入。预设的兵种需求与军事优先级尚未用真实胜率校准。当前版本没有覆盖所有时代的终局运营。

## 复核入口

在项目根设置 $game 为本机游戏根目录。使用新的输出文件名。命令不会安装插件或打开游戏。

```powershell
python -m client.train_strategy $game runs/new-strategy.json
python -m client.check_strategy $game runs/opening-01.json runs/new-strategy.json runs/new-paths.json
python -m client.duo_pack $game runs/opening-01.json runs/new-strategy.zip --game-seed 841729 --map-seed 381629 --rounds 10 --strike runs/strike-01.json --volley runs/volley-refined-01.json --expansion --cards runs/cards-01.json --builder runs/builder-01.json --districts runs/district-01.json --campaign runs/advance-01.json --support runs/support-01.json --strategy runs/new-strategy.json
python -m unittest -q test_strategy_guest test_strategy_fit
python -m client.check_duo runs/campaign-04-strategy-fixture.log --rounds 10
```

导出核对摘要 [local]含压缩包摘要及五组模拟反馈核对结果。便携单测使用合成过滤器，test_strategy_guest.verify_archive 额外使用指定版本的本机脚本。
