"""本机两席实验的逐城存粮和人口复核。只用于赛后，不接收人类对局。"""
import argparse
from contextlib import closing
import csv
from dataclasses import dataclass
from decimal import Decimal
import json
from pathlib import Path
import re
import sqlite3
import struct

from client.live_summary import _verify_save, _verify_generation, _verify_modding
from code_probe import Q, _food_q8, growth_food, verify_inputs
from production_probe import DB, _rows
from saves import read_match, unpack
from state_probe import _groups, _objects, _catalog, _parse

_Key = tuple[int,int,int]
_TAG = re.compile(re.escape(bytes.fromhex("515decc0000000006de4f45600000000")) +
                  rb".{5}\x17\x00\x00\x00",re.S)


def _step(pop: int, stock: int, net: int, modifier: int) -> tuple[int,int]:
    """单次结算检查，人口为生产等变化之后的输入，粮和增长系数按 1/256 计。"""
    if pop<1 or stock<0:
        raise ValueError("invalid city")
    change=_food_q8(net,modifier)
    total=stock+change
    need=growth_food(pop)*Q
    if total>=need:
        excess=total-need
        cap=growth_food(pop+1)*Q
        return pop+1,cap-Q if excess>cap else excess
    if total<0:
        if pop==1:
            return 1,0
        return pop-1,max(0,growth_food(pop-1)*Q+change)
    return pop,total


def _stock(city: bytes) -> int:
    hits=list(_TAG.finditer(city))
    if len(hits)!=1 or hits[0].end()+4>len(city):
        raise ValueError("ambiguous or truncated food segment")
    value,=struct.unpack_from("<i",city,hits[0].end())
    if value<0:
        raise ValueError("negative stored food")
    return value


def _history(game: Path, folder: Path) -> dict[_Key,tuple[int,int]]:
    """用下一份自动档核对上一轮的双席城市编号和人口，返回该轮结束时的存粮。"""
    verify_inputs(game)
    catalog=_catalog(game)
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    if any("SIMULATED_API_ONLY" in s for s in lines):
        raise ValueError("fixture")
    _verify_generation(lines)
    _verify_modding((folder/"Modding.log").read_text(encoding="utf8",errors="replace"))
    read_match(folder/"auto")
    paths=sorted((folder/"auto").glob("AutoSave_*.Civ6Save"))
    events=[line.split("|") for line in lines if line.startswith("PairTrial: PAIR5|")]
    if not paths or [int(r[2]) for r in events if r[3:]==["0","start"]]!=list(range(1,len(paths)+1)):
        raise ValueError("missing turn")
    expected: dict[_Key,int]={}
    for r in events:
        if r[4]=="snapshot" and int(r[2])<len(paths):
            key=int(r[2]),int(r[3]),int(r[5])
            if key in expected:
                raise ValueError("duplicate snapshot")
            expected[key]=int(r[6])
    history: dict[_Key,tuple[int,int]]={}
    for turn,path in enumerate(paths):
        if path.name!=f"AutoSave_{turn+1:04d}.Civ6Save":
            raise ValueError("wrong save sequence")
        raw=path.read_bytes()
        _verify_save(raw,True)
        data=unpack(raw)[1]
        state=_parse(data,catalog,side=40)
        cities={(s,u):pop for s,u,pop in state.cities.values() if s in (0,1)}
        groups=_groups(data,15)
        districts=_groups(data,8)
        for seat in (0,1):
            start=groups[seat]
            stop=next(g for g in districts if g>start)
            objs=list(_objects(data,start,stop,51,catalog,40))
            if not objs:
                continue
            bounds=[p-12 for _,p in objs[1:]]+[stop]
            for (uid,p),end in zip(objs,bounds,strict=True):
                pop=cities[seat,uid]
                key=turn,seat,uid
                if expected.get(key)!=pop or key in history:
                    raise ValueError(f"population mismatch {key}")
                history[key]=pop,_stock(data[p:end])
    if not history or history.keys()!=expected.keys():
        raise ValueError("incomplete saved cities")
    return history


@dataclass(frozen=True)
class _City:
    pop: int
    stored: int
    food: int
    net: int
    modifier: int
    housing: int
    amenities: int
    required: int
    production: int
    worked: tuple[int,...]


