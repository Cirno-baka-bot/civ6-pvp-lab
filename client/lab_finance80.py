"""第 130 回合本席政策对照，仅在内存里生成单次热座实验包。"""
from contextlib import closing
import csv
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from typing import NamedTuple

from client.lab_amenities79 import _package as _reference, _read, _signed
from client.lab_audit117 import _audit_branch
from client.lab_branch94 import CLIENT, _once
from client.lab_fast76 import _compile
from client.lab_growth76 import _cases, _saved_cities
from client.lab_housing78 import _Batch, _batch, _compare, _effects, _fit, _speed
from client.lab_orders77 import _Options, _correct, _forecast, _panels, _policy
from food_probe import Q, _fixed, _observe
from production_probe import DB

_OLD=CLIENT.parent/"runs/local-79a/long"
_CIV=("CIVILIZATION_ETHIOPIA","CIVILIZATION_BABYLON_STK")
_REFLOG="bd10e57134800ca382369a9839c0ae01c8a9c8ff95572fee886580ae290446cb"


class _Money(NamedTuple):
    balance: int
    income: int
    maintenance: int

    @property
    def net(self) -> int:
        return self.income-self.maintenance


def _rules() -> None:
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        rows=db.execute("""
            SELECT p.PolicyType,m.ModifierType,a.Value
            FROM Policies p JOIN PolicyModifiers pm USING(PolicyType)
            JOIN Modifiers m USING(ModifierId) JOIN ModifierArguments a USING(ModifierId)
            WHERE p.PolicyType IN ('POLICY_BASTIONS','POLICY_CONSCRIPTION')
            AND p.GovernmentSlotType='SLOT_MILITARY' AND a.Name='Amount'
            AND m.SubjectRequirementSetId IS NULL AND m.OwnerRequirementSetId IS NULL
            ORDER BY p.PolicyType,m.ModifierType""").fetchall()
    if rows!=[("POLICY_BASTIONS","MODIFIER_PLAYER_CITIES_ADJUST_OUTER_DEFENSE","6"),
              ("POLICY_BASTIONS","MODIFIER_PLAYER_CITIES_ADJUST_RANGED_STRIKE","5"),
              ("POLICY_CONSCRIPTION","MODIFIER_PLAYER_ADJUST_UNIT_MAINTENANCE_DISCOUNT","1")]:
        raise ValueError("different policy effects")


def _script(source: bytes) -> bytes:
    if hashlib.sha256(source).hexdigest()!="1163fe4de5f5b99731f86f0322d0dde50f0e8f012d706832a8d7dd065b5c81d6":
        raise ValueError("unverified checkpoint controller")
    body=source.partition(b"\n")[2]
    marker=b"local cards=(function()"
    body=_once(body,marker,b"local finance80=(function()\n"+(CLIENT/"lab_finance80.lua").read_bytes()
               +b"\nend)()\n"+marker)
    marker=b"    local pos,replacement,method=economy(c,view,before,menu)"
    body=_once(body,marker,marker+b"""
    if not pos then pos,replacement,method=finance80.choose(p,before,menu) end""")
    for anchor,extra in ((b'    log("begin")',b'    finance80.sample(Players[trial.seat],"begin")'),
                         (b'    if cards then log("deck|"..cards.key(p)) end',b'    finance80.sample(p,"end")'),
                         (b'            if pending.kind=="cards" then expected.deck=pending.key end',
                          b'            if pending.kind=="cards" then finance80.sample(p,"confirmed") end')):
        body=_once(body,anchor,anchor+b"\n"+extra)
    return f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body


def _package(game: Path) -> dict[str,bytes]:
    _rules()
    files=_reference(game)
    files["PairTrial.lua"]=_script(files["PairTrial.lua"])
    return files


