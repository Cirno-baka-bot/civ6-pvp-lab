# 双席总督实验

实验包 12 [local]只供隔离游戏环境使用，包含双方下令和结束回合逻辑。尚未安装到日常使用的游戏。旧包 11 在测试程序提供的任命提示前停在第一手。新版在同一测试里完成任命、派驻与晋升。八组回放 [local]使用模拟游戏接口，未产生真实胜负。

## 两个席位的选择

模拟记录 [local]人为限定可任命的普通总督为平伽拉，并在第二轮提供已就职状态和第二个头衔。目的在于检查双方能否作出不同的晋升决定。城市、产出、可用菜单、回合、头衔和最后的胜利事件均由测试设定。不能据此判断真实开局何时能拥有总督。

|第二轮的可见条件|甲方|乙方|
|---|---|---|
|派驻城市编号及人口|11 号城，5 人|12 号城，5 人|
|科技项目与剩余投入|箭术，50|畜牧业，25|
|市政项目与剩余投入|法典，20|法典，20|
|当前每回合科技与文化|2 和 25|25 和 2|
|晋升及确认记录|研究员，第 62–63 条|鉴赏家，第 77–78 条|

按平衡模组参数，在孤立计算里，5 人城市的研究员对应每回合 4 点科技，鉴赏家对应 3 点文化。甲方科技慢，乙方文化慢。晋升后的实际城市产出仍需客户端确认。测试只回传头衔和晋升状态，不伪造晋升后的产出。

## 依据与边界

- 游戏安装目录 DLC/Expansion2/UI/Additions 下的 GovernorPanel.lua 第 54–107、547–555 行，GovernorAssignmentChooser.lua 第 397–409 行，GovernorDetailsPanel.lua 第 159–188、370–380 行。实际命令传总督与晋升的索引。资格查询使用哈希，派驻还传城市所属玩家和城市编号。核对摘要后在内存中执行三个原版界面函数，用同一输入对照请求参数。游戏引擎及控件仍由测试提供。
- 使用本席可用头衔、总督列表、当前城市和引擎的任命、派驻、晋升资格。已有总督的城市不替换。优先处理项目已任命而未派驻的普通总督，选可派驻的人口最多的空城，然后考虑空城的新任命与已任命者的晋升。除下述两项外按独立试验种子、席位、已用头衔探索可用菜单。未学习总体任命偏好，也不接管项目之外任命的总督。派驻有回执不代表已经就职。
- DLC/Expansion2/Data/Expansion1_Governors.xml 把研究员和鉴赏家关联到平伽拉，原始每人口值均为 1。工坊 3475004450 的 civs_sql.sql 第 419–420 行分别把文化和科技改为 0.6 和 0.8。updataFourMonth.sql 第 487–488 行还修改了图书管理员的百分比加成。练习使用当前可见产出和两项晋升的直接增量，不另外模拟百分比叠加、尤里卡、鼓舞、增长或溢出。仅在两项均可用且已就职时核验动态修正表，值不一致时停止该次实验。
- 工坊 3475173328 的 secretSocieties.sql 改过四个结社总督的可派驻标记，还删除了两个市政授予头衔的关联。不能凭市政名称推断头衔到账，也不能把所有可派驻者当作普通总督。控制器读取 SecretSocieties，暂不选择结社，不会替玩家加入组织。未覆盖城邦派驻、既有总督调任或所有免费赠送情形。
- 请求前重新读取候选。任命与晋升核对花费一个头衔，派驻核对零消耗和城市、总督双向归属。未知阻塞不绕过。模拟测试含失联、反馈延迟、资格改变、无空位、失效总督、错误归属、错晋升、费用异常、规则变化和胜利中断。

## 训练与留出题

模型 [local]在 PvPLab-Calc 中用 8,000 道合成题比较 286 组整数权重。输入取本机固定科技和市政节点的 XML 基础成本为采样上限，按基础成本分组留出，检查训练与测试输入不重叠。人口 1–20，当前产出 1–100，单项剩余不超过当前产出 40 倍，按十分之一量化。范围外使用普通菜单探索。

每题比较两种晋升顺序，在 11 种假设的第二次晋升等待长度下，最小化两个项目完成时间之和再加较晚的完成时间。每种情况等权。等待长度和目标是研究设计，尚无实际对局统计。模型用四种等待长度预测顺序，最后按全部 11 种情况核对，若核对有严格优劣则采用核对结果。

导出包逐题对照 [local]共 2,000 题，其中 493 题两种顺序相同。仅按当前一次晋升估计时选错 42 题，模型独立预测错 13 题。Lua 与 Python 的两项评分逐题一致。这组结果针对局部任务，不表示实机结算准确率或胜率。

## 复核

在项目根运行，$game 是本机安装目录。包的私有打包入口保留已有实验配置，输出需使用新的文件名。

```powershell
python -m client.train_governor $game runs/new-governor.json
@'
import sys
from pathlib import Path
from client.duo_pack import _build
r=Path("runs")
_build(Path(sys.argv[1]),r/"opening-01.json",r/"new-governor-long.zip",841729,381629,150,
       r/"strike-01.json",r/"volley-refined-01.json",expansion=True,cards=r/"cards-01.json",
       builder=r/"builder-01.json",districts=r/"district-01.json",campaign=r/"advance-01.json",
       joint=r/"support-01.json",strategy=r/"strategy-01.json",long_game=True,
       explore=r/"explore-02.json",border=r/"border-01.json",team=r/"team-02.json",governor=r/"governor-01.json")
'@ | python - $game
python -m client.check_governor $game runs/governor-01.json runs/PairLong-12.zip runs/new-governor-review.json
python -c "from pathlib import Path; import sys; from test_governor import governor_probe; from client.opening_pack import scenario; from research_path import load; from client.check_duo import inspect_long; g=Path(sys.argv[1]); z=Path('runs/PairLong-12.zip'); print(inspect_long(governor_probe(z,sorted(load(g).parents),scenario(g,Path('runs/opening-01.json'),1)[1],g).splitlines(),z))" $game
python -m unittest -q test_governor test_long
```

上述构建和对照用已验证的 governor-01.json。若要检查新的训练结果，构建和校验命令同时换用新模型及新包路径。
