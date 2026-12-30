"""读取热座本席城市面板。只生成内存实验包，另行分析已结束的复验。"""
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from typing import NamedTuple

from client.lab_audit117 import _audit_branch
from client.lab_branch64 import _resume64
from client.lab_branch94 import CLIENT, _once
from client.lab_growth76 import _saved_cities
from client.lab_housing78 import _NEW, _batch, _effects, _model, _policy, _predict
from code_probe import Q, verify_inputs
from food_probe import _City, _Key, _fixed, _modifier, _step
from production_probe import DB

_UI="6355e8ed18593225e9b05db74f2861b2f8382833e59569264267b96d3450e959"
_PARTS=("luxuries","entertainment","civics","great_people","city_states","religion","parks",
        "starting_era","improvements","weariness","bankruptcy","governors","districts","wonders","traits")


class _Panel(NamedTuple):
    total: int
    needed: int
    parts: tuple[int,...]
    factors: tuple[int,...]


def _package(game: Path) -> dict[str,bytes]:
    verify_inputs(game)
    ui=(game/"DLC/Expansion2/UI/Replacements/CitySupport.lua").read_bytes()
    code=(CLIENT/"lab_amenities79.lua").read_bytes()
    methods=re.findall(rb"g:(Get[A-Za-z]+)\(\)",code)
    if (hashlib.sha256(ui).hexdigest()!=_UI or len(set(methods))!=22 or
            any(b"pCityGrowth:"+name+b"()" not in ui for name in methods)):
        raise ValueError("unsupported city panel")
    files=_resume64(game)
    if hashlib.sha256(files["PairTrial.lua"]).hexdigest()!="1163fe4de5f5b99731f86f0322d0dde50f0e8f012d706832a8d7dd065b5c81d6":
        raise ValueError("different controller")
    marker=b"    local function sample(seat,turn)"
    panel=_once(files["PlayerChange.lua"],marker,b"    local details79=(function()\n"+code+b"\n    end)()\n"+marker)
    point=b'                table.concat(tiles,"/")},"|")'
    files["PlayerChange.lua"]=_once(panel,point,point+b"""
            local accepted,value=pcall(details79,city,seat,turn)
            rows[#rows+1]=accepted and value or "Amenity79|refuse|"..tostring(value)""")
    return files


def _read(lines: list[str]) -> dict[_Key,_Panel]:
    panels: dict[_Key,_Panel]={}
    for line in lines:
        if not line.startswith("PlayerChange: Amenity79|"):
            continue
        r=line.split("|")
        if len(r)!=26:
            raise ValueError("missing amenity fields")
        turn,seat,uid,total,needed=map(int,r[1:6])
        key=turn-1,seat,uid
        if key in panels or seat not in (0,1) or not 130<=turn<=151:
            raise ValueError("unexpected amenity key")
        panels[key]=_Panel(total,needed,tuple(map(int,r[6:21])),tuple(map(_fixed,r[21:])))
    if not panels:
        raise ValueError("no amenity data")
    return panels


def _signed(p: _Panel) -> dict[str,int]:
    parts={name:(-v if name in {"weariness","bankruptcy"} else v)
           for name,v in zip(_PARTS,p.parts,strict=True)}
    if sum(parts.values())!=p.total:
        raise ValueError("unaccounted amenity source")
    return parts


def _changes(a: _Panel,b: _Panel) -> dict[str,int]:
    before,after=_signed(a),_signed(b)
    return {name:v-before[name] for name,v in after.items() if v!=before[name]}


def _stress(city: _City,panel: _Panel,penalty: int) -> tuple[int,int]:
    """本席当手的破产情景。只改破产扣点，其他产出和城市状态不变。"""
    if penalty<0 or panel.parts[10]<0 or (panel.total,panel.needed)!=(city.amenities,city.required):
        raise ValueError("invalid city scenario")
    current=city.amenities-city.required
    free=city.housing-city.pop
    other=panel.factors[3]
    if max(0,_modifier(current,free,other))!=city.modifier or panel.factors[2]:
        raise ValueError("unsupported growth multiplier")
    multiplier=max(0,_modifier(current+panel.parts[10]-penalty,free,other))
    return multiplier,_step(city.pop,city.stored,city.net,multiplier)[1]


