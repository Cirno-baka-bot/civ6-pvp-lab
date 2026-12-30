# 双席进军、攻城与终局检查

本文记录第一版。新版路径规划和近远程协同见[第二版实验](support.md)。

PairCampaign-01 [local] 会下令和结束回合。只保存在工作区，未安装。脚本无法鉴别虚拟机。只允许在独立图形测试机、新建的本地无密码双人热座试验中使用。仍受十轮、每手 64 次命令检查、等待 30 秒和总时限 600 秒约束。真实游戏对局数为 **0**。

## 从哪条游戏代码取证

|本机文件|核对用途|
|---|---|
|Base/Assets/Gameplay/Data/DiplomaticActions.xml 及 Base/Assets/UI/DiplomacyStatementSupport.lua 第 167 行|突袭战争资格键与检查参数|
|Base/Assets/UI/Popups/DeclareWarPopup.lua 第 39–80 行|对主文明请求宣战会话，等待双方正式进入战争状态|
|Base/Assets/UI/Panels/UnitPanel.lua 第 3465、3587、3890 行附近|分读城内和外防血量、守方组件及目标位置预览|
|Base/Assets/UI/Popups/RazeCity.lua 第 34–42 行与 XP2 的 RazeCity_Expansion2.lua|保留按钮使用 DESTROY 指令类别加 KEEP 参数。缺少常量、目标归属不匹配或不可下令时停止，禁止焚城或解放|
|Base/Assets/UI/PartialScreens/WorldRankings.lua 第 352、1842 行附近|检查胜利开关与原始首都归属|
|Base/Assets/UI/EndGame/EndGameMenu.lua 第 1039、1074、1345 行附近|等待正式胜方与胜利类型，收到胜利事件时立即暂停发令|

导出前核对 XP2 文件和六项 Mod 指纹。六项 Mod 中 3804214074 涉及城邦外交提示与胜利开关显示。这里不向城邦发出宣战指令。静态搜索未能证明运行时回调顺序或实际伤害。只接受本地双席 0 和 1，双方异队，科技、文化、征服开启，宗教关闭。其他胜利开关未限制。

## 训练了什么

训练输出 [local]来自 PvPLab-Calc。16,000 组成对竞争落点的合成图，3 到 7 个单位，每个单位 1 到 3 个候选格。标签由最大二分匹配计算。用感知机学习哪个单位先走、走哪格。不同种子的 4,000 道题中，按编号先到先得有 3,017 道达到最大可前进数，学习排序反复选择有 3,998 道达到，首步均保留最优解。可安排的 15,945 次移动中，先到先得安排了 14,907 次，学习排序安排了 15,943 次。导出 Lua 在执行每一步前复核最大匹配，之后重新读取能走的格子。

这些题只衡量单步抢位。没有用战斗脚本造胜负。游戏中的每一步仍需可见、可达、空置、陆地、无区域、无额外宣战且允许移动。仅陆战部队可以向已交战对手境内前进。扫描可动军队三格以内的可见城市，最后已知位置最多保留三轮。暂时只选缩短距离的格子，尚不能规划绕路、换位和长期围城。

## 怎么读对局记录

开启 PAIR4 时，控制器按己方视野和已见面资格尝试宣战，无交易或议和接口。发现城市即尝试宣战、战时优先排产陆军及按预览优先收城均是实验策略，尚未从胜负学到。城防使用实时预览和回执，未把普通近战随机数套在城墙上。远程只确认损伤，近战必须看到己方新城、对应单位进入目标格、征服来源正确和保留待办。每次交接依据本方城市列表更新失城信息。离线核对器按建城和占领坐标重建归属，策略不读取双方合并记录。

|模拟接口日志|期望检查|
|---|---|
|胜利晚到 [local]|假设第三轮保留原始首都，另一方还有分城，第四轮再保留分城。23 条已确认命令，两项生产快照没有对应下令记录，不能归给 AI|
|胜利先到 [local]|胜利先于近战反馈，最后一击记为未确认，夺都和全占不计|
|科技终局 [local]|记录科技胜利，不产生夺都记录|

三份日志均由 texlua 驱动导出包，数值和事件时间由测试代码提供。示例场景里的第四轮全占没有实战意义。all_recorded_cities_held_by 只说明双方在这份日志中建过的全部城市都已核对保留。缺少实机完整性验证时，不得据此对外报告全占或胜率。终局先于最后确认时按未完成处理。真实游戏可能在夺都时就结束。

## 复核命令

在项目根执行。打包需要新文件名，命令不会安装实验包。

```powershell
python -m client.train_advance $game runs/new-advance.json
python -m client.duo_pack $game runs/opening-01.json runs/new-campaign.zip --game-seed 841729 --map-seed 381629 --rounds 10 --strike runs/strike-01.json --volley runs/volley-refined-01.json --expansion --cards runs/cards-01.json --builder runs/builder-01.json --districts runs/district-01.json --campaign runs/new-advance.json
python -m unittest -q test_advance test_campaign
python -m client.check_duo runs/campaign-01-late-fixture.log --rounds 10
```

真实验证应先核对弹窗、热座外交回执、城区与城墙预览字段、单位行动消耗、占领后的城市编号、待保留队列和胜利通知顺序。若对方提前死亡，只等待胜利通知，绝不继续下令。游戏没有回执、队伍或配置异常时中止。
