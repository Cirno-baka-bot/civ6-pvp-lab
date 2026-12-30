"""用安装目录下的情景地图训练已交战时的边境寻城。"""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3

from client import train_explore, vm_check
from client.train_volley import _train
from code_probe import DLL_SHA256, MOD_DIGESTS

ROOT=vm_check.ROOT
TRAIN=("AlexanderScenario/Map/Alexander","WarMachineScenario/Maps/WarMachineMap")
HELD=("BlackDeathScenario/Maps/BlackDeathMap","VikingsScenario/Maps/Viking",
      "Indonesia_KhmerScenario/Maps/Indonesia_KhmerScenario","NubiaScenario/Maps/NubiaScenario",
      "PiratesScenario/Maps/Caribbean")


def read_map(file: Path) -> list[object]:
    db=sqlite3.connect(file.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        (w,h,wx,wy),=db.execute("SELECT Width,Height,WrapX,WrapY FROM Map")
        if wx!=0 or wy!=0 or not (4<=w<=256 and 4<=h<=256):
            raise ValueError("unsupported scenario geometry")
        rows=list(db.execute("SELECT ID,TerrainType,IsImpassable FROM Plots ORDER BY ID"))
        if len(rows)!=w*h or any(i!=j or not t or b not in (0,1) for j,(i,t,b) in enumerate(rows)):
            raise ValueError("invalid scenario terrain")
        land=[i for i,t,b in rows if not b and t not in ("TERRAIN_COAST","TERRAIN_OCEAN")
              and not t.endswith("_MOUNTAIN")]
        owners=dict(db.execute("SELECT ID,Owner FROM PlotOwners ORDER BY ID"))
        cities=dict(db.execute("SELECT Plot,Owner FROM Cities ORDER BY Plot"))
        majors=[i for i, in db.execute("SELECT ID FROM Players WHERE CivilizationLevelType="
                                       "'CIVILIZATION_LEVEL_FULL_CIV' ORDER BY ID")]
        if (not majors or not cities or any(owners.get(p)!=owner for p,owner in cities.items())
                or any(not 0<=i<w*h for i in owners)):
            raise ValueError("unverified ownership")
        return [w,h,land,owners,cities,majors]
    finally:
        db.close()


def fields(game: Path,paths: tuple[str,...]) -> dict[str,list[object]]:
    return {Path(name).name:read_map(game/"DLC"/(name+".Civ6Map")) for name in paths}


def source(game: Path,explore: Path) -> bytes:
    weights=train_explore.verified(game,explore)
    finish="""
result=learn_border(inputs,base)
result["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(result))
"""
    return "\n".join([vm_check._SETUP,(ROOT/"explore_fit.py").read_text(encoding="utf8"),
                     (ROOT/"border_fit.py").read_text(encoding="utf8"),"inputs="+repr(fields(game,TRAIN)),
                     "base="+repr(weights),finish]).encode()


def literal(weights: list[int]) -> str:
    if (not isinstance(weights,list) or len(weights)!=8 or not any(weights)
            or any(type(n) is not int or abs(n)>1024 for n in weights)):
        raise ValueError("invalid border model")
    return "{"+",".join(map(str,weights))+"}"


def verified(game: Path,path: Path,explore: Path | None) -> list[int]:
    raw=path.read_bytes()
    data=json.loads(raw)
    if explore is None or data.get("dll")!=DLL_SHA256 or data.get("mods")!=MOD_DIGESTS:
        raise ValueError("border inputs changed")
    if data.get("scope")=="border-search-v1":
        script=source(game,explore)
    elif data.get("scope")=="border-history":
        from client import train_border_history
        if (explore.resolve()!=(ROOT/"runs/explore-02.json").resolve()
                or path.resolve()==(ROOT/"runs/border-01.json").resolve()
                or hashlib.sha256(raw).hexdigest()!="e4ef9528be7a0f35ce95d186fe68747f85884d43d0907c19bdc947585693232c"):
            raise ValueError("unverified visit weights")
        script=train_border_history.source(game)
    else:
        raise ValueError("unknown border model")
    if data.get("source_sha256")!=hashlib.sha256(script).hexdigest():
        raise ValueError("border inputs changed")
    weights: list[int]=data["weights"]
    literal(weights)
    return weights


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("game","explore","target"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    _train(source(args.game,args.explore),args.target)