def _ledger(lines: list[str],hands: int) -> dict[tuple[int,int,str],_Money]:
    """按本席行动窗口核对财政记录。第一个换卡回执必须属于本次干预。"""
    result: dict[tuple[int,int,str],_Money]={}
    active: tuple[int,int] | None=None
    previous: list[str]=[]
    swaps: set[tuple[int,int]]=set()
    for line in lines:
        if line.startswith("PairTrial: PAIR5|"):
            previous=line.split("|")[2:]
            if previous[2]=="begin":
                active=int(previous[0]),int(previous[1])
            elif previous[2:4]==["observed","cards"] and active is not None:
                if active in swaps:
                    raise ValueError("multiple policy changes in one hand")
                swaps.add(active)
            elif previous[2]=="end_requested":
                active=None
        if not line.startswith("PairTrial: Finance80|"):
            continue
        _,t,s,stage,g,y,m=line.split("|")
        key=int(t),int(s),stage
        marker={"begin":"begin","end":"deck","confirmed":"observed"}.get(stage)
        if active!=key[:2] or key in result or (marker and previous[2]!=marker):
            raise ValueError("out of order treasury sample")
        if stage=="confirmed" and previous[3:4]!=["cards"]:
            raise ValueError("missing policy confirmation")
        money=_Money(_fixed(g),_fixed(y),_fixed(m))
        if min(money)<0:
            raise ValueError("negative treasury component")
        result[key]=money
    expected: list[tuple[int,int,str]]=[]
    for hand in range(hands):
        stages=["begin","end"]
        if hand==1:
            stages=["begin","quote","confirmed","end"]
        elif (130+hand//2,hand%2) in swaps:
            stages.insert(1,"confirmed")
        expected.extend((130+hand//2,hand%2,x) for x in stages)
    # 回归城市提示发生在下一手开始后。这笔期初余额保留，但不计入完整手。
    if previous==[str(130+hands//2),str(hands%2),"refuse","unexpected_city"]:
        expected.append((130+hands//2,hands%2,"begin"))
    if list(result)!=expected or (130,1) not in swaps:
        raise ValueError("incomplete treasury sequence")
    return result


def _treatment(before: list[str],after: list[str]) -> dict[str,object]:
    old,new=([line.split("|") for line in lines if line.startswith("PairTrial: PAIR5|")]
             for lines in (before,after))
    if len(old)<48 or len(new)<49 or old[1:47]!=new[1:47] or old[47][4]!="siege":
        raise ValueError("different opening actions")
    deck=next(r[5] for r in old if r[2:5]==["130","1","deck"])
    if not deck.endswith(",POLICY_BASTIONS") or "POLICY_CONSCRIPTION" in deck:
        raise ValueError("unexpected original policy")
    replacement=deck.removesuffix("BASTIONS")+"CONSCRIPTION"
    if ([r[1] for r in new if r[-1]=="reserve80"]!=["48"]
            or new[47][1:]!=["48","130","1","sent","cards",replacement,"reserve80"]
            or new[48][1:]!=["49","130","1","observed","cards",replacement]
            or next(r[5] for r in new if r[2:5]==["130","1","deck"])!=replacement):
        raise ValueError("incorrect replacement")
    a,b=([r[2:] for r in events if r[4]=="sent" and r[-1]!="reserve80"] for events in (old,new))
    first=next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))
    return dict(first_event=48,common_orders=first,old_next=a[first:first+1],new_next=b[first:first+1])


def _stats(folder: Path,last: int) -> dict[tuple[int,int],dict[str,int]]:
    stats: dict[tuple[int,int],dict[str,int]]={}
    names=("cities","population","land","gold","science","culture","income","production","food")
    with (folder/"Player_Stats.csv").open(encoding="utf-8-sig",newline="") as stream:
        rows=csv.reader(stream,skipinitialspace=True)
        next(rows)
        for row in rows:
            if row[1] not in _CIV or int(row[0])>last:
                continue
            key=int(row[0]),_CIV.index(row[1])
            if key in stats or len(row)!=20:
                raise ValueError("invalid player statistics")
            stats[key]=dict(zip(names,(int(row[i]) for i in (2,3,6,12,14,15,16,18,19)),strict=True))
    if set(stats)!={(t,s) for t in range(130,last+1) for s in (0,1)}:
        raise ValueError("missing player statistics")
    return stats


def _damage(folder: Path,last: int) -> list[dict[str,int]]:
    """按数据行区分单位和城防受损，另列第三方伤害。"""
    totals=[dict(attacks=0,unit_damage_taken=0,defense_damage_taken=0,
                 outside_attacks_received=0,outside_unit_damage_taken=0) for _ in _CIV]
    with (folder/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
        rows=csv.reader(stream,skipinitialspace=True)
        next(rows)
        for row in rows:
            turn,a,b=map(int,row[:3])
            if not 130<=turn<=last or not {a,b}.intersection((0,1)):
                continue
            if len(row)!=13 or row[3] not in ("1:1","1:3") or min(map(int,row[-2:]))<0:
                raise ValueError("unrecognized duel damage")
            if {a,b}!={0,1}:
                if a!=62 or b not in (0,1) or row[3]!="1:1":
                    raise ValueError("unexpected third party interaction")
                totals[b]["outside_attacks_received"]+=1
                totals[b]["outside_unit_damage_taken"]+=int(row[-1])
                continue
            totals[a]["attacks"]+=1
            totals[a]["unit_damage_taken"]+=int(row[-2])
            target="unit_damage_taken" if row[3]=="1:1" else "defense_damage_taken"
            totals[b][target]+=int(row[-1])
    return totals


def _series(folder: Path,lines: list[str],last: int) -> list[dict[str,object]]:
    stats=_stats(folder,last)
    panels=_read(lines)
    rows: list[dict[str,object]]=[]
    for p in panels.values():
        _signed(p)
    for (turn,seat),row in sorted(stats.items()):
        # 原始交接编号对应同编号初档，面板解析器内部用前一轮为键。
        seen={uid:p for (t,s,uid),p in panels.items() if (t,s)==(turn-1,seat)}
        rows.append(dict(turn=turn,seat=seat,**row,observed_cities=len(seen),
                         bankruptcy={k:p.parts[10] for k,p in seen.items()},
                         weariness={k:p.parts[9] for k,p in seen.items()}))
    return rows


def _forecast_gold(ledger: dict[tuple[int,int,str],_Money],last: int) -> dict[str,object]:
    """按换卡时的收支外推，再逐回合比较结束行动后的收支与下一手余额。"""
    a,b=(ledger[130,1,stage] for stage in ("quote","confirmed"))
    if (a.balance,a.income)!=(b.balance,b.income) or a.balance+10*a.net>=0:
        raise ValueError("invalid policy comparison")
    checks: list[dict[str,object]]=[]
    for t in range(130,last):
        for s in (0,1):
            end=ledger[t,s,"end"]
            forecast=max(0,end.balance+end.net)
            actual=ledger[t+1,s,"begin"].balance
            checks.append(dict(turn=t,seat=s,predicted=forecast/Q,actual=actual/Q,error=(forecast-actual)/Q))
    return dict(net_before=a.net/Q,net_after=b.net/Q,saved=(a.maintenance-b.maintenance)/Q,
                before_10=(a.balance+10*a.net)/Q,after_10=(b.balance+10*b.net)/Q,
                observed_10=ledger[140,1,"begin"].balance/Q if last>=140 else None,checks=checks)


def _growth(game: Path,folder: Path,lines: list[str]) -> dict[str,object]:
    """复训仅用 55a。两条相同起点的轨迹分别计分，不合并为独立对局。"""
    saved=_saved_cities(game,folder)
    panels=_read(lines)
    if panels.keys()-saved.keys():
        raise ValueError("unknown city in panel")
    cities=_observe(lines,{k:saved[k] for k in panels})
    if cities.keys()!=panels.keys() or any(
            (c.amenities,c.required,c.modifier)!=(panels[k].total,panels[k].needed,panels[k].factors[-1])
            for k,c in cities.items()):
        raise ValueError("inconsistent growth observation")
    policy=_policy()
    orders=_panels(lines,policy)
    estimates=_forecast(orders,_Options(True,True,0))
    rows={n:_correct(_cases(lines,cities,n)[0],orders,estimates) for n in (1,5,10)}
    current=_Batch(cities,rows,sorted(saved.keys()-cities.keys()),
                   [k for k,p in orders.items() if p.fresh and p.progress])
    reference=_batch(game,"64b",policy)
    train=_batch(game,"55a",policy).rows[10]
    effects=_effects()
    with TemporaryDirectory() as directory:
        exe=_compile(Path(directory))
        mode,weights,results=_fit(exe,train,effects)
        views=[r.view for r in rows[10]]
        speed=_speed(exe,views,effects,mode) if len(views)>=8 else None
        repeated=_speed(exe,views*16,effects,mode) if 8<=len(views)<=512 else None
        # 只合并测速输入。训练时不使用对照实验的任一分支。
        pooled=_speed(exe,[r.view for r in train+reference.rows[10]+rows[10]],effects,mode)
    return dict(training="55a",samples=len(train),settings=len(results),mode=mode,weights=weights,
                missing=current.missing,observed=len(cities),speed=speed,repeated_16=repeated,pooled=pooled,
                original=_compare(reference,effects,mode,weights),changed=_compare(current,effects,mode,weights))


def _audit(game: Path,folder: Path) -> dict[str,object]:
    files=_package(game)
    expected=json.loads((folder.parent/"expected.json").read_bytes())
    if {k:hashlib.sha256(v).hexdigest() for k,v in files.items()}!=expected:
        raise ValueError("changed experiment")
    session=_audit_branch(game,folder,130,files["PairTrial.lua"])
    hands=session["hands"]
    if not isinstance(hands,int) or hands<2 or hands%2 or session["pending"]:
        raise ValueError("incomplete paired hands")
    last=min(142,129+hands//2)
    raw=(folder/"Lua.log").read_bytes()
    prior=(_OLD/"Lua.log").read_bytes()
    if hashlib.sha256(prior).hexdigest()!=_REFLOG:
        raise ValueError("changed control log")
    before,after=(data.decode("utf8",errors="replace").splitlines() for data in (prior,raw))
    ledger=_ledger(after,hands)
    treatment=_treatment(before,after)
    original=_series(_OLD,before,last)
    changed=_series(folder,after,last)
    if original[:2]!=changed[:2]:
        raise ValueError("different initial player stats")
    return dict(log=hashlib.sha256(raw).hexdigest(),reference=_REFLOG,session=session,
                through=last,treatment=treatment,forecast=_forecast_gold(ledger,last),
                accounts=[dict(turn=t,seat=s,stage=k,gold=m.balance/Q,income=m.income/Q,cost=m.maintenance/Q)
                          for (t,s,k),m in ledger.items()],
                original=original,changed=changed,original_damage=_damage(_OLD,last),
                changed_damage=_damage(folder,last),growth=_growth(game,folder,after))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_audit(args.game,args.folder),indent=2))