def _fixed(s: str) -> int:
    value=Decimal(s)*Q
    if not value.is_finite() or value!=int(value):
        raise ValueError("not a finite Q8 observation")
    return int(value)


def _observe(lines: list[str],history: dict[_Key,tuple[int,int]]) -> dict[_Key,_City]:
    """只接受同一席位交接时打印的读数，交接编号比下令时的编号大一。"""
    result: dict[_Key,_City]={}
    prefix="PlayerChange: Food55|"
    for line in lines:
        if not line.startswith(prefix):
            continue
        parts=line.removeprefix(prefix).split("|")
        if len(parts)!=14:
            raise ValueError("missing or rejected city observation")
        turn,seat,uid,pop=map(int,parts[:4])
        key=turn-1,seat,uid
        stored=_fixed(parts[4])
        if key in result or history.get(key)!=(pop,stored) or int(parts[5])!=growth_food(pop):
            raise ValueError(f"city observation conflicts with save or threshold {key}")
        seen: set[int]=set()
        working: list[int]=[]
        for item in parts[-1].split("/"):
            plot,worked,food,hammers=map(int,item.split(","))
            if plot in seen or not 0<=plot<1600 or worked not in (0,1) or min(food,hammers)<0:
                raise ValueError("bad plot observation")
            seen.add(plot)
            if worked:
                working.append(plot)
        result[key]=_City(pop,stored,*map(_fixed,parts[6:9]),*map(int,parts[9:12]),
                          _fixed(parts[12]),tuple(sorted(working)))
    if not result or history.keys()!=result.keys():
        raise ValueError("incomplete city observations")
    return result


_BUILDINGS={"BUILDING_GRANARY":(2,1),"BUILDING_WATER_MILL":(0,1),"BUILDING_PALGUM":(1,1)}
_AMENITIES=((None,-7,-100),(-6,-5,-100),(-4,-3,-30),(-2,-1,-15),(0,2,0),(3,4,10),(5,None,20))


def _modifier(amenities: int, free: int, bonus_q8: int=0) -> int:
    bonus,=[pct for lo,hi,pct in _AMENITIES if (lo is None or lo<=amenities) and (hi is None or amenities<=hi)]
    happiness=Q+int(bonus*Q/100)
    housing=0 if free<-4 else Q//4 if free<=0 else Q//2 if free==1 else Q
    return (happiness+bonus_q8)*housing//Q


def _congress(cities: dict[_Key,_City],lines: list[str]) -> dict[str,object]:
    """仅赛后比较普通议会公布的结果。各轮到下一次会议为止，忽略玩家投票意向。"""
    sessions: dict[int,tuple[int,int] | None]={}
    current: int | None=None
    for row in csv.reader(lines,skipinitialspace=True):
        if row[1:3]==["WORLD CONGRESS","CALLED TO SESSION"]:
            turn=int(row[0])
            if current is not None and turn<=current:
                raise ValueError("out of order congress")
            current=turn
            sessions[turn]=None
        elif row[1:3]==["RESOLUTION DECIDED","WC_RES_MIGRATION_TREATY"]:
            if len(row)!=6 or int(row[0])!=current or current is None or sessions[current] is not None:
                raise ValueError("ambiguous migration treaty")
            effect,target=map(int,row[4:])
            if effect not in (1,2) or target not in (0,1):
                raise ValueError("unsupported migration result")
            sessions[current]=(target,20 if effect==1 else -20)
    errors: list[dict[str,int]]=[]
    affected=0
    for (turn,seat,uid),c in cities.items():
        start=max((t for t in sessions if t<=turn),default=0)
        migration=sessions.get(start)
        pct=migration[1] if migration and migration[0]==seat else 0
        affected+=int(pct!=0)
        expected=_modifier(c.amenities-c.required,c.housing-c.pop,int(pct*Q/100))
        if expected!=c.modifier:
            errors.append(dict(turn=turn,seat=seat,city=uid,expected=expected,observed=c.modifier))
    return dict(affected=affected,hits=len(cities)-len(errors),errors=errors)


