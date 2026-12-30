"""把两席实际攻击顺序与引擎战斗表一一配对，统计同手集火和混编。"""
import argparse
from collections import Counter
import csv
from functools import lru_cache
import json
import os
from pathlib import Path

from client.check_duo import _shot,_shot_checks,_shot_differences
from client.combat_table import _BATTLE_STEPS, _battle_rolls
from client.live_summary import _verify_save,summarize
from code_probe import Q
from saves import unpack
from state_probe import _catalog,_parse,_plot,_State

Key=tuple[str,str,str,str,str]
PREVIEW={"ranged":"shot","melee":"preview","shell":"siege","assault":"siege"}


def _retaliation(row: list[str],loss: int) -> dict[str,object]:
    attack,defense,amod,dmod,taken,dealt=map(int,row[7:])
    difference=defense+dmod-attack-amod
    values=_battle_rolls(difference*Q)
    possible={v for _,hits in _BATTLE_STEPS if hits[6]==loss for v in hits}
    return dict(turn=int(row[0]),actor=row[4],unit=row[5],preview=loss,taken=taken,dealt=dealt,
                integer_difference=difference,integer_preview=values[6],integer_hit=taken in values,
                preview_compatible=taken in possible)


def _index(rows: list[list[str]]) -> dict[Key,list[str]]:
    index: dict[Key,list[str]]={}
    for row in rows:
        if len(row)!=13:
            raise ValueError("unknown battle table")
        if row[1:3] not in (["0","1"],["1","0"]) or row[3] not in ("1:1","1:3"):
            continue
        key=(row[0],row[1],row[2],row[3],row[4])
        if key in index:
            raise ValueError("ambiguous attack identity")
        index[key]=row
    return index


def _center(state: _State,seat: int,city: str,command: str) -> str:
    """将控制器的目标城市对应到同一格的市中心区域。"""
    _,_,_,x,y=map(int,command.split(","))
    site=_plot(x,y,40)
    tile=state.tiles[site]
    district=state.districts.get(site)
    if (tile.owner!=seat or str(tile.city)!=city or tile.district is None
            or site not in state.cities or state.cities[site][:2]!=(seat,int(city))
            or district is None or district.kind!="DISTRICT_CITY_CENTER" or not district.complete):
        raise ValueError("city and district evidence disagree")
    return str(tile.district)


