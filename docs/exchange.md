# 最后一箭与双席实验包 14

逐箭复盘 [local]　模型文件 [local]　热座实验包 [local]　复验结果 [local]

仅供隔离实验。模型根据当前可用的射击菜单排序。完整游戏中的移动、生产、科研、攻击资格、视野、战力预览与反馈仍需要正版游戏和其他控制器。未安装至宿主，真实对局及整局训练均为零。

## 哪一箭有差别

同一组局面打两遍，初始条件、各席位每次射击用到的随机档次相同，交换新旧模型。页面默认停在第 5 箭，左边是新版后手，右边是旧版后手。箭头所指为受击者，数字表示结算后的生命值。两个样本取自复验中三对三互射的第一组新版双胜与第一组新版双负。为方便观察分歧而选取，不能用于估计胜率。

- 编号 1100845，乙2 选择 51 血的甲1，打到 28 血。下一轮乙1 将甲1 击杀。旧版在相同位置把 73 血的甲3 打到 48 血，下一轮对方仍有两名射手存活。新版两局都赢。
- 编号 1100061，乙3 选择 41 血的甲1，打到 16 血。最终甲2 剩 1 血时等到反击机会。旧版选择 57 血的甲2，打到 30 血，下一轮完成击杀。新版两局都输。

## 如何训练

沿用 [XP2 单击计算](xp2-audit.md)与[远程候选](volley.md)。训练先验证本机程序、六项模组与旧模型输入，在 PvPLab-Calc 内使用单个低优先级核心。每边两人或三人，初始血量在 15 到 100 内抽样，满血时每个射手的相对战力在 −3 到 3 内抽样。射界为全连通或随机对称连接，每人至少有一个初始目标。这些是条件实验的输入，未声称地图能够产生每个局面。

双方轮流射击，每名存活射手一轮最多一箭。每次按剩余生命更新双方普通伤势，结算使用 1/256 精度的战力差与十二档随机伤害。各席位用独立的固定种子产生 16 位抽样值。决策只得到可射目标、目标血量、射手与目标编号，以及四舍五入后的战力差。显示精度是假设，实际客户端还需通过预览与伤害校验。没有走位、治疗、升级、城市和额外攻击。若双方还有人但彼此射不到就记平局。

每代扰动权重，换边打 160 组。领先者在另外 160 组与初始策略比较，改善才保留。共 64 代，只看局部胜负。第一版修改原有的 15 个系数，在 34,560 场训练和筛选后，8,192 组留出评估 [local]仅多胜 2 场，未采用。该历史模型早于单射手扩展，源码摘要已变，不直接用于打包。

第二版保留原有 15 个系数，单独训练一个射手有两三个目标的情况。四个输入依次为单箭致死概率、期望有效伤害除以 100、当前目标血量除以 100、战力差除以 20。31,360 场局部训练和筛选后，独立测试 [local]在 16,384 场多胜 45 场。冻结权重再用另 32,768 组换边复验。胜得 1 分，平得半分，负得 0 分。以每组两局的平均分为独立样本，按样本标准误的 1.96 倍估算区间，未校正多重比较。

|复验场景|新版胜|新版负|平局|得分率|
|---|---:|---:|---:|---:|
|两对两全可射|8201|8183|0|50.055%|
|三对三全可射|8268|8116|0|50.464%|
|两对两部分可射|4263|4248|7873|50.046%|
|三对三部分可射|3895|3850|8639|50.137%|
|合计|24627|24397|16512|50.175%|

近似区间为 50.126% 到 50.225%。405 组交换模型后新版成绩更好，269 组更差，32,094 组没有分差。两次留出共 617,985 次选箭与导出 Lua 一致。实验包中若有近远程协同机会，已有联动控制器仍可改变决定。复验不覆盖这种干预，也未证明真人对战实力。

## 使者与献词

第 12 版在模拟使者提示处停止。第 13 版 [local]和第 14 版 [local]包含九组双席接口测试。第 14 版除会话摘要外逐行相同。150 轮压力测试的 300 手、征服和科技等结局均由测试提供。

- Base/Assets/UI/PartialScreens/CityStates.lua 与 3804214074/InGame/BetterCityStates/CityStates_MPT.lua 的 OnConfirmPlacement 每枚使者各发一次。只处理当前阻塞，在本席已接触、未交战、允许派遣且可接收的城邦中选择。余额减少一枚且目标收到的本席影响增加才确认。允许一次增加两点，未推断宗主权或实际收益。
- DLC/Expansion2/UI/Additions/DedicationPopup.lua 的 OnConfirm 按所选 Index 发命令。按 GetPlayerNumAllowedCommemorations 和 GetPlayerCommemorateChoices 读取数量及选项，核对 GetPlayerActiveCommemorations。仅在本席进入提示时从空选择开始，逐个等回执。与原版一次发出所有命令的时序不同。若游戏等到全部选择才反馈，控制器将超时停止。未接管弹窗。
- 测试在本机用摘要校验上述三份回调，并在受限环境核对参数。新动作按选项顺序与实验种子探索，尚无使者和献词收益模型。模拟两席四枚使者和四项献词，包含多选、延迟、失联、错误、过期、提前终局。游戏实际命令仍为零。

## 复核与构建

在项目根设置 $game 为游戏目录。示例写入新的文件，保留旧模型。重训后可将测试和打包命令的模型路径换成新结果。复盘生成器专门核对冻结的第 14 版。

```powershell
python -m unittest -q test_exchange test_long test_volley_guest
python -m client.train_exchange $game runs/volley-refined-01.json runs/new-single.json --single
python -m client.check_exchange $game runs/volley-refined-01.json runs/exchange-single-01.json runs/new-repeat.json --repeat
python -m client.exchange_replay $game runs/new-exchange.html
python -m client.check_duo runs/long-14-counsel-fixture.log --long-archive runs/PairLong-14.zip
@'
import sys
from pathlib import Path
from client.duo_pack import _build
r=Path("runs")
_build(Path(sys.argv[1]),r/"opening-01.json",r/"new-long.zip",841729,381629,150,
       r/"strike-01.json",r/"volley-refined-01.json",expansion=True,cards=r/"cards-01.json",
       builder=r/"builder-01.json",districts=r/"district-01.json",campaign=r/"advance-01.json",
       joint=r/"support-01.json",strategy=r/"strategy-01.json",long_game=True,
       explore=r/"explore-02.json",border=r/"border-01.json",team=r/"team-02.json",governor=r/"governor-01.json",exchange=r/"exchange-single-01.json")
'@ | python - $game
python -c "from pathlib import Path; import sys; from test_long import counsel_probe; from client.opening_pack import scenario; from research_path import load; from client.check_duo import inspect_long; g=Path(sys.argv[1]); z=Path('runs/PairLong-14.zip'); print(inspect_long(counsel_probe(z,sorted(load(g).parents),scenario(g,Path('runs/opening-01.json'),1)[1],g).splitlines(),z))" $game
```
