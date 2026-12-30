"""检查训练目标、抢位和 Lua 的首步复核。"""
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

import advance_fit as fit
from client.train_advance import rank


class AdvanceTests(unittest.TestCase):
    def test_should_preserve_forced_move(self) -> None:
        g={1:[1,2],2:[1]}
        self.assertEqual(fit.maximum(g),2)
        self.assertEqual(fit.rollout(g,None),1)
        self.assertEqual(fit.maximum({}),0)
        self.assertEqual(fit.maximum({1:[9],2:[9],3:[]}),1)
        with self.assertRaises(ValueError):
            rank([0]*5)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_python_scores_and_repair_blocking_moves(self) -> None:
        rng=Random(8765)
        rows=["local choose=(function()",rank([1,-4,-2,-2,-3]),"end)()"]
        for _ in range(200):
            g=fit.graph(rng)
            lua="{"+",".join("{"+",".join(f"{{unit={i},id={j}}}" for j in moves)+"}"
                             for i,moves in g.items())+"}"
            actions=fit.ranked(g,[1,-4,-2,-2,-3])
            n=fit.maximum(g)
            i,j=next(a for a in actions if fit.maximum(fit.after(g,*a))+1==n)
            u,t=actions[0]
            rows.append(f"do local a,b,n=choose({lua}) assert(a.unit=={i} and a.id=={j} and "
                        f"b.unit=={u} and b.id=={t} and n=={n}) end")
        rows.extend(["local repair=(function()",rank([1,0,0,0,0]),"end)()",
                     "local a,b,n=repair({{{unit=1,id=1},{unit=1,id=2}},{{unit=2,id=1}}})",
                     "assert(n==2 and b.id==1 and a.id==2)"])
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.lua"
            path.write_text("\n".join(rows),encoding="utf8")
            subprocess.run(["texlua",str(path)],check=True,timeout=10)

    def test_should_train_deterministically(self) -> None:
        model=fit.train_advance(800,200)
        self.assertEqual(model,fit.train_advance(800,200))
        self.assertGreater(model["learned_optimal"],model["baseline_optimal"])
