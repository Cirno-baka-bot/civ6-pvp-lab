"""冻结两组自博弈策略，生成开局到终局的双方行动记录及独立评估。"""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import sys

from frontier import CELLS, COST, NEAR, TROOPS, W, H, Match, Vector, town_name
from train_frontier import pair,save

ROOT=Path(__file__).resolve().parent
UNIT={"盾卫":"UNIT_GUARD","骑兵":"UNIT_HORSEMAN","弓手":"UNIT_ARCHER","开拓者":"UNIT_SETTLER"}
WORK={"书院":"DISTRICT_CAMPUS","军营":"DISTRICT_ENCAMPMENT","矿井":"IMPROVEMENT_MINE","农场":"IMPROVEMENT_FARM"}
TILES=["","TERRAIN_GRASS","TERRAIN_PLAINS","TERRAIN_GRASS_HILLS","FEATURE_FOREST",
       "DISTRICT_CITY_CENTER",*WORK.values()]


def load_models() -> tuple[Vector,Vector]:
    def read(label: str) -> Vector:
        return tuple(json.loads((ROOT / "runs" / label / "selected.json").read_text("utf8"))[0])
    return read("solo-west"),read("solo-east")


def _research(active: str, done: list[str], progress: int) -> dict[str,object]:
    return {"q":[active] if active else [],"v":256*progress if active else None,
            "n":len(done),"done":done.copy(),"boost":False}


def _side(m: Match,s: int) -> dict[str,object]:
    r=m.realms[s]
    towns=[{"at":c.at,"name":town_name(c.at),"pop":c.pop,"hp":c.hp,
            "q":[c.item] if c.item else [],"v":c.progress*256 if c.item else None,
            "works":list(c.works),"cost":COST.get(c.item)}
           for c in m.towns.values() if c.side==s]
    units=[[u.uid,UNIT[u.kind],j,TROOPS[u.kind][3]-u.hp,u.hp,TROOPS[u.kind][3]]
           for j,u in m.units.items() if u.side==s]
    return {"tech":_research(r.study,r.tech,r.science),"civic":_research(r.law,r.civic,r.culture),
            "cities":towns,"units":units,"sight":sorted(m.visible(s)),"seen":sorted(r.seen),
            "reserve":r.recruits}


def replay(seed: int, players: tuple[Vector,Vector]) -> dict[str,object]:
    frames: list[dict[str,object]]=[]
    previous: list[list[int]]=[]
    def record(m: Match, side: int, events: list[str]) -> None:
        nonlocal previous
        tiles=[[(1,2,1,3)[k],4 if k==2 else 0,0,0,-1] for k in m.board.land]
        for c in m.towns.values():
            for j in NEAR[c.at]:
                tiles[j][4]=c.side
            tiles[c.at][3:]=[5,c.side]
            for tag,j in c.works.items():
                tiles[j][2 if tag in ("矿井","农场") else 3]=TILES.index(WORK[tag])
        edits=[[j,*tiles[j]] for j in CELLS if not previous or previous[j]!=tiles[j]]
        previous=tiles
        frames.append({"s":[_side(m,0),_side(m,1)],"map":edits,"turn":m.turn,"by":side,
                       "events":events,"hits":m.hits,"winner":m.winner})
    m=Match(seed,players,record)
    winner=m.play()
    if winner<0 or not m.towns or any(c.side!=winner for c in m.towns.values()):
        raise ValueError("该局未全占，不标为征服")
    if Match(seed,players).play()!=winner:
        raise ValueError("旁路记录影响结果")
    names={v:k for k,v in (UNIT|WORK).items()}
    names.update(dict(zip(TILES[1:6],["草甸","原野","丘陵","林地","城市"],strict=True)))
    return {"f":frames,"names":names,"w":W,"h":H,"civs":["苍岚军","赤曜军"],
            "k":TILES,"seed":seed,"solo":True,"cost":COST}


def evaluate(out: Path) -> None:
    policies=load_models()
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(pair,((i,*policies) for i in range(10000,10100))))
    wins=[sum(a==s for a,b in rows)+sum(b==1-s for a,b in rows) for s in (0,1)]
    report={"maps":[10000,10099],"wins":wins,"draw":len(rows)*2-sum(wins),"games":rows}
    save(out,report)
    print("W / E / draw",wins,report["draw"])


if __name__=="__main__":
    match=replay(9000,load_models())
    save(Path(sys.argv[1]),match)
    evaluate(Path(sys.argv[2]))
