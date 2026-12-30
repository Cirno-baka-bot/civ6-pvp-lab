"""从本地实验记录生成中文复盘，固定两道题，重抽伤害后比较先手。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from random import Random
import struct

import gpu_contact as gpu
from client.contact_pack import MODEL,REPORT,verified
from contact_fit import Setup,arena


def repeat(seed: int,count: int) -> list[Setup]:
    if not 1<=count<=gpu.MAX:
        raise ValueError("invalid sample size")
    start=arena(seed)
    rng=Random(140000000+seed)
    return [start._replace(rolls=tuple(rng.getrandbits(32) for _ in range(4))) for _ in range(count)]


def outcomes(buf: bytes) -> list[int]:
    """仅计先手一侧，保持后手策略不变。"""
    if not buf or len(buf)%40:
        raise ValueError("incomplete trace")
    result=[a-1 for a, in struct.iter_unpack("<16xI20x",buf)]
    if any(abs(x)>1 for x in result):
        raise ValueError("bad outcome")
    return result


def review(game: Path,path: Path) -> str:
    old=verified(game,MODEL,REPORT)
    raw=path.read_bytes()
    rows=[json.loads(row) for row in raw.splitlines()]
    if not rows or rows[0]["event"]!="start" or rows[-1]["event"]!="finished":
        raise ValueError("unfinished journal")
    for file,digest in rows[0]["files"].items():
        if file not in {"contact.cl","gpu_contact.py","fast_contact.cpp","fast_contact.py",
                        "strike_fit.py","code_probe.py","contact_fit.py"}:
            raise ValueError("unknown source")
        if hashlib.sha256((gpu.ROOT/file).read_bytes()).hexdigest()!=digest:
            raise ValueError("source changed since training")
    trial,=[r for r in rows if r["event"]=="training" and r["phase"]=="challenge"]
    candidate,=[r for r in rows if r["event"]=="candidate"]
    match,=[r for r in rows if r["event"]=="comparison" and r["seed"]==130000000]
    new=candidate["weights"]
    rounds=[r for r in rows if r["event"]=="epoch" and r["phase"]=="challenge"]
    if (trial["initial"]!=old or match["second"]!=old or match["first"]!=new
            or [r["number"] for r in rounds]!=list(range(1,trial["epochs"]+1))
            or not rounds or rounds[-1]["weights"]!=new or rounds[-1]["bouts"]!=candidate["bouts"]):
        raise ValueError("inconsistent trial")
    lines=["# 两个战士，谁先挥第一刀","",
           f"新策略用 {candidate['elapsed_s']:.3f} 秒练了 {candidate['bouts']:,} 次局部接战。"
           f"共 {len(rounds)} 轮，{sum(r['accepted'] for r in rounds)} 轮换了策略。","",
           f"冻结策略后另取 {match['pairs']:,} 个局面，各打两次，交换先后手。新策略 "
           f"{match['wins']:,} 胜、{match['ties']:,} 平、{match['losses']:,} 负，平局按半分，"
           f"得分 {match['score']:.4%}。按每组换边为一个样本，近似 95% 区间为 "
           f"{match['score']-match['half95']:.4%} 至 {match['score']+match['half95']:.4%}。","",
           "每场只有四名普通战士，每人最多出手一次，谁先减员谁输。无人阵亡算平。"
           "这里没有攻城、走位或后续回合。没有测真人胜率。","",
           "## 当时赢了，换一批伤害还赢吗","",
           "从复验中挑出两次结果变化的例子。固定血量、能打谁和后手策略，分别让新旧策略先动。"
           "每题重新抽 65,536 套伤害，两边共用抽样。这里只统计先手，不能代表所有局面。","",
           "|局面|先手血量|后手血量|原抽样旧 → 新|重抽旧得分|重抽新得分|",
           "|---|---|---|---|---:|---:|"]
    names=["负","平","胜"]
    with gpu.Device(gpu.cpu.tables()) as dev:
        for seed in (130000003,130000019):
            s=arena(seed)
            cases=repeat(seed,gpu.MAX)
            dev.upload(gpu.pack(cases))
            scores: list[float]=[]
            first: list[str]=[]
            for policy in (old,new):
                buf=dev.traces(policy,old)
                if buf[:40*512]!=gpu.cpu.reference(cases[:512],policy,old):
                    raise ValueError("repeat trace mismatch")
                counts=Counter(outcomes(buf))
                scores.append((counts[1]+counts[0]/2)/len(cases))
                first.append(names[outcomes(gpu.cpu.reference([s],policy,old))[0]+1])
            lines.append(f"|{seed}|{s.hp[:2]}|{s.hp[2:]}|{' → '.join(first)}|{scores[0]:.3%}|{scores[1]:.3%}|")
    lines.extend(["","## 每轮怎样决定换不换","",
                  "每轮 24 个候选挑战当时的策略，各打 4,096 组换边。分差为胜场减负场。"
                  "初选第一名必须领先，再打 12,288 组新局面仍领先才换。横线表示没有复试。","",
                  "|轮|初选最好分差|复试分差|结果|累计接战|","|---:|---:|---:|---|---:|"])
    for r in rounds:
        rematch=str(r["rematch"]) if r["retested"] else "—"
        decision="换" if r["accepted"] else "保留"
        lines.append(f"|{r['number']}|{max(r['margins'])}|{rematch}|{decision}|{r['bouts']:,}|")
    lines.extend(["","原始日志 SHA256 为 `"+hashlib.sha256(raw).hexdigest()+"`。",""])
    return "\n".join(lines)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("journal",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    result=review(args.game,args.journal)
    with args.output.open("x",encoding="utf8",newline="\n") as out:
        out.write(result)
