# 第 22 版建城许可

独立机双席包 [local] · 核对记录 [local] · 双方建城模拟 [local]

第 21 版遇到任何非空的建城结果表时拒绝建立首都，在分城位置也会跳过建城。用该包重放本席可见森林、游戏许可且只提示移除地貌的输入，首回合在第一条指令前出现 found_unconfirmed。

原版 Base/Assets/UI/Panels/UnitPanel.lua 的 FOUND_CITY 分支先看操作许可。OnUnitActionClicked_FoundCity 对非空结果打开确认框，FEATURE_TYPE 是地貌移除提示。工坊 3804214074 的 MultiplayerToolkits.modinfo 以 200000 顺序替换 UnitPanel，InGame/InstantFoundCity/UnitPanel_MPT.lua 中同名函数直接提交建城。对原版和 Mod 函数分别试验空结果、地貌提示、界面未准备、无选中单位等共 10 种情况。按钮和游戏命令由隔离测试接收。

沿用[专用热座设置](duel.md)，仅此类包可接受单一地貌提示。必须获得游戏许可、本席能看见地块、结果能找到对应地貌且与该地块一致。重新检查开拓者、位置、许可和地貌后才申请，仍等同格新城与开拓者消失。未知提示、许可变化或无法核对的地貌不能当作允许建城。其他开局包保留原行为。此修改不涉及是否值得移除地貌，首都仍只尝试原地建立。海上开局等不能原地建城的情况尚未解决。

三份包各测试 15 组局面与 30 组菜单场景 [local]，原有 14 组去掉会话头后与上一版相同。换边记录 [local]仅改变射手模型分配。新场景模拟双方分别建立首都、合计三座分城，收到五个回执。地貌、许可、城市产生、回合及终局均由测试提供，记录中的科技胜利不可用于训练。没有打开宿主客户端或计入实机战绩。

```powershell
python -m unittest -q test_duel test_long
python -m client.check_duo runs/long-22-feature-fixture.log --long-archive runs/PairDuel-22.zip
```
