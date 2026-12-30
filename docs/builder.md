# 建造者的施工与路线

PairBuilder 第二版 [local]接入了路线模型 [local]、[多城排产](empire.md)及[免费换卡](cards.md)。包会发送命令并结束回合，仅供隔离图形测试机的新开热座测试，未安装到日常电脑。仍有十轮及时间上限。图形客户机缺失，已验证的实际对局为 0。

## 一个会改变行动的例子

测试中建造者有 3 次施工机会。第一格可以修农场，第二格可以开矿。若铁已揭示，优先前往铁矿。起初脚本在途中先修了农场，浪费了优先抵达铁矿的机会。回归测试发现这个问题后，改为同时比较脚下和附近的目标。在没有公开该资源时，测试只改变隐藏资源数据，完整指令记录逐行相同。此项只覆盖测试提供的可见性接口。

十轮记录 [local]用另一组固定的无可见资源输入。两席各排一名建造者，分别修农场、矿山、农场。每席由 3 次变 2 次、再变 1 次，最后地块改良成功且指定单位消失。共有 64 条确认指令，含 6 次施工。另测脚下不给资格、请求前资格撤销、错误改良、次数未减或扣两次、末次单位消失但无改良。测试中单位完工时间、科技资格、地块、移动次数和反馈均由脚本提供，不能推断实际哪回合能造出建造者。这些记录未用于训练。

## 本机证据和使用边界

已核对 XP2 与六个 Mod 的文件摘要。没有将缺表的 DebugGameplay.sqlite 用作当前规则，尚未确认真实开局的加载结果。

- Base/Assets/Gameplay/Data/Units.xml 第 752 行的建造者基础次数为 3。实际观察用 GetBuildCharges，3475004450/exploits/UnitFlagManager_BuilderCharges.lua 与 3804214074/InGame/BuilderChargesDisplay/UnitFlagManager_BuilderCharges_MPT.lua 的显示逻辑也读这个值。额外次数不会被当成固定的 3，路线每次最多预看 3 处。
- Base/Assets/Gameplay/Data/Improvements.xml 的地形、资源及基础产出表和 XP2 Data/Expansion2_Improvements.xml 的补充项仅作规则核对。比如原版农场加食物，矿山加生产，XP2 还有火山土等地貌。3475004450/civs_sql.sql 第 5 行调整渔船生产力，海上改良未纳入此次动作范围。
- Base/Assets/UI/ToolTips/PlotToolTip.lua 第 257 至 318 行参考 Improvement_ValidResources、Improvement_ValidTerrains 和 IsResourceVisible。XP2 UI/Replacements/CitySupport.lua 第 612 行参考 GetWorkerCount。只在本方当前可见的自有陆地读取施工候选。资源未对本席揭示时仅按地形考虑。移动前检查实时可达范围、相邻可见异方单位和是否触发战争。已知隐藏资源仍可能通过真实引擎的资格返回间接影响候选，需要双份受控实测。
- Base/Assets/UI/Panels/UnitPanel.lua 第 346、557 至 572、2553 至 2557 行确认普通改良的参数和请求。XP2 的 UnitPanel_Expansion2.lua 第 67 至 70 行将邻格特例和脚下施工分开。只用脚下普通操作，先取可选项目，再按项目复查，最后按哈希提交。每次验证同一单位同一位置、地块所有者、改良类型和次数。最后一次需见到新改良和原单位消失。若结果不明则停止或等待超时，不重发。

## 决策与目前的限制

启用时，城边有可见匹配资源或正在工作的候选地块，且没有现役建造者、在造建造者或未明队列尾项，才优先排一名建造者。两城同时空闲时排除两份重复订单。这个优先级是试验设定，还没有用胜负学习。当前不估计不同资源的战略价值或改良后的真实城市产出。

施工只考虑无地貌、无区域、无既有改良的自有可见陆地，以及农场、矿山、采石场、牧场、营地、种植园六类。未实现砍伐、修复、特殊改良、海上作业或穿越城市。目标依次考虑可见匹配资源、已工作的格子、其余候选。最多取 5 步范围内同一优先级的 10 处。每次只走一个可达邻格，再读实况。路线估计忽略丘陵、河流、道路、单位未来位置以及施工耗时。未到达目标时无法保证可施工。单手中已被拒绝的目标暂时排除，之后重新检查。

## 路线学习与复核

训练数据是合成的连通六邻接图，没有使用玩家档案、其他游戏策略或测试接口记录。把每走过一条边记为一步，若按顺序抵达三处的步数为 1、3、5，则目标值为 9。训练选择能让各目标抵达步数之和最小的第一处。对每个首选，后续顺序都取条件最优。因此这里比较的是首选质量，不等于真实工期。

[训练代码](../builder_fit.py)从零学习六项距离特征的整数排序，包含起点距离、最近与次近目标距离和下一站选择。PvPLab-Calc 单核低优先级训练 12,000 组，连同评估用时约 2.02 秒，峰值常驻 80,704 KiB。训练与同分布测试用距离特征去重。另测更分散的 4,096 组无障碍六边形距离题，独立种子 96，未与前一组按距离去重。所有稀疏题用独立排列枚举和导出 Lua 比较首选、候选分值和复核成本。

|条件题|优先最近格命中最优|模型首选命中最优|改善 / 退步|
|---|---:|---:|---:|
|同分布 3,000 组|2,556|3,000|444 / 0|
|稀疏题 [local] 4,096 组|3,328|4,078|761 / 11|

稀疏题有 18 次模型首选未达到最优。导出的 Lua 会逐项核算同一距离目标，模型分数用于打破最优解之间的平局。未声称局部距离最优等于 PvP 最优。

## 运行

```powershell
python -m client.train_builder $game runs/new-builder.json
python -m client.duo_pack $game runs/opening-01.json runs/new-builder.zip --game-seed 841729 --map-seed 381629 --rounds 10 --strike runs/strike-01.json --volley runs/volley-refined-01.json --expansion --cards runs/cards-01.json --builder runs/new-builder.json
python -m client.check_duo runs/builder-02-fixture.log --rounds 10
python -m unittest -q test_builder_fit test_builder_guest
```

--builder 需 --expansion，未启用时原命令不变。PAIR2 和 PAIR3 校验器可接受附路线的 move 和新 improve 记录。移动附带目标格索引、候选数、当前次数、模型原选索引。改良记录包含单位、坐标、次数、项目及后续反馈。旧版校验器不识别新增记录。校验通过只能说明协议一致，不能证明游戏实际结算。
