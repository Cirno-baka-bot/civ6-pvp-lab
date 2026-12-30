# 第 17 版伟人招募与科学家使用

## 第 47 版实机通过

巴比伦第 22 回合在 (27,20) 放置首都学院。第 41 回合，第 2978 至 2985 条指令与回执 [local]记录本席花费 30 点招募 GREAT_PERSON_INDIVIDUAL_EUCLID，核对归属后将单位 1835013 从 (26,21) 移到 (27,20)，同一手发动。游戏的伟人记录 [local]分别记录授予和发动，加速表 [local]记录教育尤里卡，未显示完成教育。此局由巴比伦先招到该科学家，不能重现第 45 版埃塞俄比亚先攒够点数的全过程。

## 第 45 版复现和第 46 版修正

第 56 回合本席资格检查已经通过，但日志 [local]记下 `RecruitCheck|56|0|first_claimant`，随后第 5814 条停止，没有发出招募指令。暂停后只打开了伟人面板 [local]。大科学家列 [local]显示 30/30 和可用的绿色招募按钮，模组显示名 MELODY。伟人记录 [local]中的当期科学家编号为 GREAT_PERSON_INDIVIDUAL_EUCLID，成本 30。

原版 Base/Assets/UI/Popups/GreatPeoplePopup.lua 第 700 至 728 行和工坊 3804214074 的 InGame/BetterGreatPeople/GreatPeoplePopup.lua 第 1279 行起区分当前与历史名单。当前名单用 CanRecruitPerson 检查资格，Claimant 可用于显示名称。此前控制器额外要求当前名单的 Claimant 为空，和本机可招募菜单冲突。日志只证明该字段非空，不能推断其值。

第 46 版连续两次核验本席资格、伟人身份、类别和成本，拒绝历史名单中已有的伟人。发送后仍须在历史名单中核对归属、回合及身份。测试包含非空字段下的可招募和不可招募两种情况，不发起金币或信仰购买。

## 第 44 版实机停测

第 56 回合埃塞俄比亚收到伟人招募提示。第 6274 条 [local]记录为 `refuse|recruit_changed`。没有发送招募指令。伟人日志 [local]只有当前名单的九条初始记录，没有本席招募资格信息。游戏库包含招募能力，不能据此认定当时能招募特定伟人。

第 45 版保留拒绝条件，增加 `RecruitCheck`，区分两次读取名单、身份与价格、历史归属、指令可用性、招募提示与席位检查。没有查询对方点数。运行 `python -m unittest -q test_long` 检验授权缺失、无候选、候选消失、重复与成本变化均不发出指令。实际拒绝原因尚待同类局面验证。

双席实验包 [local] · 新射击模型先手 [local] · 新射击模型后手 [local] · 逐手记录 [local]

第 16 版在模拟第二轮停于 ENDTURN_BLOCKING_CLAIM_GREAT_PERSON。第 17 版能在自己的回合处理招募，等科学家可动后跨回合前往学院。客户端需要在隔离环境中验证。以下是可复现的接口测试，伟人、点数、行动资格、效果事件和终局由测试提供，不能用于判断开局需要多少回合或哪方更强。

## 这组测试中的决定

|阶段|甲方|乙方|
|---|---|---|
|第二轮|招募欧几里得，核对归属|招募希帕蒂娅，核对归属|
|第三轮|绕开被占的格子，三次移动进入学院|绕开被占的格子，三次移动进入学院|
|第三轮抵达|发送发动命令，核对单位、伟人、事件和单位消失|同样核对。只给乙方记录每座图书馆额外 1 科技|
|第四轮|按普通图书馆的 2 科技估计货币还需 12 回合|按每座图书馆 3 科技估计货币还需 7 回合|

模拟乙方当前科研每轮 6，货币还需 50，另一个学院的图书馆四轮完工。按[生产预测](study.md)的假设，前四轮得到 24，剩余 26。普通图书馆让每轮产出升到 8，还要四轮。希帕蒂娅生效后升到 9，还要三轮。合计从八轮缩至七轮。该例没有测量真实完工顺序，也未把甲乙两方不同的科研速度拿来比较强弱。

