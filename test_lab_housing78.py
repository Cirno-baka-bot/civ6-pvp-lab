"""城市增长实验。核对观察边界、分段、乘数与原生推演。"""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from client.lab_growth76 import _Case, _View, _cases, _predict
from client.lab_housing78 import (_Batch, _Effect, _MODES, _adjust, _compile, _diagnose, _effects,
                                  _factors, _model, _native, _reference)
from client.lab_orders77 import _panels
from food_probe import Q, _City, _modifier
from production_probe import DB


_CITY=_City(3,0,10*Q,4*Q,67,3,1,2,6*Q,(2,3,4,5))
_VIEW=_View(_CITY,((1,2),(3,1)),((2,2),),"BUILDING_SEWER",6*Q,6*Q)
_EFFECTS={"BUILDING_SEWER":_Effect(2,0,0),"BUILDING_SEAPORT":_Effect(1,0,2)}


class HousingTest(unittest.TestCase):
    def test_should_keep_future_amenities_out_of_prediction_and_cache(self) -> None:
        start=_VIEW._replace(item="UNIT_ARCHER",remaining=40*Q)
        first=_model(start,_EFFECTS,"high")
        end=replace(_CITY,stored=4*80,amenities=2,modifier=80)
        row=_Case((1,0,1),start,((3,end.stored),))
        sample=_Batch({(1,0,1):_CITY,(2,0,1):end},{1:[row]},[],[])
        self.assertEqual(_diagnose(sample,_EFFECTS,"high",(5,0,1)),
                         dict(wrong=1,amenities=1,next_factor_only=1))
        self.assertEqual(first,_model(start,_EFFECTS,"high"))
        _factors.cache_clear()
        self.assertEqual(first,_model(start,_EFFECTS,"high"))
        self.assertNotEqual(_predict(first)[0],row.actual[0])

    def test_should_retain_observed_multiplier_then_release_housing_cap(self) -> None:
        low=_model(_VIEW,_EFFECTS,"low")
        self.assertEqual((low.before[10],low.after[10]),(67,268))
        self.assertEqual(_model(_VIEW,_EFFECTS,"high").after[10],271)
        self.assertEqual(_model(_VIEW,_EFFECTS,"hold").after[10],67)
        self.assertEqual(_predict(low)[0],(3,4*268))
        later=_model(_VIEW._replace(remaining=7*Q),_EFFECTS,"low")
        self.assertEqual(_predict(later)[0],(3,4*67))

    def test_should_never_infer_extra_bonus_from_blocked_housing(self) -> None:
        c=replace(_CITY,pop=8,housing=3,required=4,modifier=0)
        self.assertEqual(_adjust(c,"low"),0)
        self.assertIsNone(_adjust(replace(c,modifier=1),"low"))
        with self.assertRaises(ValueError):
            _adjust(_CITY,"unknown")
        with self.assertRaises(ValueError):
            _adjust(replace(_CITY,required=0),"high")

    def test_should_preserve_starting_growth_across_amenities_and_housing(self) -> None:
        for free in range(-5,4):
            for amenities in range(10):
                for extra in (-1,0,51):
                    value=max(0,_modifier(amenities-2,free,extra))
                    c=replace(_CITY,housing=free+3,amenities=amenities,modifier=value)
                    for mode in _MODES:
                        self.assertEqual(_model(_VIEW._replace(city=c),_EFFECTS,mode).before[10],value)

    def test_should_require_contiguous_city_and_seat_records(self) -> None:
        line="PairTrial: PAIR5|1|5|0|snapshot|2|3|tech|0|1|1|civic|0|1|1|BUILDING_SEWER|24|32|6"
        food="PlayerChange: Food55|6|0|2|3|0|17|10|4|0.25|3|1|2|6|2,1,2,2"
        cities={(5,0,2):_CITY,(6,1,2):_CITY,(7,0,2):_CITY}
        self.assertEqual(_cases([line,food],cities,2)[0],[])
        cities[6,0,2]=_CITY
        self.assertEqual(len(_cases([line,food],cities,2)[0]),1)
        with self.assertRaises(ValueError):
            _cases([],{},11)

    def test_should_use_displayed_progress_for_resumed_build(self) -> None:
        log=["PairTrial: PAIR5|1|5|0|deck|EMPTY",
             "PairTrial: PAIR5|2|5|0|observed|build|2,BUILDING_GRANARY",
             "PairTrial: PAIR5|3|5|0|snapshot|2|3|tech|0|1|1|civic|0|1|1|BUILDING_GRANARY|24|32|6"]
        self.assertEqual(_panels(log,{})[5,0,2].progress,24*Q)
        with self.assertRaises(ValueError):
            _panels([*log[:2],log[2].replace("GRANARY","SEWER")],{})

    def test_should_match_native_multifood_and_growth_trajectories(self) -> None:
        views=[_VIEW,_VIEW._replace(item="BUILDING_SEAPORT")]
        plans=[_model(v,_EFFECTS,"low") for v in views]
        with TemporaryDirectory() as tmp:
            exe=_compile(Path(tmp))
            self.assertEqual(_native(exe,views,plans,2),_reference(views,plans))
            with self.assertRaises(ValueError):
                _native(exe,views,plans[:1],1)
            with self.assertRaises(ValueError):
                _native(exe,views,[plans[0],plans[1]._replace(bonus=5*Q)],1)

    @unittest.skipUnless(DB.is_file(),"local rules")
    def test_should_only_take_direct_yields_from_local_database(self) -> None:
        db=_effects()
        self.assertEqual(db["BUILDING_SEWER"],(2,0,0))
        self.assertEqual(db["BUILDING_UNIVERSITY"],(1,0,0))
        self.assertEqual(db["BUILDING_LIGHTHOUSE"],(1,0,0))
        self.assertEqual(db["BUILDING_SEAPORT"],(1,0,2))
        self.assertEqual(db["DISTRICT_ENTERTAINMENT_COMPLEX"],(0,2,0))


if __name__=="__main__":
    unittest.main()
