"""确认分组只取决于首手可见对位，换边后仍然适用。"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.check_contact import encode,lua_check
from contact_fit import ORDER,Strike,bout
from gpu_formation import _cases,_models
from test_duel import GAME

RUNS=Path(__file__).resolve().parent/"runs"
LOG=RUNS/"gpu-formation-58.log"


class GroupTests(unittest.TestCase):
    @unittest.skipUnless(LOG.is_file() and GAME.is_dir() and shutil.which("texlua"),"local GPU run")
    def test_frozen_choices_match_lua_in_both_seats(self) -> None:
        raw=LOG.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "65967b21f84d276a1b2f1ea7414eb6ad64d2cc12f490e51fa8f7d14b6f2775ee")
        rows=[json.loads(line) for line in raw.splitlines()]
        models=_models(GAME)
        export=json.loads((RUNS/"formation-candidate-58.json").read_bytes())
        self.assertEqual(export["log_sha256"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(export["holdouts"],[r for r in rows if r["event"]=="holdout"])
        self.assertEqual(export["baseline"],{str(n):v for n,v in models.items()})
        self.assertEqual(set(export["initial_menu_weights"]),{"3","4"})
        self.assertFalse(export["deployed"])
        support=json.loads((RUNS/"strike-01.json").read_bytes())["support"]
        for options,old in models.items():
            new,=[row["weights"] for row in rows if row["event"]=="freeze" and row["options"]==options]
            self.assertEqual(new,export["initial_menu_weights"][str(options)])
            scores=[r for r in export["holdouts"] if r["options"]==options]
            self.assertEqual([r["start"] for r in scores],[190000000,200000000])
            self.assertTrue(all(r["score"]-r["half95"]>0.5 for r in scores))
            menus: list[str]=[]
            def trace(side: int,menu: list[Strike],pick: Strike | None,hp: tuple[int,int] | None) -> None:
                if side==candidate:
                    menus.append(encode(menu,pick))
            for case in _cases(210000000,options,4096):
                candidate=0
                bout(case,new,old,trace)
                candidate=1
                bout(case,old,new,trace)
            self.assertGreater(len(menus),4096)
            with TemporaryDirectory() as tmp:
                script=Path(tmp)/"candidate.lua"
                script.write_text(lua_check(new,support),encoding="utf8")
                result=subprocess.run(["texlua",str(script)],input="\n".join(menus)+"\n",timeout=30,
                                      text=True,capture_output=True)
                self.assertEqual(result.returncode,0,result.stdout[-300:]+result.stderr[-300:])
                self.assertEqual(result.stdout.strip(),str(len(menus)))

    def test_menu_sizes_match_both_seats_and_exhaust_each_split(self) -> None:
        for options in (3,4):
            initial: dict[int,int]={}
            def observe(side: int,rows: list[Strike],pick: Strike | None,end: tuple[int,int] | None) -> None:
                initial.setdefault(side,len(rows))
            reached: set[int]=set()
            for case in _cases(190000000,options,64):
                initial.clear()
                bout(case,ORDER,ORDER,observe)
                reached.update(initial)
                self.assertEqual(set(initial.values()),{options})
            self.assertEqual(reached,{0,1})
        for args in ((120000000,3,4),(190000001,4,2),(190000000,2,4),(190000000,3,5)):
            with self.assertRaises(ValueError):
                _cases(*args)
