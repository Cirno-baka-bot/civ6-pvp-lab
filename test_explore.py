"""核对探路的感知范围、地块读取、模型一致性和边界。"""
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from client.check_explore import check
from client.train_explore import HELD, ROOT, TRAIN, literal, read_map
from explore_fit import Field, adjacent, fit_explore, measure


class Explore(unittest.TestCase):
    def test_should_keep_hex_neighborhoods_symmetric(self) -> None:
        for wrap in (True,False):
            for i in range(100):
                near=adjacent(10,10,wrap,i)
                self.assertEqual(len(near),len(set(near)))
                for j in near:
                    self.assertIn(i,adjacent(10,10,wrap,j))
        self.assertIn(9,adjacent(10,10,True,0))
        self.assertNotIn(9,adjacent(10,10,False,0))

    def test_should_ignore_enemy_location_and_invisible_terrain(self) -> None:
        land=list(range(100))
        f=Field(10,10,False,land,[44,88])
        other=Field(10,10,False,[i for i in land if i not in (41,71,47,84)],[44,19])
        weights=[3,5,6,-8,-2,4]
        self.assertEqual(f.path(44,weights,limit=1),other.path(44,weights,limit=1))
        self.assertEqual(f.path(44,weights),Field(10,10,False,land,[44,66]).path(44,weights))
        self.assertEqual([len(row) for row in f.rings[44]],[6,12,18])
        with self.assertRaises(ValueError):
            f.path(44,weights,radius=3)

    def test_should_exclude_disconnected_targets_and_count_misses(self) -> None:
        f=Field(9,6,False,[0,1,2,3,50],[0,3,50])
        self.assertEqual(f.targets[0],{3})
        self.assertEqual(f.path(50,None),[50])
        self.assertEqual(f.result([0],2)[:3],(1,0,65))
        self.assertEqual(f.result([0,1],2)[:3],(1,1,1))
        self.assertEqual(measure(f,None,range(1),2)["pairs"],2)

    def test_should_read_only_land_starts(self) -> None:
        with TemporaryDirectory() as folder:
            path=Path(folder)/"local.Civ6Map"
            db=sqlite3.connect(path)
            try:
                db.executescript("""
                CREATE TABLE Map(Width,Height,WrapX,WrapY);
                INSERT INTO Map VALUES(5,4,1,0);
                CREATE TABLE Plots(ID,TerrainType,IsImpassable);
                CREATE TABLE StartPositions(Plot,Type,Value);
                INSERT INTO StartPositions VALUES (0,'LEADER','LEADER_MINOR_CIV_EXAMPLE'),
                 (1,'RANDOM_MAJOR',-1),(2,'LEADER','LEADER_EXAMPLE'),(3,'RANDOM_MINOR',-1),
                 (4,'RANDOM_MAJOR',-1),(5,'RANDOM_MAJOR',-1);
                """)
                db.executemany("INSERT INTO Plots VALUES(?,?,?)",
                    [(i,"SEA" if i==4 else "LAND",int(i==5)) for i in range(20)])
                db.commit()
            finally:
                db.close()
            before=path.read_bytes()
            self.assertEqual(read_map(path,{"SEA"})[-1],[1,2])
            self.assertEqual(before,path.read_bytes())

    def test_should_reproduce_training_without_test_maps(self) -> None:
        self.assertFalse(set(TRAIN)&set(HELD))
        inputs: dict[str,list[object]]={"test":[7,6,False,[0,1,2,3,4],[0,4]]}
        self.assertEqual(fit_explore(inputs),fit_explore(inputs))
        for invalid in ([0]*6,[1]*5,[99999]*6,[True]*6):
            with self.assertRaises(ValueError):
                literal(invalid)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_lua_at_edges_and_wait_if_trapped(self) -> None:
        weights=[2,4,1,-7,1,2]
        lua="local exploreWeights="+literal(weights)+"\n"+(ROOT/"client/duo_scout.lua").read_text(encoding="utf8")
        f=Field(9,8,False,[*range(52),71],[5,41,71])
        rows=check(f,lua,weights)
        self.assertEqual(rows["normal"]["paths"],18)
        self.assertEqual(rows["normal"]["steps"],12*64)
