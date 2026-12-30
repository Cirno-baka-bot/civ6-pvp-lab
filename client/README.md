# SeatLab 本机热座检查

第 82 版从根目录运行 `python -m client.lab_audit82 "$game"`，只读核验 81a、82a、82b、82c 和第 81 版依赖，输出[集结选路对照](../docs/journey.md#集结时看不看刚发生的战斗)。`_build` 对应预试，`_paired` 为启用双解伤害判断的正式两组，均只在内存生成文件。warnings 是有受损记录的集结候选，exposures 是实际走入这些格子的移动回执。trace 依次为初档回合、格号、已损生命。received 是被攻击的回合、来源席位和记录伤害。测试用 `python -m unittest -q test_lab_branch82`，需要本机实验档和 texlua。游戏加载时会重建规则缓存，完整回归需在缓存稳定时运行。

第 81 版使用第 80 版环境。从根目录运行 `python -m client.lab_risk81 "$game"`，读取 55a、61c、62a、66b、68d、69a、70c、71a 的日志和存档，输出修正换手时序后的模型。固定结果为 `runs/risk-handoff-81.json`，早期 risk-model-81.json 只留作查错。运行 `python -m client.lab_route81 "$game" runs/local-81a/long` 核对 80a 和 81a 的实机回执，不安装或启动游戏。trajectory 中每行依次为初档编号、格号、已损生命和距离，siege 中为回合、部队、目标和伤害。用 `python -m unittest -q test_lab_risk81` 验证。详见[射石炮为什么该停一步](../docs/journey.md#射石炮为什么该停一步)。

第 80 版从根目录运行 `python -m client.lab_finance80 "$game" runs/local-80a/long`，向终端输出[换卡对照](../docs/journey.md#换一张卡能救八座城吗)的 JSON。需要第 79 版环境、55a 和 80a 本机实验记录及 g++。不启动游戏。测试用 `python -m unittest -q test_lab_finance80 test_lab_amenities79`。accounts 按换手记录精确金额，original 与 changed 的国库和产出用游戏统计表的整数，破产和厌战按原面板编号列出每城扣点。outside 两项单列第三方 62 的攻击。growth 只用 55a 选择增长参数。speed 测新分支，repeated_16 将相同输入合成 16 倍批次，pooled 合并 55a、64b 和新分支的输入测速，均含进程启动、打包和返回结果。

第 79 版从根目录运行 `python -m client.lab_amenities79 "$game" runs/local-79a/long`，用已有 64b、79a、前序断点、规则库和本机 Mod 复核[城市宜居度](../docs/journey.md#巴比伦六座城为何同时算错)。生成包仅驻留内存，命令向终端输出 JSON，不安装或启动。需要 texlua。测试用 `python -m unittest -q test_lab_amenities79 test_lab_branch64`。报告的 revised 只使用当手信息，posthoc 两项用了下一轮面板，仅供复盘。risk 中净粮与存粮按 1/256 计。

第 78 版用 `python -m client.lab_housing78 "$game"` 输出[增长训练与复验](../docs/journey.md#城市为什么突然长慢了)的 JSON。沿用第 76 版环境，另需本机 62a、64b、66b、68d、69a、71a 的实验目录。只读游戏和日志，临时编译，按 1、5、10 步分别取连续样本。训练和推演只看本席信息，`diagnosis` 中下一手的增长系数只供赛后查错。测试用 `python -m unittest -q test_lab_housing78 test_lab_orders77 test_lab_growth76`。

第 77 版核对[城市生产和政策加成](../docs/journey.md#面板上的十锤去哪了)。在下方第 76 版的环境中，运行 `python -m client.lab_orders77 "$game"`，用 55a 选择小数和溢出处理方法，复验 61c、70c，并核对 8 线程人口推演。另跑 `python -m client.lab_throne77 "$game"` 读取 57a 前史，单独估算军阀宝座持续生效的影响。两条命令只向终端输出 JSON，读取本机规则缓存、固定实验日志和存档。测试用 `python -m unittest -q test_lab_orders77`。不会启动游戏或调整实战策略。

第 76 版用本机 AI 记录测试[单城十回合预测](../docs/journey.md#新增人口吃哪块地)。从项目根运行 `python -m client.lab_fast76 "$game" --fit` 只读 55a，用 8 线程选参。去掉 `--fit` 核对 55a、61c、70c 全轨迹并测速。另用 `python -m client.lab_growth76 "$game"` 输出参考预测与误差。以上命令只向终端输出 JSON，需原规则库、Mod 及对应实验目录，原生版本还需 PATH 下的 g++、C++17 与线程支持，在临时目录编译。回归用 `python -m unittest -q test_lab_growth76 test_food_probe test_population_fit test_growth_check`。缺实机文件时部分测试会跳过。

`python -m client.lab_escape75 "$game"` 输出退路训练与初测，`python -m client.lab_confirm75 "$game"` 独立复核选择。`python -m unittest -q test_lab_escape75` 使用当前规则库、73 至 75 版本地数据与 texlua，核对可见输入、完整候选菜单和整包语法。脚本只生成到测试临时目录，不会安装。[第 75 版范围](../docs/journey.md#最后一步能不能换条路)

`python -m client.lab_pursuit74 "$game"` 重训完整视野决策树。`python -m client.lab_fog74` 在冻结模型上复验迷雾反例。两者都输出 JSON 到终端。`python -m unittest -q test_lab_pursuit74` 在有本机游戏、规则库、两版模型和 73 版实验数据时重训两版，检查两种移动选择的预期战损、遮挡和 Lua 一致性。依赖 texlua。只在临时目录生成第 201 回合候选脚本，不安装或启动游戏。[实验范围与结果](../docs/journey.md#追击后会挨几炮)

`python -m client.lab_contact73 "$game"` 在两张地图训练选城距离权重，在另三张测试，结果输出到终端。`python -m unittest -q test_lab_contact73` 复验模型、视野、只买一次、进军前近战和同档战果。实机记录检查需本机游戏、对应规则库、texlua、runs/contact-73.json 和 70c、72b、73a 至 73d 数据。缺实机样本时部分用例跳过。只在实验初档购买指定步兵，检查结果见[第 73 版实验](../docs/journey.md#买在哪里才来得及)。

`python -m unittest -q test_lab_gold72` 核对金币报价、角色、购兵与回执。实机复验需要本机 70c、72b、72d、72e 记录和 texlua。仅在固定 201 初档、首都、先手、库存和兵种一致时试买一次。菜单只含标准编制，城市中心的本席单位数只供观察，可否落位以游戏查询为准。菜单和实测库存变动分开记录。[第 72 版实验](../docs/journey.md#有钱能不能救城)

`python -m client.lab_audit71 "$game" runs/local-71a/long` 在本机离线核对 241 至 251 初档、两席交接、远射候选和恢复量。需同一套游戏文件、规则库、texlua 和前版实验记录。`python -m unittest -q test_lab_branch241` 验证菜单上下界、射击回执和退出顺序。exit_kind 只描述日志中的界面，胜负另查名人堂摘录 [local]。

`python -m client.lab_pressure70 runs/local-70c/long` 在核验过的完整日志上分析每席连续两回合攻击同一目标的结果，输出城防变化、各席的恢复量估计和未参与拟合的回合。要读取本机对应的游戏数据库核对规则。该结果只用于复盘。

`python -m client.lab_audit70 "$game" runs/local-70b/long --variant b` 核对第 201 回合读档、两席议会、科文、城市和战斗。目录和参数应配套，a 为旧伤害表，b 扩展战力范围，c 再允许受阻伟人走两格。使用 `python -m unittest -q test_lab_branch201 test_wounds test_field_audit` 验证截点、实战表与原训练表、路径、射击预览和实机回执。均只读档案，无安装或启动操作。

`python -m client.lab_audit69 "$game" runs/local-69a/long` 复核第 186 至 200 回合的研究读数、操作、换手与城市归属。`python -m unittest -q test_lab_branch186` 另验未解锁科技、错误输入和重载顺序差异。需要 texlua、游戏文件与对应的本地实验记录，均为离线核对。[研究和战报](../docs/journey.md#进度满了还没解锁)

`python -m client.lab_audit68 "$game" runs/local-68d/long` 复验首都军营、新城纪念碑、城市归属、逐步移动及研究中断。需要本机存档和 texlua。`python -m unittest -q test_lab_branch68` 另验通知换城、建筑未完成、受损、工期未知和前两次实机拒绝。[第 173 回合记录](../docs/journey.md#零产能也得选生产)

`python -m client.lab_land67 "$game"` 重跑两图选参、三图两批评估，输出 JSON。`python -m client.lab_losses67 "$game"` 按本机 runs/land-review-67.json 重放退步样本，输出两个版本的逐步记录和赛后静态最短路。`python -m unittest -q test_lab_land67` 核对视野、151 初档距离、重跑结果和隔离脚本。均不启动游戏。[实验边界](../docs/rally.md#海岸绕路实验)

`python -m client.lab_audit66 "$game" runs/local-66b/long` 在赛后核对 151 至 172 回合的操作、战斗、两席记忆和存档。`python -m unittest -q test_lab_branch66 test_field_audit` 另验读档时研究完成、同回合夺城与反击、173 初档只读采样。需要本机游戏、texlua 与相应实验记录，缺实机数据时部分测试会跳过。[中断现场](../docs/journey.md#夺城之后的粮仓)

`python -m client.lab_audit65 "$game" runs/local-65b/long --accept` 核对断点、两个玩家的城市接纳、生产队列及次回合归属。第一轮用 `python -m client.lab_audit65 "$game" runs/local-65a/long`，仅接管城市，未处理接纳通知。[实机核对](../docs/journey.md#城市先出现是否接纳还要选)

`python -m client.lab_pair_walk "$game"` 运行双单位记忆长度训练。仅使用本地地图与第 59 版选择器，输出 JSON，不启动游戏。[成绩与反例](../docs/rally.md#两支部队一起走)

`python -m client.lab_audit64 "$game" runs/local-64b/long` 复验第 130 至 143 回合读档、招募、让路、战斗和城市归属。复验第一轮用 `python -m client.lab_audit64 "$game" runs/local-64a/long --first`。owner_changes 按初档回合、格号、旧席位、新席位排列。只供赛后检查。两份实验均未改常规包。[手记](../docs/journey.md#同一盘棋为什么重读)

`python -m client.lab_audit130 "$game"` 按各自脚本摘要核对两次第 130 回合实验。63a 保留原件，63b 还会重建脚本核对。ClearExit 记录回合、席位、需要出城的单位、让路的伟人、目的格。CityTrace 记录可见城市的攻击列表与指定位置操作许可。只供诊断。[复盘](../docs/journey.md#一回合连续招募两次)

`python -m client.lab_audit117 "$game" runs/local-62a/long` 核对实机回执、每手指令额度、开局分歧、射击和存档。独立副本保留 Branch94 的事件名称，按实际回合和控制器摘要区分。[实验记录](../docs/seat-memory.md#第-117-回合续局)。

`python -m client.lab_walk "$game"` 从已核验的第 59 版包取出进军与探索代码，在两张图选记忆长度，在三张图复验。只输出 JSON，不启动游戏或写入模型。[实验边界](../docs/rally.md#记住刚离开的两格)。

用 `python -m client.lab_audit94 "$game" runs/local-61c/long` 复验 61c。只读取第 94 回合续局。检查两边的记忆、回执、连续自动档、作战结果与候选。普通新局包和断点实验分别核验。[过程和限制](../docs/seat-memory.md#直接续打)。

[第 94 回合读档](../docs/seat-memory.md)用 `python -m client.lab_probe94 "$game"` 离线检查两次实机记录。命令不会安装模组或启动游戏。独立实验文件由本机 _probe 在内存中生成，仅确认唯一的本地热座副本和埃塞先手，借用第 58 版的射击选择。普通对战包没有接管读档的入口。60b 实机附加的退出代码报错，未纳入生成器。

[第 59 版混编射击](../docs/mixed59.md)用 `python -m unittest -q test_mixed test_first` 验证。独立双席长局包和对应短测包使用已核验的权重。ShotMenu59 记录回执序号、回合、席位、候选数、原射手与目标、是否启用、新射手与目标。ShotOption59 按射手和目标编号排序，记录对应序号与行号、双方编号、地格、可见兵种、目标生命、ShotCheck 预览和可能的战力差上界。用 `python -m client.mixed_audit "$game" "$log"` 复算。近战配合需要额外的近战菜单，只核对射击绑定。旧包缺候选日志，不能用来重算未选目标。

[第 57 版交接](../docs/seat-memory.md)与[第 58 版候选](../docs/formation58.md)。`python -m unittest -q test_first test_wounds test_field_audit test_economy` 检查试跑包、射击、回执和未结束对局。RangedCap 记录回合、席位、攻击者、目标及两种战力差的 256 倍值。仅用于预览封顶且所有伤害都能击杀的普通远射。field_audit 的 precise 统计实际伤害与至少一张可行表相容的次数。普通包继续拒绝接管读档。

[第 56 版资源记录与伟人让位](../docs/player-view.md) · `python -m unittest -q test_resource_view test_first test_economy`。在本席进入时单独记录 Resource56，依次为回合、席位、关系、读取状态、自身正数、对手面板正数、连续可见差值。短横线表示无记录。只用于本地试验核对。第 55 版临时采样 lab_food.lua 限换人事件，未打进常规包。[实机证据](../docs/duel55.md)。

[第 54 版实机与第 55 版离线让位](../docs/duel54.md) · `python -m unittest -q test_economy test_field_audit test_first`。只在跳过被拒时处理大商人同类叠格。攻城审计需原始自动档和本机安装目录，可用 CIV6_ROOT 指定。

第 54 版隔离测试入口 `lab_menu.lua` 仅供一次性实验，普通包不启用。它在菜单初始化后尝试进入本地热座，需与现有 HostGame 的活动和使用标记在同一作用域。验证 `python -m unittest -q test_lab_menu`。脚本不负责退出、还原或拦截用户操作，不应常驻。

第 54 版[收城反例](../docs/scout-at-the-wall.md#再拿赢过的那局考一次)运行 `python -m unittest -q test_campaign test_duel_state test_first` 复核，保留第 53 版归档。

[第 52 版实机与第 53 版离线对照](../docs/scout-at-the-wall.md)使用 `python -m client.duel_state "$game" runs/local-52b/long` 核对回合初档，`python -m client.field_audit runs/local-52b/long` 对照战斗表。输出中的 interrupted 单列未确认攻击。session_watch 仅在已授权的单次实验中观察新日志及指定游戏进程，`python -m client.session_watch --help` 查看参数。调用方负责退出和文件恢复。

[双战士补刀](../docs/follow.md) · `python -m client.check_follow "$game" runs/follow-new-check.log` 复核冻结模型。通过后生成纯 Lua 排序函数，接收当前可见的普通战士菜单、是否起手和是否三选项阵形，返回选中行、异常原因及该项击杀和阵亡计数。不能作为热座包安装。

[战时生产与叠兵](../docs/war-production.md)用 `python -m unittest -v test_economy` 复算 87 次战时抽样及回执，检验中断局拒绝训练和战斗单位让位。第 51 版实验档运行 `python -m client.live_summary runs/local-51a/long`。第 52 版实机复跑通过第 66 回合。

第 50 版[议会](../docs/handoff.md)通过本席游戏接口提交普通决议。[实机统治胜利](../docs/conquest.md)运行 `python -m unittest -v test_congress test_conquest` 核对。协议单测 `python -m client.check_duo runs/local-50a/long/Lua.log --long-archive runs/PairDuel-50.zip` 保留最后一条被胜利打断的命令。中断归档工具 live_summary 仍限诊断停测。

第 49 版[边境模型](../docs/border.md)使用 `python -m client.train_border_history "$game" runs/new-border.json` 重训并写出独立地图报告。实机诊断使用 `python -m client.live_summary runs/local-49a/long`。第 61 回合出现[额外议会交接](../docs/handoff.md)，原始停止请求指向下一回合，核验到当前回合为止的存档。第 48 版因提前宣战未通过验收，没有安装。

第 46 版[伟人资格检查](../docs/people.md)和[单格绕行](../docs/rally.md)基于第 45 版实机日志。第 47 版[科技续选](../docs/upgrade-receipt.md)复用市政的完成与队列检查。运行 `python -m unittest -q test_long test_march test_rally test_live_summary test_first` 验证模拟菜单、打包控制器和已有实机记录。仅诊断本机试验，不加载私人存档训练。

第 43 版通过[政体交接](../docs/government.md)。第 44 版双席实测用 `python -m client.live_summary runs/local-44a/long` 复核。第 45 版限制同手探路折返并记录招募拒绝原因，用 `python -m unittest -q test_rally test_march test_wounds test_live_summary test_long test_first` 验证。[分段进军训练与对照](../docs/rally.md)使用 `python -m client.train_rally "$game" runs/new-rally.json`，只将训练地形交给低优先级计算客机，未见图由本机评估。构建仅装入核验过的权重。

第 42 版实机核验用 `python -m client.live_summary runs/local-42a/long`。推荐地图加载和出生平衡均已核对，政体提醒仍未解决。仅供诊断。

核验第 41 版真实开局、停测及第 42 版[政体提醒](../docs/government.md)用 `python -m client.live_summary runs/local-41a/long` 和 `python -m unittest -q test_live_summary test_long test_first test_pvp_map`。模拟换人不计胜负。

[第 41 版开拓者对照](../docs/settler.md)和[近战上限](../docs/field-combat.md)使用 `python -m unittest -q test_settler test_wounds test_first test_live_summary`。实机诊断用 `python -m client.live_summary runs/local-39a/long`。保留旧试跑包校验，训练输入和实战分档分别核对。双席包会下令，不要常驻安装。

第 38 版实机核验用 `python -m client.live_summary runs/local-38a/long`。本机记录回归用 `python -m unittest -q test_pvp_map test_live_summary`。详见[出生平衡及首都产出](../docs/pvp-map.md)和[市政续选与战斗](../docs/upgrade-receipt.md)。

第 36 版实机核对用 `python -m client.live_summary runs/local-36a/long`。试跑包与旧版归档用 `python -m unittest -q test_first test_pvp_map test_wounds`。详见[推荐图复查](../docs/pvp-map.md)。只读核验同时检查存档与造图参数，拒绝混用原版地图。

[第 32 版推荐图检查](../docs/pvp-map.md)运行 `python -m unittest -q test_duel test_first test_pvp_map test_live_summary`。实机记录用 `python -m client.live_summary runs/local-32a/long`。保留旧版普通盘古档头检查入口。新包检查 DWPangaea、出生重算、平衡完成及回退信号。

[第 30 版本机试验](../docs/local-duel.md)用 `python -m client.live_summary runs/local-26a/long4` 检查中断局。用 `python -m client.local_panels "$game" "$folder"` 只读核对临时面板，须指向已经准备好的目录。原包仅作模型与测试基线。只有在专用环境或当前用户明确授权的临时会话内才可运行自动热座，退出后撤回实验包。

[第 26 版移动修正](../docs/move-range.md)验证用 `python -m unittest -v test_first test_march test_settler test_builder_guest test_long`。首局构建使用第 26 版主包核对，旧试跑仍可检查。

[第 25 版首局试跑](../docs/first-trial.md)在独立机检查建房和前 11 轮交接。`python -m unittest -v test_first` 使用本机脚本和模拟接口。

[第 24 版升级](../docs/upgrade.md)仅供独立机，使用 `python -m client.upgrade_pack $game runs/new-upgrade.zip` 打包。验证用 `python -m unittest -q test_upgrade test_long`。

[第 23 版战士晋升](../docs/veteran.md)由 `python -m client.veteran_pack $game runs/new-veteran.zip` 构建。仅限隔离机自动双席，核验用 `python -m unittest -q test_veteran test_duel test_long`。

[第 22 版建城](../docs/found.md)核对原版与 MPT 按钮。仅专用热座预设接受已核对的地貌移除提示。

[第 21 版近战分组](../docs/formation.md)用 `python -m client.formation_pack $game runs/new-formation.zip` 构建，保留第 20 版自动开局行为。仅供独立机，核验用 `python -m unittest -q test_formation test_duel test_long`。

[第 20 版专用建房包](../docs/duel.md)由 `python -m client.duel_pack $game runs/new-duel.zip` 构建。只在独立机使用，进入新热座后会尝试自动开局并控制双方。核验用 `python -m unittest -v test_duel test_long`。

[第 19 版开拓者选路](../docs/settler.md)在本席可见地块中搜索三步内的出口，建城仍需游戏许可。运行 `python -m unittest -q test_settler test_team test_explore test_long test_swap`。实验包仅供独立图形机。

[第 18 版近战](../docs/contact.md)读取本席当前可见的普通战士攻击菜单，收到反馈后再重选。运行 `python -m unittest -q test_contact test_long test_swap`。离线查看逐击复盘 [local]，实验包限独立测试机。

[第 17 版](../docs/people.md)连接伟人招募、学院移动和后续科研预测。运行 `python -m unittest -q test_long test_study test_swap`。隔离实验包和模拟日志按版本一一配对。

运行 `python -m unittest -q test_refit_shot test_exchange` 检查[末箭复训](../docs/refit-shot.md)。候选文件不用于热座打包。

[第 16 版生产测试](../docs/study.md)使用本席队首、工期、研究与忠诚度。运行 `python -m unittest -q test_study test_long test_swap`，示例日志与对应长局包一同核验。

[新局与双席换边](../docs/launch.md)包含启动回调、激活模组和压缩包对照检查。运行 `python -m unittest -q test_long test_swap`。实验包使用相同的模组标识，每次在隔离环境中仅选一份。

[第 14 版实验](../docs/exchange.md)含使者与献词阻塞处理、末箭模型和离线逐箭对照。在项目根运行 `python -m unittest -q test_exchange test_long`。打包与训练均需明确指定实验路径，不安装到宿主。

专用长局包 12 用 `python -m client.check_governor` 复核晋升选择。见[总督训练、构建和 XP2 命令检查](../docs/governor.md)。只供隔离环境使用，不安装到宿主。

包 11 的[政体与换卡复核](../docs/government.md)包含专用打包命令。`python -m client.check_team` 在[双兵探路实验](../docs/team.md)中比较压缩包实装模型与原权重。

长局包 09 对本席已完成研究后的零进度单项队列增加[补选复核](../docs/strategy.md)。用 `python -m unittest -q test_long` 检查，短局仍保留已有研究。

长局包 08 修正首手交接并拒绝读档和编辑器。原版界面脚本的本地复核方法见[交接检查](../docs/handoff.md)。

双席长局同时使用 `--explore runs/explore-02.json --border runs/border-01.json` 时，允许在只看到相邻敌方领土时请求宣战。仅限专用隔离环境。见[边境寻城和回执测试](../docs/border.md)。

长局包可添加 `--explore runs/explore-02.json`，按本席已揭示范围和访问记录选步。见[地图训练和 Lua 对照](../docs/explore.md)。

完整控制器可显式启用 `--long-game`，用 `--long-archive` 对照日志和压缩包。仅限独立游戏测试机，参见[双席长局与万神殿](../docs/long-game.md)。

在 `--campaign` 模式增加 `--strategy runs/strategy-01.json` 可按当前文明解锁、研究成本和生产队首规划。只供隔离试验。见[训练、打包和验收](../docs/strategy.md)。

新版 `--campaign` 使用游戏路径预览，可另加 `--support runs/support-01.json` 判断一弓一近的配合。仅供隔离实验，见[使用与限制](../docs/support.md)。

双席命令使用 `--expansion --cards` 和 `--volley` 时可增加 `--campaign runs/advance-01.json`。启用 PAIR4 后会主动宣战和攻城，禁止部署在日常电脑。见[用法和限制](../docs/campaign.md)。

多城打包增加 `--districts runs/district-01.json` 可启用区域规划和落地确认。限隔离图形试验机，见[训练和校验](../docs/district.md)。

多城试验额外传入 `--builder runs/builder-01.json` 可启用建造者和六种普通陆地改良。只供隔离图形测试机，见[训练和验证](../docs/builder.md)。

多城打包可加 `--cards runs/cards-01.json`，启用免费换卡和 PAIR3 政策记录。仅限隔离测试机。训练和验证见[换卡试验](../docs/cards.md)。

双席打包增加可选 `--expansion`，启用多城指令和 PAIR2 日志。运行 `python -m client.refine_volley $game runs/new-refined.json` 训练新版集火。见[打包、核对和限制](../docs/empire.md)。仅限独立测试机。

运行 `python -m client.train_volley $game runs/new-volley.json` 训练远程排序。双席打包时增加 `--volley runs/new-volley.json`，见[指标、限制与复核](../docs/volley.md)。

**PairTrial 会控制两个本地席位并结束回合。** 仅限新开的隔离测试局。打包与范围见[双席检查](../docs/pair-trial.md)。用 `python -m client.check_duo runs/pair-05-normal-fixture.log --rounds 10` 验证示例记录，检查器不判断真实游戏胜负。

**OpeningTrial 会下令，仅供独立测试机。** 它与下方只读包分开。命令 `python -m client.train_opening $game runs/new-opening.json` 在计算虚拟机训练科文排序。逐项验证、仅工作区打包和限制见[开局实验](../docs/opening.md)。

独立的 [StrikeCheck](../docs/strike-check.md) 包由 `python -m client.strike_pack $game runs/strike-01.json runs/new.zip` 生成。只读检查一份当前席位的科文、标准单位生产、建城和相邻近战候选。仅供独立试验机，未安装或实机验证。

本机已部署 PvPLab-Calc。项目根目录运行 `python -m client.vm_check` 可启动一次无界面数值复核，见环境与限制 [local]。此命令不启动游戏或采样插件。

目的为验证两个本地玩家能否按顺序读取己方游戏界面候选。包没有操作玩家、自动过回合、存档写入、网络和学习代码。仅在热座中注册更新，两个本地人类席位是查询前提。此检查不保证其他参与者不存在。

## 本轮状态

原先安装的三个 SeatLab 文件已经核对并移出宿主机 Mods。此前没有得到已加载的记录。后续只在单独的测试机短时运行游戏。当前使用一次性验证包 [local]，与下述持续观测版本分开。

本次准备的 15 份旧热座自动存档和配置备份位于私有 runs/hotseat-preserved-20261228。原文件摘要已复核，没有使用旧档进行训练。运行新的测试局前须隔离旧自动档。创建新的热座可能导致游戏自行轮换自动档。

## 本地验证

从项目根运行，目标目录必须尚未存在。只打包到工作区。

```powershell
python client/build.py runs/SeatLab-next
texlua test_seat_probe.lua runs/SeatLab-next/SeatLab.lua
python -m unittest -q test_client_session
```

build.py 将 seat_probe.lua 与 observe.lua 组合成单份 UI 上下文。包名为 SeatLab - Local Hotseat Check。若在游戏额外内容里启用，下次进入任意双人热座会按秒读取本地席位并把变更摘要写入本机 Lua.log，测试后应停用。所记录的编号、单位类型、城市标准单位可生产列表和可见候选数量仅供本机核对，不作为训练样本。未记录玩家姓名、地图坐标或隐藏敌军。

## 实机验收

在单独的本地测试局中使用两个本地人类席位，确认只有两个主要文明，核对 Mod 生效与游戏开关。先从日志找到 SLAB1|loaded，再在双方回合各检查一次己方城市与单位。至少观察十个完整的先后手组合，并同时核对 UI 和 [测试案例](../docs/seat-probe.md)。若游戏聚焦不稳定、出现意外弹窗或无法确认当前席位，停止输入。

```powershell
$log = "$env:LOCALAPPDATA\Firaxis Games\Sid Meier's Civilization VI\Logs\Lua.log"
python client/check_session.py $log
```

仅接受从先手开始且只有一次加载的日志。重复的同回合同席位观测不增加回合数。拒绝错序、断档、重载、错误、格式异常和没有实测样本的日志。cities 和 units 是各快照中的对象出现次数，允许同一对象多次出现。rounds 只表示按顺序观察到两席，不证明双方实际执行了命令或结束了回合。若游戏的换手时序不符合假设，应首先核对事件顺序。
