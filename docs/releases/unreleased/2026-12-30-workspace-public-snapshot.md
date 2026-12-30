---
type: docs
scope: workspace
audience: public
summary: 公布第 82 版研究代码、独立练习、实验手记和集结路线对照摘要
breaking: false
demo_ready: false
tests:
  - python -m compileall -q .
  - python fog_duel.py
  - python -m unittest -q test_fog_duel test_resource_signal test_lab_branch82
  - git diff --cached --check
artifacts:
  - README.md
  - RESEARCH.md
  - docs/journey.md
  - docs/duel82-summary.json
  - docs/mechanisms.md
---

## What changed

第 82 版研究快照提供离线训练、玩家信息隔离、实机控制与复核代码。公开历史从本快照开始。原始对局资料留在实验机，相关文档已标记本地资料。

## Why it matters

读者可独立运行迷雾侦察实验，并查看一组不同集结路线对射石炮生存和全军火力的影响。公开摘要保留两组逐回合生命值。

## Demo posture / limitations

独立练习的成绩只适用于该练习。快照不含游戏、第三方模组、原始对局或完整模型，无法直接复现实机续局。完整离线自博弈和真人 PvP 水平仍待验证。
