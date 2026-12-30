# 本机游戏与数据依据

Steam App 289070, Build ID 26595377.


以下路径以游戏目录为根，行号对应本次安装。

|位置|可直接核对的内容|
|---|---|
|Base/Assets/Gameplay/Data/Units.xml 第 772 行|基础勇士移动力 2、基础战斗力 20，Mod 最终效果需另核对|
|Base/Assets/UI/WorldView/SelectedUnit.lua 第 47、53 行|查询可攻击目标、可走地块|
|Base/Assets/UI/Panels/UnitPanel.lua 第 3352、3922、3924 行|调用战斗预览接口，接收计算结果|
|DLC/Expansion2/Binaries/Win64 下两份 GameCore_XP2 DLL|可检出 GetReachableMovement、SimulateAttackVersus 等名称。名称只说明有关联，不提供原始算法或可独立调用的接口|

在本机 Lua 中找到调用处，未找到这些入口的 Lua 函数定义。编译后的 DLL 可供游戏运行，不能从接口名读出原始 C++ 源文件、注释或结算顺序。[官方发布说明](https://store.steampowered.com/oldnews/?appgroupname=Sid+Meier%E2%80%99s+Civilization%C2%AE+VI&appids=289070&enddate=1488355200&feed=steam_community_announcements&l=english)说明当时的开发工具未附 DLL 源码。[公开工具文件清单](https://steamdb.info/depot/404351/)也未检索到 GameCore 或 .cpp。此结论只覆盖核查范围。

## 规则与样本

创意工坊根目录为 `D:\SteamLibrary\steamapps\workshop\content\289070`。存档头、Mod 清单、加载日志交叉核对到以下六项。

|编号|本地名称|
|---|---|
|3344571433|Team PVP 地图 4.61|
|3475004450|基础 4.86|
|3475173328|结社 3.93|
|2673025199|行业 1.01|
|3804214074|联机工具箱 2.4.4|
|3259466135|遇见所有文明加15时代分|

基础 Mod 的 bbg_script.lua 第 68 行定义战斗事件回调，第 2272 行注册。回调依赖游戏事件。第六项 action.sql 将遇见全部主要文明的普通与世界首次两个时刻奖励分别设为 15。原始数据见 DLC/Expansion2/Data/Expansion1_Moments.xml 第 284、285 行。早期核查记录为缺表。本轮重新读取的 DebugGameplay.sqlite 含 150 条 Moments，两项均为 15。缓存只作抽样对照，不能证明与历史局完全一致，见[规则核查](rules-probe.md)。

## 存档证据

首轮只读取 Multi/auto 直属的 79 份档。六席的得分与独立复盘表按回合匹配，复盘编号加一对应统计席位。第 4 席最后记录到 T76，其他到 T78。T59、63、65、68、72、76 均出现第 4 席失城和第 1 席占城。双方事件分别来自两张统计表，不含城市唯一标识。不能仅凭它们证明某条攻击命令造成某个结果。

下一步应在相邻档中找能独立标识同一座城市的记录，先验证 T59 前后城市归属，再检验另外五个时间点。缺少行动顺序、视野或随机状态时保留未知，不生成伪造的可玩存档。
