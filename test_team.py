"""静态地图双单位选步与越界测试。"""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from team_fit import TeamField,fit_team
from client.check_team import compare,_distant
from client.train_team import ROOT,dispersed_starts
from client.train_explore import literal,_earth_positions


class TeamTests(unittest.TestCase):
    def test_should_exclude_targets_reachable_in_sixteen_steps_from_either_unit(self) -> None:
        field=TeamField(40,5,False,list(range(40)),[0,19,20,36])
        self.assertEqual(_distant(field,[0,1,18],2),(2,1))
        self.assertEqual(_distant(field,[0,1,18],1),(3,1))

    def test_should_use_matching_xml_leader_positions_only(self) -> None:
        with TemporaryDirectory() as folder:
            config=Path(folder)/"Config/Expansion2_EarthMaps.xml"
            config.parent.mkdir()
            name="TSLMediterraneanLarge_XP2.Civ6Map"
            mapfile=Path(folder)/"Maps/EarthMaps"/name
            header="{4873eb62-8ccc-4574-b784-dda455e74e68}Maps/EarthMaps/"+name
            rows="".join(f'<Row Map="{key}" Type="LEADER" Value="{leader}" Plot="{i}"/>'
                         for key,leader,i in [(header,"LEADER_GORGO",4),(header,"LEADER_MINOR_ROME",3),
                                              ("other","LEADER_TRAJAN",2),(header,"LEADER_PERICLES",4)])
            config.write_bytes(("<GameInfo><MapStartPositions>"+rows+"</MapStartPositions></GameInfo>").encode())
            self.assertEqual(_earth_positions(mapfile,5),[4])
            with self.assertRaises(ValueError):
                _earth_positions(mapfile,4)

    def test_should_add_reproducible_land_starts_only(self) -> None:
        args=(10,10,False,list(range(80)),[1,3,7])
        result=dispersed_starts(*args)
        self.assertEqual(len(set(result)),35)
        self.assertEqual(result,dispersed_starts(*args))
        self.assertTrue(set(args[4])<=set(result)<=set(args[3]))

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_lua_for_both_movement_orders_including_blocked_units(self) -> None:
        weights=[24,14,1,-15,-6,23]
        source="local exploreWeights="+literal(weights)+"\n"+(ROOT/"client/duo_scout.lua").read_text(encoding="utf8")
        f=TeamField(9,9,False,[0,1]+list(range(45,81)),[0,1,50,76])
        result=compare(f,weights,source)
        packed="local exploreWeights="+literal([-x for x in weights])+"\nlocal teamWeights="+source.split("=",1)[1]
        self.assertEqual(compare(f,weights,packed),result)
        self.assertEqual(result["normal"]["pairs"],48)
        self.assertEqual(result["restricted"]["paths"],48)
        with self.assertRaises(ValueError):
            compare(f,[-x for x in weights],source)

    def test_should_keep_routes_independent_of_targets_and_unseen_land(self) -> None:
        a=TeamField(10,10,False,list(range(100)),[44,90])
        b=TeamField(10,10,False,list(range(100)),[44,19])
        c=TeamField(10,10,False,list(range(90)),[44,19])
        w=[35,5,6,-22,2,13]
        for burst in (1,2):
            x=a.walk(44,w,0,2,burst)
            self.assertEqual(x,b.walk(44,w,0,2,burst))
            self.assertEqual(x[:3],c.walk(44,w,0,2,burst)[:3])
            a.assess(x,2,burst)
            x[2]=x[1]
            with self.assertRaises(ValueError):
                a.assess(x,2,burst)

    def test_should_count_initial_sight_before_steps_and_avoid_collisions(self) -> None:
        f=TeamField(10,10,False,[0,1,90],[0,1,90])
        x=f.walk(0,[1]*6,0,1,1)
        self.assertEqual(x,[0,1]*33)
        self.assertEqual(f.assess(x,1,1),(1,1,0,2))
        with self.assertRaises(ValueError):
            f.walk(90,[1]*6,1,1,1)
        with self.assertRaises(ValueError):
            f.walk(0,[1]*6,1,3,1)

    def test_should_reproduce_fit_and_keep_baseline(self) -> None:
        f=TeamField(8,8,True,list(range(64)),[0,1,33])
        model=fit_team([f],[1]*6,4)
        self.assertEqual(model,fit_team([f],[1]*6,4))
        self.assertGreaterEqual(model["objective"],model["previous"])
        with self.assertRaises(ValueError):
            fit_team([],[],4)
