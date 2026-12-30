"""只在单进程测试内替换一个席位的估计值，保留原模型、结算与先后手规则。"""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import contact_fit as fit
from client.contact_pack import MODEL,REPORT,verified
from gpu_contact import Journal,score
from strike_fit import outcomes


@lru_cache(maxsize=10000)
def precise(a: int,b: int) -> tuple[int,int]:
    if not 1<=a<=100 or not 1<=b<=100:
        raise ValueError("invalid health")
    delta=fit.WOUND[b]-fit.WOUND[a]
    joint=fit._joint()
    hit,counter=fit.bins(delta)
    if b>max(hit) and a>max(counter):
        return 0,0
    events=outcomes(a,b,delta)
    return (sum(n for n,k in zip(joint,events,strict=True) if k==1),
            sum(n for n,k in zip(joint,events,strict=True) if k==2))


def changes() -> tuple[int,int]:
    different=flips=0
    for a in range(1,101):
        for b in range(1,101):
            d=(20*fit.Q-fit.WOUND[a]+128)//fit.Q-(20*fit.Q-fit.WOUND[b]+128)//fit.Q
            x,y=fit.chances(a,b,d)
            u,v=precise(a,b)
            different+=(x,y)!=(u,v)
            flips+=(x>=y)!=(u>=v)
    return different,flips


def compare(weights: list[int],seed: int,n: int,enable: bool) -> dict[str,float]:
    """固定原版为对手。按对象身份区分两份相同的权重。"""
    candidate=weights.copy()
    original=fit.select
    result=bytearray()
    changed=0

    def choose(menu: list[fit.Strike],policy: fit.Policy) -> fit.Strike | None:
        nonlocal changed
        if policy is not candidate or not enable:
            return original(menu,policy)
        adjusted: list[fit.Strike]=[]
        for row in menu:
            kill,loss=precise(row.health,row.enemy)
            adjusted.append(row._replace(kill=kill,loss=loss))
        before=original(menu,policy)
        after=original(adjusted,policy)
        if (before[:2] if before else None)!=(after[:2] if after else None):
            changed+=1
        return after

    with patch.object(fit,"select",choose):
        for i in range(seed,seed+n):
            a,b=fit.paired(fit.arena(i),candidate,weights)
            result.extend(struct.pack("<16xI16xI",1+a,1-b))
    return dict(score(result),choice_changes=changed)


class PrecisionTests(unittest.TestCase):
    def test_should_rule_out_unsafe_target_from_fractional_strength(self) -> None:
        self.assertEqual(fit.chances(36,41,0),(0,0))
        kill,loss=precise(36,41)
        self.assertEqual(kill,0)
        self.assertAlmostEqual(loss/fit.SCALE,1/12,places=4)
        with self.assertRaises(ValueError):
            precise(0,41)

    def test_should_count_changed_probabilities_and_restore_selector(self) -> None:
        self.assertEqual(changes(),(888,35))
        original=fit.select
        self.assertEqual(compare([0]*10,150000000,256,False)["score"],0.5)
        self.assertGreater(compare([0]*10,150000000,256,True)["choice_changes"],0)
        self.assertIs(original,fit.select)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    with Journal(args.output) as log:
        weights=verified(args.game,MODEL,REPORT)
        log.record("probe",probe_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   weights=weights,changes=changes(),example=precise(36,41))
        check=compare(weights,150000000,1024,False)
        if check["score"]!=0.5 or check["half95"]!=0:
            raise ValueError("control mismatch")
        log.record("control",**check)
        for start in (150000000,160000000):
            report=compare(weights,start,65536,True)
            log.record("precision",seed=start,**report)
            print(json.dumps(report))