def _risk(cities: dict[int,_City],panels: dict[int,_Panel]) -> list[dict[str,object]]:
    if not cities or cities.keys()!=panels.keys():
        raise ValueError("incomplete seat")
    rows: list[dict[str,object]]=[]
    for loss in range(13):
        totals=stalled=0
        stocks: dict[int,int]={}
        for uid,c in cities.items():
            factor,stocks[uid]=_stress(c,panels[uid],loss)
            totals+=c.net*factor//Q if c.net>0 else c.net
            stalled+=int(c.net>0 and factor==0)
        rows.append(dict(penalty=loss,net_q8=totals,positive_stalled=stalled,stock_q8=stocks))
    return rows


def _params() -> dict[str,int]:
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        rows={k:int(v) for k,v in db.execute("""SELECT Name,Value FROM GlobalParameters
            WHERE Name IN ('GOLD_NEGATIVE_BALANCE_AMENITY_LOSS_LINE',
                           'GOLD_NEGATIVE_BALANCE_SUBSEQUENT_AMENITY_LOSS',
                           'WAR_WEARINESS_POINTS_FOR_AMENITY_LOSS')""")}
    if len(rows)!=3:
        raise ValueError("missing economy parameters")
    return rows


def _loyalty() -> tuple[int,...]:
    """读取本机忠诚度分档，不从对手视野或未来状态取城市忠诚度。"""
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        rates=tuple(_fixed(str(v)) for v, in db.execute(
            "SELECT GrowthChange FROM LoyaltyLevels ORDER BY LoyaltyMin"))
    if rates!=(0,64,192,256):
        raise ValueError("different loyalty growth tiers")
    return rates


