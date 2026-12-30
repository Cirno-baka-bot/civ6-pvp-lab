# 陆地探路训练

探路模型 [local]已进入双席实验包 [local]。评估数据 [local]核对了旧包和新包在三张未参加训练的地图上的选择。模型给游戏允许的下一步排序。没有启动游戏，实机对局和整局胜负训练均为 0。

## 为什么改探路

旧控制器在相邻位置中优先选一圈内未探索格子多的地方，再比较访问次数。普通勇士和侦察兵的基础视野是两格。视野开阔时相邻候选的第一圈通常已经全部可见，导致大部分候选同分。

上一轮 150 轮测试的 300 次等待另有原因。client/test_campaign.lua 为乙方提供空移动菜单，甲方只允许向前，遇到尚未开战的边境时停止。新包在这个条件下仍会等待。该测试只考核交接和终止，不能用于测量探索能力。

## 探路效果

每条路线最多 64 次相邻移动。到达某一步后，如果某个可能的对手出生点进入视野，计为发现。起点只用于初始化与事后计分。同一条路线评估多个可能的对手，角色不接收目标列表。按静态陆地连通性排除隔海和不连通的组合。

|测试范围|旧包发现数|新包发现数|旧包平均看过的陆地格|新包平均看过的陆地格|
|---|---:|---:|---:|---:|
|两格视野，固定方向顺序|12 / 84|22 / 84|103.5|166.3|
|两格视野，六种方向顺序|62 / 504|122 / 504|115.4|171.7|
|一格视野，六种方向顺序|63 / 504|104 / 504|108.8|124.0|

三张地图共 19 个陆地起点、84 种有方向的起点组合。六种顺序轮换同分候选的优先方向，包含固定顺序。504 次检查复用了这些组合。各条件不独立，不能当成对战场次。两格测试中，找到目标用首次发现步数计分，未找到按 65 步计罚，平均代价由 61.84 降到 58.42。

|地图|两格视野旧 → 新|一格视野旧 → 新|
|---|---:|---:|
|Balanced4|12 → 24 / 72|18 → 16 / 72|
|Balanced6|18 → 36 / 180|24 → 36 / 180|
|TSLEastAsiaStandard_XP2|32 → 62 / 252|21 → 52 / 252|

Balanced4 视野受限条件出现退步。没有拿这三张图回训。旧包和新包共核验 456 条路线、29,184 次选择，Lua 与 Python 逐步一致。两者共享邻接表，此检查不能证明邻接规则与真实引擎一致。

## 事实来源和假设

- 本机 Base/Assets/Gameplay/Data/Units.xml 中 UNIT_SCOUT 与 UNIT_WARRIOR 的 BaseSightRange 均为 2。3475004450/civs_sql.sql 修改了部分后续侦察兵种的视野。测试里的两格只代表理想无遮挡输入，一格用于压力测试。实际控制器直接读取当前玩家的 IsVisible 和 IsRevealed。
- 本机 Base/Assets/UI/WorldView/SelectedUnit.lua 第 53 行附近按控制区状态查询 GetReachableMovement。候选必须是本席可见、可达、无占用冲突的相邻陆地，且通过现有外交和移动资格检查。确认移动后更新本席访问次数。三圈中不可见的格子只查坐标和玩家是否揭示过，不查资源、单位、归属或地形。训练与 Lua 测试都不把真实目标坐标传给选步方法。
- 本机内置 Civ6Map 文件通过 SQLite 只读访问。取 Map 尺寸与横向环绕、Plots 地形与阻塞、StartPositions 主文明陆地起点，排除海洋、海岸、山脉和地图标记的不可通行格。取 Base/Assets/Gameplay/Data/Terrains.xml 的 Water 标记。未将地图收入导出包。六边形邻接采用奇数行右移的假设，核对地形后发现两张平衡图中有海洋紧邻陆地的格数分别为 0 和 0，反向错位时分别为 46 和 42。仍需实机对照。
- 训练使用 TSLEarthStandard_XP2 和 TSLEuropeStandard_XP2 的 68 个陆地起点。排除地球图中的海上起点。计算客机在一个低优先级核心上比较 64 组权重，选择同时提高可见陆地覆盖和降低首次发现代价的组合。普通视野目标权重为受限测试的两倍。每一步读取候选周围第一、第二、第三圈未揭示的格数，落点访问次数、相邻访问次数和可见相邻陆地数。局部目标与两倍权重是研究设定，未从真人战术拟合。
- 评估不模拟河流、森林遮挡、移动力、城防、国界变化、单位碰撞、建城偏移或对方行动。每一步代表一次选格。实局中遇到闭关边界仍可能在看见敌城前停下，当前宣战需要见城。接下来需检查敌方边界、发现城市后转入行军和多单位分工。

## 复核

游戏目录变量为 $game，在项目根使用新文件名。训练和校验只读游戏文件，脚本不会安装到宿主游戏。长局包包含自动下令逻辑，仅供独立游戏机实验。

```powershell
python -m client.train_explore $game runs/new-explore.json
python -m client.duo_pack $game runs/opening-01.json runs/new-search.zip --game-seed 841729 --map-seed 381629 --long-game --rounds 150 --strike runs/strike-01.json --volley runs/volley-refined-01.json --expansion --cards runs/cards-01.json --builder runs/builder-01.json --districts runs/district-01.json --campaign runs/advance-01.json --support runs/support-01.json --strategy runs/strategy-01.json --explore runs/new-explore.json
python -m client.check_explore $game runs/new-explore.json runs/PairLong-03.zip runs/new-search.zip runs/new-search-review.json
python -m client.check_duo runs/long-05-conquest-fixture.log --long-archive runs/PairLong-05.zip
python -m unittest -q test_explore test_long
```

检查器用固定旧脚本摘要以及当前源码和模型核对新脚本，再在限制了可用函数的 Lua 测试环境内运行。假接口访问隐藏地形、非本席视野或不相邻目标时立即报错。长局日志的 explore 记录对应移动键、六项输入和得分。核验器匹配下条移动和压缩包权重，不对日志来源作真实性背书。
