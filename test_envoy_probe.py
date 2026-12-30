"""只读使者记录与两次热座试验的对照。"""
from pathlib import Path
import struct
import unittest

from envoy_probe import _audit, _check_counts, _PAIRS, _tokens
from production_probe import DB
from saves import unpack

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / "runs/local-52b/long"


def _fixture() -> bytes:
    sections = bytearray()
    for seat in range(5):
        block = bytearray(544)
        struct.pack_into("<II",block,0,18,seat)
        struct.pack_into("<I",block,16,64)
        struct.pack_into("<I",block,276,64)
        struct.pack_into("<II",block,536,5,64)
        if seat in (0,2):
            struct.pack_into("<i",block,280+4*(2-seat),256)
        sections.extend(block)
    return bytes(sections)


class EnvoyTests(unittest.TestCase):
    def test_should_ignore_stale_first_table_and_require_reciprocal_counts(self) -> None:
        data = _fixture()
        self.assertEqual(_tokens(data)[0,2],1)
        for damaged in (data[:-1],data+data[:544],data[:288]+bytes(4)+data[292:]):
            with self.assertRaises(ValueError):
                _tokens(damaged)
        for value in (-256,1):
            damaged = bytearray(data)
            for offset in (288,2*544+280):
                struct.pack_into("<i",damaged,offset,value)
            with self.assertRaises(ValueError):
                _tokens(bytes(damaged))

    def test_should_check_multiple_grants_and_next_turn_boundary(self) -> None:
        blank = dict.fromkeys(_PAIRS,0)
        after = blank | {(1,2):2}
        history = [blank,after]
        events = [{"Turn":"1","Origin Civ":"1","Destination Civ":"2",
                   "Total Tokens Given":str(i),"Event":"Token used by 1"} for i in (1,2)]
        diplomacy = [{"Game Turn":"1","Initiator":"1","Recipient":"2","Action":"Gave Influence"}]*2
        self.assertEqual(_check_counts(history,events,diplomacy),2)
        for h,e,d in (([after,after],events,diplomacy),(history,events,diplomacy[:1]),
                      (history,events[::-1],diplomacy),(history,events[:1],diplomacy[:1])):
            with self.assertRaises(ValueError):
                _check_counts(h,e,d)

    @unittest.skipUnless(DB.exists() and (LOCAL/"Game_Influence.csv").exists(),"local XP2 match required")
    def test_should_reconcile_52_with_all_grants_and_production(self) -> None:
        result = _audit(LOCAL)
        self.assertEqual((result["saves"],result["comparisons"],result["grants"],result["first_war"]),
                         (71,426,16,53))
        self.assertEqual(result["campuses"],[
            dict(turn=23,city="ADDIS_ABABA",tokens=1,panel=10,overflow=6,credited=17),
            dict(turn=23,city="MEKELE",tokens=1,panel=5,overflow=0,credited=5),
            dict(turn=22,city="BABYLON_STK",tokens=0,panel=11,overflow=5,credited=16)])

    @unittest.skipUnless(DB.exists() and (ROOT/"runs/local-54b/long/Game_Influence.csv").exists(),"XP2 trial 54")
    def test_should_reconcile_all_79_turns_with_the_second_source(self) -> None:
        result = _audit(ROOT/"runs/local-54b/long")
        self.assertEqual((result["saves"],result["comparisons"],result["grants"]),(79,474,17))
        self.assertEqual([city["credited"] for city in result["campuses"]],[17,5,16])

    @unittest.skipUnless((ROOT/"runs/local-51a/long/auto").is_dir(),"archived trials")
    def test_should_find_first_envoy_in_both_prior_experiments(self) -> None:
        for version in (50,51):
            for t in (20,21,23,24):
                path = ROOT / f"runs/local-{version}a/long/auto/AutoSave_{t:04}.Civ6Save"
                counts = _tokens(unpack(path.read_bytes())[1])
                self.assertEqual((counts[0,2],counts[1,2]),(int(t>=21),0))
