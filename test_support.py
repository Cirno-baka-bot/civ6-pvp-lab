"""核对条件收益、数值导出、候选变化及实发指令顺序。"""
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import zipfile

from client.check_duo import inspect
from client.duo_pack import _scripts
from client.strike_pack import module as strike
from client.train_support import module
from code_probe import Q,WORD
from support_fit import choose_support,follow_up,net_melee,train_support
import test_duo
from test_volley_guest import _run_extra
from volley_fit import lethal


def verify_archive(path: Path,nodes: list[str],edges: list[str]) -> str:
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("corrupt trial archive")
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "support","test_campaign.lua")


def compare(weights: list[float],n: int) -> tuple[int,int,int]:
    rng=Random(550132)
    lines=["local strike=(function()",strike(list(range(24))),"end)()",
           "local support=(function()",module(weights),"end)()",
           "local total,errors,repairs=0,0,0",
           "local function check(expect,old,decision,a,b,d,m,p,other,prior)",
           "local exact,proposed=support.rank(a,b,d,m,p,other,prior,old)",
           "assert(expect==proposed)",
           "if decision~=nil then total=total+1",
           "if proposed~=decision then errors=errors+1 end",
           "if proposed~=exact then repairs=repairs+1 end",
           "assert(exact==decision) end end"]
    for _ in range(n):
        own,hp,d,m,alt,other=(rng.randint(10,100),rng.randint(10,90),rng.randint(-16,10),
                              rng.randint(-12,10),rng.randint(10,75),rng.randint(-16,10))
        learned,baseline,gain=choose_support(weights,own,hp,d,m,alt,other)
        verdict="nil" if abs(gain)<1e-8 else str(gain>0).lower()
        args=(str(learned).lower(),str(baseline).lower(),verdict,own,hp,d,m,
              lethal(d*Q,hp)/WORD,lethal(other*Q,alt)/WORD,net_melee(own,hp,m*Q))
        lines.append("check("+",".join(map(str,args))+")")
    lines.append("print(total,errors,repairs)")
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"compare.lua"
        path.write_bytes("\n".join(lines).encode())
        result=subprocess.run(["texlua",str(path)],text=True,capture_output=True,timeout=20)
        if result.returncode:
            raise ValueError(result.stdout[-500:]+result.stderr[-500:])
        a,b,c=map(int,result.stdout.split())
        return a,b,c


class SupportTests(unittest.TestCase):
    def test_should_limit_follow_up_to_surviving_targets(self) -> None:
        self.assertEqual(follow_up(100,10,0,0),0)
        self.assertEqual(follow_up(100,48,0,0),1)
        self.assertEqual(net_melee(10,100,-10*Q),0)
        self.assertEqual(net_melee(100,20,0),1)
        with self.assertRaises(ValueError):
            follow_up(100,50,0,11)
        with self.assertRaises(ValueError):
            module([float("nan")]*9)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_conditional_expectations_and_tie_break(self) -> None:
        model=train_support(700,300)
        self.assertGreater(model["learned_correct"],model["baseline_correct"])
        self.assertEqual(compare(model["weights"],300),
                         (model["decisive"],model["decisive"]-model["learned_correct"],
                          model["decisive"]-model["learned_correct"]))

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_recheck_melee_after_a_confirmed_shot(self) -> None:
        data=test_duo.PairTests
        data.setUpClass()
        args=(data.policy,data.policy,data.edges,841729,381629,10,list(range(24)),[0.0]*14+[1.0])
        with self.assertRaises(ValueError):
            _scripts(*args,joint=[1.0]*9)
        body,change=_scripts(*args,expansion=True,cards=[1.0]*7,campaign=[1,-4,-2,-2,-3],joint=[1.0]*9)
        log=_run_extra(body,change,data.nodes,data.edges,"support","test_campaign.lua")
        audit=inspect(log.splitlines(),10)
        self.assertEqual((audit.requests["ranged"],audit.requests["melee"]),(1,1))
        self.assertLess(log.index("|effect|hp_18"),log.index("|sent|melee|"))
        with self.assertRaises(ValueError):
            inspect(log.replace("|1|2|support","|2|2|support").splitlines(),10)
