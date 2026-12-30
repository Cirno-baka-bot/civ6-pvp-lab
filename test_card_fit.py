"""局部生产换卡目标的独立逐回合验证与导出一致性。"""
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

from card_fit import card_scores,fit_cards,menu,sample_card
from client.train_cards import ROOT,literal,verify_cards


def simulate(jobs: tuple[tuple[int,int,int],...],window: int,first: int,second: int) -> int:
    total=0
    for kind,prod,left in jobs:
        progress=turns=0
        while progress<left*100:
            card=first if turns<window else second
            progress+=prod*100
            if card==0:
                progress+=100
            elif kind==card:
                progress+=prod*(50 if card==1 else 30)
            turns+=1
        total+=turns
    return total


def cross_cards(weights: list[float],n: int) -> None:
    rng=Random(2729)
    seen: set[tuple]=set()
    parts=[literal(weights),"local choose=(function()",
           (ROOT/"client/card_rank.lua").read_text(encoding="utf8"),"end)()"]
    for _ in range(n):
        jobs,window,options=sample_card(rng,seen)
        xs,costs=menu(jobs,window,options)
        scores=card_scores(xs,weights)
        winner=max(range(len(scores)),key=scores.__getitem__)
        checked=min(range(len(scores)),key=lambda i:(costs[i],-scores[i]))
        queues="{"+",".join("{"+",".join(map(str,job))+"}" for job in jobs)+"}"
        cards="{"+",".join(map(str,options))+"}"
        parts.append(f"do local pick,raw,s,c=choose({queues},{window},{cards})")
        parts.append(f"assert(pick=={options[checked]} and raw=={options[winner]})")
        for i,(score,cost) in enumerate(zip(scores,costs,strict=True),1):
            parts.append(f"assert(math.abs(s[{i}]-({score}))<1e-8 and c[{i}]=={cost})")
        parts.append("end")
    with TemporaryDirectory() as folder:
        path=Path(folder)/"check.lua"
        path.write_text("\n".join(parts),encoding="utf8")
        subprocess.run(["texlua",str(path)],check=True,timeout=25)


class Cards(unittest.TestCase):
    def test_should_cover_next_policy_window(self) -> None:
        self.assertEqual(menu(((0,5,67),(1,6,24)),2,(0,1,2))[1],[16,15,16])
        rng=Random(93)
        seen: set[tuple]=set()
        for _ in range(800):
            jobs,t,cards=sample_card(rng,seen)
            self.assertEqual(menu(jobs,t,cards)[1],
                             [min(simulate(jobs,t,a,b) for b in cards) for a in cards])

    def test_should_reject_unsupported_states(self) -> None:
        for bad in [(),((1,0,100),),((4,1,1),),((1,1,161),),((1,True,1),),((1,1,1),)*5]:
            with self.assertRaises(ValueError):
                menu(bad,1,(0,1))
        for invalid in (0,21,True):
            with self.assertRaises(ValueError):
                menu(((1,1,2),),invalid,(0,1))
        for weights in ([float("nan")]*7,[1.0]*8,[0.0]*7):
            with self.assertRaises(ValueError):
                literal(weights)
        with self.assertRaises(ValueError):
            verify_cards(ET.fromstring("<GameData/>"))

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_lua(self) -> None:
        weights=fit_cards(512,set())
        self.assertEqual(weights,fit_cards(512,set()))
        cross_cards(weights,128)
