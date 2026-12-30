"""验证有共享前置的科文顺序、训练输入及 Lua 复核。"""
from itertools import permutations
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.train_strategy import module,rank
from client.check_strategy import execute,reference,trace_value
from research_path import Research
from strategy_fit import inputs_for,schedule


def probe(weights: list[float],count: int) -> int:
    rng=Random(55443)
    lines=["local rank=(function()",rank(weights),"end)()", "local corrected=0"]
    for i in range(count):
        size=1+i%6
        graph: list[dict[str,int]]=[]
        rows: list[str]=[]
        needs=[rng.randint(1,5) for _ in range(size)]
        for j in range(size):
            row={"g"+str(j):rng.randint(1,130)}
            for parent in graph:
                if rng.randrange(5)==0:
                    row.update(parent)
            if rng.randrange(2):
                row["root"]=25
            graph.append(row)
            path="{"+",".join(f"{k}={v}" for k,v in row.items())+"}"
            rows.append(f'{{goal="g{j}",need={needs[j]},cost={sum(row.values())},path={path}}}')
        values=schedule(graph,needs)
        active=[j for j,v in enumerate(values) if v>=0]
        def score(j: int) -> float:
            return sum(w*x for w,x in zip(weights,inputs_for(graph,needs,j),strict=True))
        top=max(active,key=score)
        best=min(values[j] for j in active)
        lines.append("do local a,b,v=rank({"+",".join(rows)+"})")
        lines.append(f'assert(v=={best} and b.goal=="g{top}")')
        lines.append("if a~=b then corrected=corrected+1 end end")
    lines.append("print(corrected)")
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"rank.lua"
        path.write_bytes("\n".join(lines).encode())
        result=subprocess.run(["texlua",str(path)],timeout=15,text=True,capture_output=True)
        if result.returncode:
            raise ValueError(result.stdout[-500:]+result.stderr[-500:])
        return int(result.stdout)


class ResearchCostTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_replan_every_legal_step_and_skip_dynamic_targets(self) -> None:
        parents: dict[str,frozenset[str]]={"TECH_A":frozenset(),"TECH_B":frozenset({"TECH_A"}),
            "TECH_C":frozenset({"TECH_A"}),"TECH_D":frozenset(),"TECH_X":frozenset()}
        tree=Research(parents,frozenset({"TECH_X"}))
        costs={"TECH_A":10,"TECH_B":40,"TECH_C":15,"TECH_D":35}
        needs={"TECH_B":1,"TECH_C":1,"TECH_D":3}
        paths={k:sorted(tree.needed({k},set())) for k in needs}
        traces=execute([needs],sorted(parents),["TECH_B>TECH_A","TECH_C>TECH_A"],costs,
                       ([1.0]*10,["TECH_X"]))
        self.assertEqual(trace_value(tree,traces[0],costs,needs),reference(paths,costs,needs))
        self.assertEqual(traces[0][0],"TECH_D")
        with self.assertRaises(ValueError):
            trace_value(tree,["TECH_C","TECH_A","TECH_D","TECH_B"],costs,needs)

    def test_should_count_intermediate_unlock_once(self) -> None:
        self.assertEqual(schedule([{"a":4},{"a":4,"b":8}],[3,1]),[24,-1])
        self.assertEqual(schedule([{"x":4,"a":2},{"x":4,"b":3}],[1,4]),[42,37])
        self.assertEqual(schedule([{"a":1}],[7]),[7])

    def test_should_match_direct_enumeration(self) -> None:
        paths=[{"a":10},{"a":10,"b":2},{"d":9},{"d":9,"c":20},{"e":11}]
        need=[1,2,2,4,3]
        values=schedule(paths,need)
        best=[-1]*5
        for order in permutations(range(5)):
            elapsed=cost=0
            done: set[str]=set()
            for j in order:
                if any(p.keys()<=paths[j].keys() and p!=paths[j] and not p.keys()<=done for p in paths):
                    break
                elapsed+=sum(c for name,c in paths[j].items() if name not in done)
                cost+=elapsed*need[j]
                done.update(paths[j])
            else:
                i=order[0]
                if best[i]<0 or cost<best[i]:
                    best[i]=cost
        self.assertEqual(best,values)

    def test_should_reject_inconsistent_costs_and_models(self) -> None:
        for rows in ([],[{}],[{"a":1},{"a":1}],[{"a":1},{"a":2,"b":3}]):
            with self.assertRaises(ValueError):
                schedule(rows,[1]*len(rows))
        with self.assertRaises(ValueError):
            rank([0.0]*10)
        with self.assertRaises(ValueError):
            module([1.0]*10,["bad{}"])

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_lua_on_dependency_graphs(self) -> None:
        self.assertGreater(probe([1.0]*10,300),0)