def _forecast(cities: dict[_Key,_City],lines: list[str]) -> dict[str,object]:
    """对照冻结面板和预计完工的建筑直接加成。两者都只看本轮。"""
    orders: dict[_Key,tuple[str,int,int]]={}
    for line in lines:
        if line.startswith("PairTrial: PAIR5|"):
            r=line.split("|")
            if r[4]=="snapshot":
                orders[int(r[2]),int(r[3]),int(r[5])]=r[-4],_fixed(r[-2])-_fixed(r[-3]),_fixed(r[-1])
    wrong: list[dict[str,object]]=[]
    tested=exact_pop=settlers=frozen=completed=0
    required_hits=sum(c.required==(c.pop+1)//2 for c in cities.values())
    factor_hits=sum(c.modifier==_modifier(c.amenities-c.required,c.housing-c.pop) for c in cities.values())
    surplus_hits=sum(c.net==c.food-2*c.pop*Q for c in cities.values())
    for (t,seat,uid),city in cities.items():
        after=cities.get((t+1,seat,uid))
        if after is None:
            continue
        item,need,rate=orders[t,seat,uid]
        spent=int(item=="UNIT_SETTLER" and 0<need<=rate and city.pop>=2)
        actual=(after.pop,after.stored)
        expected=_step(city.pop-spent,city.stored,city.net,city.modifier)
        frozen+=int(expected==actual)
        if spent or (item in _BUILDINGS and 0<need<=rate):
            completed+=int(not spent)
            housing,food=(0,0) if spent else _BUILDINGS[item]
            free=city.housing-city.pop
            delta=city.amenities-city.required
            factor=city.modifier
            if city.required==(city.pop+1)//2 and _modifier(delta,free)==factor:
                required=(city.pop-spent+1)//2
                factor=_modifier(city.amenities-required,free+housing+spent)
            expected=_step(city.pop-spent,city.stored,city.net+food*Q,factor)
        tested+=1
        settlers+=spent
        exact_pop+=int(expected[0]==after.pop)
        if expected!=actual:
            wrong.append(dict(turn=t,seat=seat,city=uid,item=item,expected=expected,actual=actual,
                              worked_changed=city.worked!=after.worked))
    return dict(observed=len(cities),modifier_hits=factor_hits,required_hits=required_hits,
                surplus_hits=surplus_hits,compared=tested,
                settler_expected=settlers,building_expected=completed,frozen_exact=frozen,
                exact_pop=exact_pop,exact_both=tested-len(wrong),errors=wrong)


def _verify_costs() -> None:
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        parameters=dict(db.execute("SELECT Name,Value FROM GlobalParameters WHERE Name IN "
            "('CITY_GROWTH_EXPONENT','CITY_GROWTH_MULTIPLIER','CITY_GROWTH_THRESHOLD',"
            "'CITY_FOOD_CONSUMPTION_PER_POPULATION','CITY_POP_PER_AMENITY','CITY_AMENITIES_FOR_FREE')"))
        settler=db.execute("SELECT PopulationCost,PrereqPopulation FROM Units "
                           "WHERE UnitType='UNIT_SETTLER'").fetchall()
        buildings={kind:(housing,food) for kind,housing,food in db.execute(
            "SELECT b.BuildingType,b.Housing,y.YieldChange FROM Buildings b JOIN Building_YieldChanges y "
            "ON b.BuildingType=y.BuildingType WHERE y.YieldType='YIELD_FOOD' AND "
            "b.BuildingType IN ('BUILDING_GRANARY','BUILDING_WATER_MILL','BUILDING_PALGUM')")}
        happiness=tuple(db.execute("SELECT MinimumAmenityScore,MaximumAmenityScore,GrowthModifier "
                                   "FROM Happinesses ORDER BY MinimumAmenityScore"))
        limits=dict(db.execute("SELECT Name,Value FROM GlobalParameters WHERE Name LIKE 'CITY_HOUSING_LEFT_%'"))
        treaty=db.execute(
            "SELECT r.WhichEffect,b.Value FROM ResolutionEffects r JOIN ModifierArguments a "
            "ON a.ModifierId=r.ModifierId JOIN ModifierArguments b ON a.Value=b.ModifierId "
            "JOIN Modifiers m ON m.ModifierId=b.ModifierId JOIN Modifiers p ON p.ModifierId=a.ModifierId "
            "WHERE r.ResolutionType='WC_RES_MIGRATION_TREATY' AND a.Name='ModifierId' AND b.Name='Amount' "
            "AND p.ModifierType='MODIFIER_CONGRESS_ATTACH_MODIFIER_TO_PLAYERTYPE' "
            "AND m.ModifierType='MODIFIER_PLAYER_CITIES_ADJUST_CITY_GROWTH' ORDER BY r.WhichEffect").fetchall()
    if treaty!=[(1,"20"),(2,"-20")]:
        raise ValueError("changed migration treaty")
    if buildings!=_BUILDINGS or happiness!=_AMENITIES or limits!={
            "CITY_HOUSING_LEFT_25PCT_GROWTH":"0","CITY_HOUSING_LEFT_50PCT_GROWTH":"1",
            "CITY_HOUSING_LEFT_ZERO_GROWTH":"-4"}:
        raise ValueError("changed growth modifier data")
    if settler!=[(1,2)] or parameters!={"CITY_GROWTH_EXPONENT":"1.5","CITY_GROWTH_MULTIPLIER":"8",
            "CITY_GROWTH_THRESHOLD":"15","CITY_FOOD_CONSUMPTION_PER_POPULATION":"2",
            "CITY_POP_PER_AMENITY":"2","CITY_AMENITIES_FOR_FREE":"0"}:
        raise ValueError("changed growth or settler rules")


def _opening(folder: Path,history: dict[_Key,tuple[int,int]]) -> dict[str,object]:
    """仅在单城阶段检验全国粮等于该城粮、增长系数为一的假设。"""
    stats=_rows(folder/"Player_Stats.csv")
    queue=_rows(folder/"City_BuildQueue.csv")
    samples: list[dict[str,object]]=[]
    for seat,(player,city) in enumerate((("ETHIOPIA","ADDIS_ABABA"),("BABYLON_STK","BABYLON_STK"))):
        turn=1
        while (turn+1,seat,65536) in history:
            t=str(turn+1)
            row,=[r for r in stats if r["Player"]=="CIVILIZATION_"+player and r["Game Turn"]==t]
            if int(row["Num Cities"])!=1:
                break
            pop,stored=history[turn,seat,65536]
            if pop!=int(row["Population"]):
                raise ValueError("wrong single-city population")
            build,=[r for r in queue if r["City"]=="LOC_CITY_NAME_"+city and r["Game Turn"]==t]
            spent=int(build["Current Item"]=="UNIT_SETTLER" and
                      float(build["Current Production"])>=float(build["Production Needed"]))
            net=(int(row["Food"])-2*pop)*Q
            actual=history[turn+1,seat,65536]
            before=_step(pop-spent,stored,net,Q)
            grown,after=_step(pop,stored,net,Q)
            samples.append(dict(turn=turn,seat=seat,spent=spent,actual=actual,
                                production_first=before,growth_first=(grown-spent,after)))
            turn+=1
    if {r["seat"] for r in samples if r["spent"]}!={0,1}:
        raise ValueError("both first settler orders required")
    return dict(comparisons=len(samples),production_first=sum(r["production_first"]==r["actual"] for r in samples),
                growth_first=sum(r["growth_first"]==r["actual"] for r in samples),
                differing=[r for r in samples if r["production_first"]!=r["growth_first"] or
                           r["actual"]!=r["production_first"]])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folders",type=Path,nargs="+")
    args=parser.parse_args()
    _verify_costs()
    for folder in args.folders:
        history=_history(args.game,folder)
        lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        result: dict[str,object]=dict(folder=str(folder),records=len(history),opening=_opening(folder,history))
        if (folder/"lab_food.lua").exists() or any("Food55|" in line for line in lines):
            cities=_observe(lines,history)
            result["forecast"]=_forecast(cities,lines)
            congress=folder/"World_Congress.csv"
            if congress.exists():
                result["congress"]=_congress(cities,congress.read_text(encoding="utf-8-sig").splitlines())
        print(json.dumps(result))
