"""从本机内置地图读取数字地形和主文明起点。只向计算客机传递训练图。"""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
from xml.etree import ElementTree as ET

from client import vm_check
from client.train_volley import _train
from code_probe import DLL_SHA256, MOD_DIGESTS, verify_inputs

ROOT=vm_check.ROOT
TRAIN=("DLC/Expansion2/Maps/EarthMaps/TSLEarthStandard_XP2.Civ6Map",
       "DLC/Expansion1/Maps/TSLEuropeStandard_XP2.Civ6Map")
HELD=("Base/Assets/Maps/BalanceMaps/Balanced4.Civ6Map",
      "Base/Assets/Maps/BalanceMaps/Balanced6.Civ6Map",
      "DLC/Indonesia_Khmer/Maps/TSLEastAsiaStandard_XP2.Civ6Map")


def _earth_positions(path: Path,count: int) -> list[int]:
    """XP2 地中海与巨大地球的领袖出生点位于前端 XML。"""
    header="{4873eb62-8ccc-4574-b784-dda455e74e68}Maps/EarthMaps/"+path.name
    config=ET.parse(path.parents[2]/"Config/Expansion2_EarthMaps.xml")
    positions={int(row.attrib["Plot"]) for row in config.findall("./MapStartPositions/Row")
               if row.get("Map")==header and row.get("Type")=="LEADER"
               and row.attrib["Value"].startswith("LEADER_") and not row.attrib["Value"].startswith("LEADER_MINOR")}
    if not positions or not all(0<=i<count for i in positions):
        raise ValueError("invalid configured map positions")
    return sorted(positions)


def read_map(path: Path,water: set[str]) -> list[object]:
    """只读静态地图，拒绝未知尺寸和缺失地块。"""
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        (w,h,wx,wy),=db.execute("SELECT Width,Height,WrapX,WrapY FROM Map")
        if wx not in (0,1) or wy!=0 or not (4<=w<=256 and 4<=h<=256):
            raise ValueError("unsupported map shape")
        rows=list(db.execute("SELECT ID,TerrainType,IsImpassable FROM Plots ORDER BY ID"))
        if len(rows)!=w*h or any(i!=j or not t or b not in (0,1) for j,(i,t,b) in enumerate(rows)):
            raise ValueError("invalid plots")
        land=[i for i,t,b in rows if not b and t not in water and not t.endswith("_MOUNTAIN")]
        starts=[i for i, in db.execute("SELECT DISTINCT Plot FROM StartPositions WHERE Type='RANDOM_MAJOR'"
               " OR (Type='LEADER' AND Value NOT LIKE 'LEADER_MINOR%') ORDER BY Plot") if i in land]
        if (path.parts[-4:-1]==("Expansion2","Maps","EarthMaps") and
                path.name in {"TSLMediterraneanLarge_XP2.Civ6Map","TSLWorldMapHuge_XP2.Civ6Map"}):
            if db.execute("SELECT COUNT(*) FROM StartPositions").fetchone()[0]:
                raise ValueError("conflicting map start sources")
            starts=[i for i in _earth_positions(path,w*h) if i in land]
        if len(starts)<2:
            raise ValueError("insufficient land starts")
        return [w,h,bool(wx),land,starts]
    finally:
        db.close()


def inputs(game: Path,paths: tuple[str,...]) -> dict[str,list[object]]:
    data=game/"Base/Assets/Gameplay/Data"
    units=ET.parse(data/"Units.xml")
    for name in ("UNIT_SCOUT","UNIT_WARRIOR"):
        if units.find(f"./Units/Row[@UnitType='{name}'][@BaseSightRange='2'][@Domain='DOMAIN_LAND']") is None:
            raise ValueError("unexpected unit sight")
    water={r.attrib["TerrainType"] for r in ET.parse(data/"Terrains.xml").findall("./Terrains/Row[@Water='true']")}
    if water!={"TERRAIN_COAST","TERRAIN_OCEAN"}:
        raise ValueError("unknown water terrain")
    return {Path(p).stem:read_map(game/p,water) for p in paths}


def source(game: Path) -> bytes:
    verify_inputs(game)
    fields=inputs(game,TRAIN)
    finish="""
model=fit_explore(fields)
model["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""
    return "\n".join([vm_check._SETUP,(ROOT/"explore_fit.py").read_text(encoding="utf8"),
                      "fields="+repr(fields),finish]).encode()


def literal(weights: list[int]) -> str:
    if (not isinstance(weights,list) or len(weights)!=6 or not any(weights)
            or any(type(n) is not int or abs(n)>1024 for n in weights)):
        raise ValueError("invalid exploration model")
    return "{"+",".join(map(str,weights))+"}"


def verified(game: Path,path: Path) -> list[int]:
    data=json.loads(path.read_text(encoding="utf8"))
    if (data.get("scope")!="land-search-v1" or data.get("dll")!=DLL_SHA256
            or data.get("mods")!=MOD_DIGESTS or data.get("source_sha256")!=hashlib.sha256(source(game)).hexdigest()):
        raise ValueError("exploration inputs changed")
    weights: list[int]=data["weights"]
    literal(weights)
    return weights


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    _train(source(args.game),args.target)