def _tier(p: _Panel,rates: tuple[int,...]) -> int | None:
    happiness,housing,occupation,other,observed=p.factors
    raw=max(0,(Q+int(happiness/100)+other)*housing//Q)
    candidates=[x for x in rates if raw*x//Q==observed]
    return candidates[0] if not occupation and len(candidates)==1 else None


def _diplomacy() -> dict[str,int]:
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        rules=db.execute("""
            SELECT ra.Value,a.Value FROM Modifiers m JOIN PolicyModifiers p USING(ModifierId)
            JOIN GovernmentModifiers g USING(ModifierId) JOIN ModifierArguments a USING(ModifierId)
            JOIN RequirementSetRequirements s ON s.RequirementSetId=m.SubjectRequirementSetId
            JOIN Requirements r USING(RequirementId) JOIN RequirementArguments ra USING(RequirementId)
            WHERE m.ModifierId IN ('CONSULATE_TIER1','CHANCERY_TIER2')
            AND m.ModifierType='MODIFIER_PLAYER_CITIES_ADJUST_CITY_ALL_YIELDS_CHANGE'
            AND g.GovernmentType='GOVERNMENT_AUTOCRACY' AND p.PolicyType='POLICY_GOV_AUTOCRACY'
            AND r.RequirementType='REQUIREMENT_CITY_HAS_BUILDING' AND ra.Name='BuildingType'
            AND a.Name='Amount' ORDER BY ra.Value""").fetchall()
    if rules!=[("BUILDING_CHANCERY","1"),("BUILDING_CONSULATE","1")]:
        raise ValueError("changed diplomatic building bonus")
    return {item:int(food)*Q for item,food in rules}


def _extra(item: str,deck: list[str],rules: dict[str,int]) -> int:
    if item not in rules:
        return 0
    sources=int(deck[0]=="GOVERNMENT_AUTOCRACY")+int("POLICY_GOV_AUTOCRACY" in deck[1:])
    if sources>1:
        raise ValueError("unverified stacking")
    return rules[item] if sources else 0


def _paired(lines: list[str],prior: list[str]) -> dict[str,int]:
    """要求旧指令流和整段本席城市面板逐行一致，不能把不同分支的误差归给原局。"""
    counts: dict[str,int]={}
    for prefix in ("PairTrial: PAIR5|","PlayerChange: Food55|"):
        seen=[r for r in lines if r.startswith(prefix)]
        if not seen or seen!=[r for r in prior if r.startswith(prefix)]:
            raise ValueError("different replay "+prefix)
        counts[prefix]=len(seen)
    return counts


def _audit(game: Path,folder: Path) -> dict[str,object]:
    files=_package(game)
    expected=json.loads((folder.parent/"expected.json").read_bytes())
    if {k:hashlib.sha256(v).hexdigest() for k,v in files.items()}!=expected:
        raise ValueError("changed experiment")
    session=_audit_branch(game,folder,130,files["PairTrial.lua"])
    old=(CLIENT.parent/"runs/local-64b/long/Lua.log").read_bytes()
    if hashlib.sha256(old).hexdigest()!=_NEW["64b"]:
        raise ValueError("changed original")
    raw=(folder/"Lua.log").read_bytes()
    lines=raw.decode("utf8",errors="replace").splitlines()
    counts=_paired(lines,old.decode("utf8",errors="replace").splitlines())
    panels=_read(lines)
    batch=_batch(game,"64b",_policy())
    saved=_saved_cities(game,folder)
    if panels.keys()!=batch.cities.keys() or sorted(saved.keys()-panels.keys())!=batch.missing:
        raise ValueError("different panel coverage")
    discrepancies: list[_Key]=[]
    rates=_loyalty()
    tiers: list[tuple[_Key,int | None]]=[]
    for k,c in batch.cities.items():
        p=panels[k]
        _signed(p)
        if ((p.total,p.needed,p.factors[-1])!=(c.amenities,c.required,c.modifier)
                or saved[k]!=(c.pop,c.stored)):
            raise ValueError("mismatched growth panel or save")
        happiness,housing,occupation,other,actual=p.factors
        fit=max(0,(Q+int(happiness/100)+other)*housing//Q)
        if occupation or fit!=actual:
            discrepancies.append(k)
            tiers.append((k,_tier(p,rates)))
    errors: list[dict[str,object]]=[]
    affected: Counter[str]=Counter()
    selected: list[dict[str,object]]=[]
    key=(136,1)
    risk=_risk({u:c for (t,s,u),c in batch.cities.items() if (t,s)==key},
               {u:p for (t,s,u),p in panels.items() if (t,s)==key})
    effects=_effects()
    rules=_diplomacy()
    decks={(int(r[2]),int(r[3])):r[5].split(",") for line in lines
           if line.startswith("PairTrial: PAIR5|") and "|deck|" in line for r in [line.split("|")]}
    revised_errors=0
    changed: list[_Key]=[]
    for case in batch.rows[1]:
        t,s,u=case.key
        a,b=panels[case.key],panels[t+1,s,u]
        delta=_changes(a,b)
        c=case.view.city
        plan=_model(case.view,effects,"high")
        forecast=_predict(plan)[0]
        extra=_extra(case.view.item,decks[t,s],rules)
        revised=_predict(plan._replace(bonus=plan.bonus+extra))[0]
        if revised!=forecast:
            changed.append(case.key)
        revised_errors+=int(revised!=case.actual[0])
        wrong=case.actual[0]!=forecast
        # 反事实仅替换发生变化的宜居度，保留此前的住房、其他修正和净粮。
        adjusted=max(0,_modifier(b.total-a.needed,c.housing-c.pop,a.factors[3]))
        corrected=_step(c.pop,c.stored,c.net,adjusted)
        inferred=_tier(a,rates)
        with_tier=None if inferred is None else _step(c.pop,c.stored,c.net,adjusted*inferred//Q)
        record=dict(key=case.key,delta=delta,amenities=[a.total,b.total],needed=a.needed,
                    q8=[a.factors[-1],b.factors[-1]],predicted=forecast,revised=revised,actual=case.actual[0],
                    posthoc=corrected,prior_tier_q8=inferred,posthoc_with_tier=with_tier)
        if wrong:
            errors.append(record)
            affected.update(delta.keys())
        if (t,s)==key:
            selected.append(record)
    return dict(log=hashlib.sha256(raw).hexdigest(),session=session,counts=counts,parameters=_params(),
                panels=len(panels),unexplained_growth=discrepancies,possible_tiers=tiers,starts=len(batch.rows[1]),
                errors=errors,coincident=dict(affected),focus=selected,risk=risk,
                autocracy=dict(changed=changed,errors=revised_errors))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_audit(args.game,args.folder),indent=2))
