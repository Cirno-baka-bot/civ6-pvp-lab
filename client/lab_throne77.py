"""用续局前本席建造记录检验军阀宝座持续生效的假设。只做赛后诊断。"""
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3

from client.lab_orders77 import (CLIENT, _Key, _Panel, _Options, _forecast, _mark, _panels,
                                 _policy, _read, _timing, _train)
from code_probe import verify_inputs
from production_probe import DB

_PREFIX="e12d2ade5185b5e3e4999cf95c3388e27779d056c79707f580e60ee0c3e1f5b6"


def _targets() -> dict[str,int]:
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        rules={(kind,district):int(value) for kind,district,value in db.execute("""
            SELECT d.EffectType,r.Value,a.Value FROM BuildingModifiers b
            JOIN Modifiers m USING(ModifierId) JOIN DynamicModifiers d USING(ModifierType)
            JOIN ModifierArguments a ON a.ModifierId=m.ModifierId AND a.Name='Amount'
            JOIN ModifierArguments r ON r.ModifierId=m.ModifierId AND r.Name='DistrictType'
            WHERE b.BuildingType='BUILDING_GOV_CONQUEST' AND d.CollectionType='COLLECTION_PLAYER_CITIES'
            AND m.OwnerRequirementSetId IS NULL AND m.SubjectRequirementSetId IS NULL""")}
        if rules!={("EFFECT_ADJUST_"+kind+"_PRODUCTION",district):rate
                   for kind in ("DISTRICT","BUILDING")
                   for district,rate in (("DISTRICT_ENCAMPMENT",30),("DISTRICT_HARBOR",20))}:
            raise ValueError("changed district bonuses")
        bonuses: dict[str,int]={}
        for (kind,district),rate in rules.items():
            if kind=="EFFECT_ADJUST_DISTRICT_PRODUCTION":
                bonuses[district]=rate
            else:
                for unit, in db.execute("SELECT BuildingType FROM Buildings WHERE PrereqDistrict=?",(district,)):
                    bonuses[unit]=rate
        return bonuses


def _inferred(prefix: dict[_Key,_Panel],opts: _Options) -> list[_Key]:
    """完工预测与同席次回合新单一致才保留推断，不能排除取消或后来被掠夺。"""
    pred=_forecast(prefix,opts)
    return [(t,s,u) for (t,s,u),p in prefix.items()
            if p.item=="BUILDING_GOV_CONQUEST" and pred[t,s,u].total>=p.cost
            and (t+1,s,u) in prefix and prefix[t+1,s,u].fresh]


def _apply(panels: dict[_Key,_Panel],prior: list[_Key],rates: dict[str,int]) -> dict[_Key,_Panel]:
    if not prior or max(t for t,_,_ in prior)+1>=min(t for t,_,_ in panels):
        raise ValueError("requires earlier construction history")
    owners={s for _,s,_ in prior}
    return {k:p._replace(bonus=p.bonus+rates.get(p.item,0)) if k[1] in owners else p
            for k,p in panels.items()}


def _compare(game: Path) -> dict[str,object]:
    verify_inputs(game)
    rates=_targets()
    policy=_policy()
    train,truth,_=_read("55a",policy)
    opts,_=_train(train,truth)
    raw=(CLIENT.parent/"runs/local-57a/long/Lua.log").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=_PREFIX:
        raise ValueError("changed opening")
    prefix=_panels(raw.decode("utf8",errors="replace").splitlines(),policy)
    prior=_inferred(prefix,opts)
    results: dict[str,object]={}
    for name in ("61c","70c"):
        panels,labels,_=_read(name,policy)
        if max(k[0] for k in prefix)>=min(k[0] for k in panels):
            raise ValueError("overlapping opening")
        updated=_apply(panels,prior,rates)
        affected={k:r for k,r in labels.items() if panels[k]!=updated[k]}
        scores: dict[str,object]={}
        for variant,inputs in (("off",panels),("assumed_active",updated)):
            pred=_forecast(inputs,opts)
            scores[variant]=dict(affected=_mark(inputs,affected,pred),all=_mark(inputs,labels,pred),
                timing=_timing(inputs,labels,pred),
                misses=[k for k,r in labels.items()
                        if (pred[k].total>=inputs[k].cost)!=(r.total>=10*r.cost)])
        results[name]=scores
    return dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                prefix=_PREFIX,prior=prior,bonus=rates,results=results)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_compare(parser.parse_args().game),indent=2))
