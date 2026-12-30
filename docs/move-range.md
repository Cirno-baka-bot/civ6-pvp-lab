# 第 26 版 · 可走地块没有返回值时的行动

11 轮试跑包 [local] · 150 轮双席包 [local] · 模拟首局记录 [local] · 检查结果 [local]

本机 Base/Assets/UI/WorldView/SelectedUnit.lua 第 53 行查询可走地块。第 66 行在追加攻击标记前检查 nil，第 101 行也会先检查列表是否存在。原脚本只是绘制范围，没有规定缺失时 AI 该怎么走。项目的选择是没有确认的可走地块时不申请移动。保持现有的目标可见性和下令前合法性检查。

## 后手第一轮复现

在[首局联调](first-trial.md)的后手可达列表接口中，空表改成 nil。第 25 版在首轮后手报告 refuse|api。第 26 版用相同输入走完 11 轮，逐条结果与空表相同。改成布尔值 false 后仍拒绝。没有实机样本证明客户端会在什么情况下返回 nil。

- 侦察单位无法找到经确认的目的地时，仅在允许跳过时选择跳过。
- 进军不再为这个单位生成路线。已有路线在复验时失效会被拒绝。
- 开拓者可先在当前格合法建城。没有合法位置和可走列表时不选新地块。
- 建造者保留已经确认可执行的原地施工。科学家没有可走列表时不申请前往学院。

## 复核范围

菜单 [local]、长局 [local]、射手换边 [local]分别检查前端及动作执行。三份 150 轮包都通过 30 组菜单和 17 组模拟回合。第 26 版主包的 17 组动作与第 24 版去会话头后逐行相同。没有更改模型权重。首局试跑包与第 26 版主包只差回合限制和会话摘要。历史试跑包仍按第 24 版基线核验。

```powershell
python -m unittest -v test_first test_march test_settler test_builder_guest test_long
python -m client.first_trial --check runs/first-26-fixture.log runs/PairFirst-26.zip
python -m client.upgrade_pack $game runs/new-duel.zip
python -m client.first_trial --build $game runs/new-first.zip
```

所有包使用同一实验 Mod ID，只能在独立机里单独使用。新热座会控制双方。没有启动真实客户端，未完成整局 AI 自博弈或真人测试。主包 SHA-256 为 `9f7e709432cd64bbdfc607d8a60a31633fab364378c8a3ec3c3af0b3c376eaa6`。