def report(folder: Path) -> dict[str,object]:
    @lru_cache(maxsize=1)
    def catalog() -> dict[int,str]:
        game=Path(os.environ.get("CIV6_ROOT",r"D:\SteamLibrary\steamapps\common\Sid Meier's Civilization VI"))
        return _catalog(game)

    @lru_cache(maxsize=1)
    def at_turn(turn: int) -> _State:
        path=folder/"auto"/f"AutoSave_{turn:04d}.Civ6Save"
        if not path.is_file():
            raise ValueError("missing turn start for city attack")
        blob=path.read_bytes()
        _verify_save(blob,True)
        return _parse(unpack(blob)[1],catalog(),side=40)

    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    if any("SIMULATED_API_ONLY" in s for s in lines):
        raise ValueError("fixture")
    events=[s.split("PAIR5|",1)[1].split("|") for s in lines if s.startswith("PairTrial: PAIR5|")]
    checks=_shot_checks(lines,True)
    with (folder/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
        rows=csv.reader(stream,skipinitialspace=True)
        if next(rows)[-2:]!=["AttackerDmg","DefenderDmg"]:
            raise ValueError("missing damage columns")
        battles=_index(list(rows))
    if not battles or not events:
        raise ValueError("no recorded battles")
    counts: Counter[str]=Counter()
    methods: Counter[str]=Counter()
    shooters: Counter[str]=Counter()
    groups: dict[tuple[str,str,str,str],list[str]]={}
    fine=coarse=0
    counterattacks: list[dict[str,object]]=[]
    interrupted: dict[str,object] | None=None
    # A verified capture can change both city and district IDs before the other seat acts.
    transfers: dict[tuple[str,str,str],tuple[str,str,int]]={}
    for i,r in enumerate(events):
        if int(r[0])!=i+1:
            raise ValueError("broken sequence")
        if r[3]!="sent" or r[4] not in PREVIEW:
            continue
        t,s,_,kind,command=r[1:6]
        prior=events[i-1]
        if prior[1:4]!=[t,s,PREVIEW[kind]]:
            raise ValueError("missing attack preview")
        actor=command.split(",")[0]
        unit=kind in ("ranged","melee")
        if unit and prior[4]!=actor:
            raise ValueError("wrong attacker")
        if unit:
            target=prior[5]
        else:
            _,_,_,x,y=command.split(",")
            defender=1-int(s)
            transfer=transfers.get((t,x,y))
            checkpoint=int(t)
            if transfer:
                if transfer[:2]!=(str(defender),prior[4]) or i<=transfer[2]:
                    raise ValueError("wrong post-capture target")
                checkpoint+=1
            target=_center(at_turn(checkpoint),defender,prior[4],command)
        obj="1:1" if unit else "1:3"
        key=(t,s,str(1-int(s)),obj,actor+":"+target)
        if key not in battles:
            raise ValueError("unmatched order "+str(key))
        battle=battles.pop(key)
        follow=events[i+1:i+3]
        if kind=="assault":
            counterattacks.append(_retaliation(battle,int(prior[-1])))
            if len(follow)==1 and follow[0][1:]==[t,s,"refuse","timeout"]:
                # The engine battle happened. Never count it as acknowledged.
                if summarize(folder)["pending"]!=[kind,command]:
                    raise ValueError("unverified interrupted assault")
                interrupted=counterattacks[-1]
                continue
        if (kind=="assault" and len(follow)==1 and
                follow[0][1:]==[t,s,"terminal",s,"VICTORY_CONQUEST","assault"]):
            counts["ending_assault"]+=1
        elif (len(follow)!=2 or follow[0][1:4]!=[t,s,"effect"]
              or follow[1][1:]!=[t,s,"observed",kind,command]):
            raise ValueError("missing attack receipt")
        elif kind=="assault" and follow[0][4].startswith("captured,"):
            _,city,_,_=follow[0][4].split(",")
            kept=f"{city},{x},{y}"
            if [e[1:] for e in events[i+3:i+6]]==[
                    [t,s,"sent","keep",kept,"-"],[t,s,"effect","kept"],[t,s,"observed","keep",kept]]:
                transfers[t,x,y]=s,city,i+5
        if kind=="ranged":
            details=checks.pop(int(prior[0]))
            effect=follow[0][4]
            _shot(prior[4:],command,effect,True,details)
            attack,defense,amod,dmod,taken,dealt=map(int,battle[7:])
            if taken or (attack+amod,defense+dmod)!=tuple(map(int,details[1:3])):
                raise ValueError("ranged power disagrees "+str(key))
            health=int(prior[6])
            if effect!=("vacant" if dealt>=health else f"hp_{health-dealt}"):
                raise ValueError("ranged receipt disagrees "+str(key))
            possible=_shot_differences(prior[6],prior[7],prior[-1],details)
            fine+=any(dealt in _battle_rolls(q) for q in possible)
            coarse+=dealt in _battle_rolls(int(prior[7])*Q)
            shooters[battle[5]]+=1
            methods[prior[-1]]+=1
        counts[kind]+=1
        groups.setdefault((t,s,obj,target),[]).append(kind)
    if battles or checks:
        raise ValueError("unmatched combat records")
    combos=Counter("+".join(actions) for actions in groups.values() if len(actions)>1)
    return dict(actions=dict(counts),ranged_models=dict(methods),shooters=dict(shooters),
                same_target=dict(combos),precise=fine,integer=coarse,
                counterattacks=counterattacks,interrupted=interrupted)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    print(json.dumps(report(parser.parse_args().folder),indent=2))
