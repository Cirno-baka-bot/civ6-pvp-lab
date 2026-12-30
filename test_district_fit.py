"""独立枚举小规模布局，核对 Lua 打分与选址。"""
from itertools import product
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.train_district import rank
from district_fit import district_menu,district_scores,fit_districts,sample_districts


def brute(rows: list[dict[int,int]]) -> list[int]:
    best: dict[int,int]={}
    for choice in product(sorted(rows[0]),*[[None,*row] for row in rows[1:]]):
        used=[x for x in choice if x is not None]
        if len(set(used))!=len(used):
            continue
        total=sum(1000+row[i]*100//max(1,max(row.values()))
                  for i,row in zip(choice,rows,strict=True) if i is not None)
        best[choice[0]]=max(total,best.get(choice[0],0))
    return [best[i] for i in sorted(best)]


def cross_sites(weights: list[int],count: int) -> None:
    rng=Random(27195)
    parts=[rank(weights)]
    seen: set[tuple]=set()
    for _ in range(count):
        rows=sample_districts(rng,seen)
        ids,xs,ys=district_menu(rows)
        scores=district_scores(xs,weights)
        picked=max(range(len(ids)),key=lambda i:(ys[i],scores[i]))
        raw=max(range(len(ids)),key=scores.__getitem__)
        literal="{"+",".join("{"+",".join(f"[{k}]={v}" for k,v in r.items())+"}" for r in rows)+"}"
        parts.append(f"do local a,b,s,t=rankSites({literal})")
        parts.append(f"assert(a=={ids[picked]} and b=={ids[raw]})")
        for i,k in enumerate(ids):
            parts.append(f"assert(s[{k}]=={scores[i]} and t[{k}]=={ys[i]})")
        parts.append("end")
    with TemporaryDirectory() as folder:
        path=Path(folder)/"sites.lua"
        path.write_text("\n".join(parts),encoding="utf8")
        subprocess.run(["texlua",str(path)],check=True,timeout=30)


class SiteTests(unittest.TestCase):
    def test_should_keep_the_only_good_location_for_the_other_district(self) -> None:
        self.assertEqual(district_menu([{10:4,11:3},{10:5,11:0}])[2],[2100,2175])
        self.assertEqual(district_menu([{0:0,1:0},{0:0}])[2],[1000,2000])
        self.assertEqual(district_menu([{0:5}])[2],[1100])
        seen: set[tuple]=set()
        rng=Random(14392)
        for _ in range(240):
            rows=sample_districts(rng,seen)
            self.assertEqual(district_menu(rows)[2],brute(rows))

    def test_should_reject_invalid_locations(self) -> None:
        for rows in ([],[{}],[{0:-1}],[{-1:2}],[{0:True}],[{0:1}]*6):
            with self.assertRaises(ValueError):
                district_menu(rows)
        for w in ([0]*6,[1]*7,[1.5]*6):
            with self.assertRaises(ValueError):
                rank(w)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_lua(self) -> None:
        cross_sites(fit_districts(168,set()),150)