## 代码依据

- 原版 ActionPanel.lua 第 112 行列出招募阻塞。GreatPeoplePopup.lua 第 265、702–728、886–893 行依照能力开关、当期名单、可招募判断、点数报价和个人编号请求招募。历史名单提供 Claimant、Class、Individual 与 TurnGranted。GameCapabilities.lua 的 HasCapability 查询 GameInfo.GameCapabilities。
- 模组 3804214074 的 MultiplayerToolkits.modinfo 第 1048、1054、1078–1087 行注册快捷键并替换伟人界面。BetterGreatPeople/GreatPeoplePopup.lua 第 1466–1473 行和 NewHotKeys/AutoRecruit_GreatPerson_HotKey.lua 第 101–108 行都用同一招募命令。快捷键自动招募初始关闭。实验不触发快捷键，不比较对手点数或招募资格。XP2 两个同名补充脚本中未找到另一份招募点击函数。
- 本机 UnitCommands.xml 第 42 行登记发动命令，未指定额外界面。Panels/UnitPanel.lua 第 468–471、2273–2282、2492–2514 行用于复核显隐、执行资格、次数与命令。GreatPeoplePopup.lua 第 962 行定义激活事件参数。测试按摘要读取三个招募函数和原版单位点击函数到内存，只向模拟接口提交。包中没有这些原版或 Mod 函数。
- WorldRankings.lua 第 1219 行遍历玩家区域，CitySupport.lua 第 657–658 行读取坐标。DistrictReplaces 给出文明专属替代。只走可见、属于本席的陆地，避开不可通行、可见占位和邻近可见外方单位。按格数广度优先搜索，下一步必须位于客户端可达集合且可以移动，不触发宣战。每次发令前重算。每步到达后检查移动力下降、伟人身份和剩余次数。后续路径仍受地形费用和临时阻挡影响。
- GreatPeople_Scientists.xml 第 29–30、52–55、203–206、535–552 行定义两位科学家的学院条件、激活修正及希帕蒂娅的赠送图书馆与永久科研加成。六项模组中未发现直接改动这两个修正标识的非本地化 XML 或 SQL 记录。打包校验原表摘要，运行时再核对加成类型、永久性、目标与参数。显示名字可能被模组改写，以数据库标识为准。

## 边界和复核

有多个可招募者时，按稳定标识排序并用实验序号与席位选取，尚未用胜负训练招募或跳过的价值。只用伟人点数。招募请求的回执须由历史名单确认。当前自动发动只适用于本控制器已确认招募、要求已完工学院且仅一次使用的大科学家。不包括大将军调度、圣地区域能力和需要多次使用的伟人。无可行路线时按游戏允许的待命操作处理。真实引擎的履历回合口径、事件顺序、赠送建筑与原生产队列的冲突、尤里卡导致的研究切换均待核实。若实际队首或研究项目意外改变，仍会保护性停机。

长局报告 [local] · 换边报告 [local] · 生产复核 [local]。三份包各通过十一组模拟场景。原十组日志去除包摘要后与第 16 版逐行一致。伟人测试四轮八手，共 38 条模拟确认。测试还覆盖拒绝、涨价、被抢、失联、延迟、重复或错席事件、变化的加成、资格变化、视野、掠夺和无可达格。日志能核对命令、回执和预测算术，无法单凭日志证明菜单真实完整。

```powershell
python -m unittest -q test_long test_study test_swap
python -m client.check_duo runs/long-17-people-fixture.log --long-archive runs/PairLong-17.zip
python -c "from pathlib import Path; import sys; from test_long import people_probe; from client.opening_pack import scenario; from research_path import load; g=Path(sys.argv[1]); z=Path('runs/PairLong-17.zip'); e=scenario(g,Path('runs/opening-01.json'),1)[1]; n=sorted(load(g).parents); assert people_probe(z,n,e,g)==people_probe(z,n,e)" $game
```

沿用[热座构建参数](launch.md)，输出到新文件。三个包共用实验模组标识，独立测试机一次只使用其中一份。未安装到宿主，未操作 Steam、键盘、鼠标或个人存档。没有真实整局样本。
