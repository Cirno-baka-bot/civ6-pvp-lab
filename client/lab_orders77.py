"""按本席面板预测本轮生产。实机生产表只用于事后打分。"""
from collections import Counter, defaultdict
from contextlib import closing
import csv
import hashlib
from itertools import product
from pathlib import Path
import sqlite3
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import NamedTuple

from client.lab_fast76 import _compact, _compile, _ratings, _reference, _run, _winner
from client.lab_growth76 import CLIENT, _LOGS, _Case, _Key, _fixed, _load, _plan, _predict, _score
from code_probe import Q
from production_probe import DB

_CSV={
    "55a":"b9dc63a8e26d5162e52b66f32ab1f3bc941847bdfaa84ba52291b295cbf3e9e1",
    "61c":"60cc9955df90749d893ef64538fb7bacb96cba97da0366b46b86bbdd897d310f",
    "70c":"b7a0a205a554cb56b67a1b3c783b22e8122725e0b164a2ffe680f30f3935e3b8",
}


class _Panel(NamedTuple):
    item: str
    progress: int
    cost: int
    rate: int
    bonus: int
    fresh: bool


class _Receipt(NamedTuple):
    turn: int
    name: str
    added: int
    item: str
    total: int
    cost: int


class _Estimate(NamedTuple):
    total: int
    rate: int
    spill: int


def _policy() -> dict[str,int]:
    """只支持本机斯巴达教育的六个时代和兵种组合。"""
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        args: dict[str,dict[str,str]]=defaultdict(dict)
        for mid,kind,group,effect,owner,subject,key,value in db.execute("""
            SELECT p.ModifierId,m.ModifierType,d.CollectionType,d.EffectType,
                   m.OwnerRequirementSetId,m.SubjectRequirementSetId,a.Name,a.Value
            FROM PolicyModifiers p JOIN Modifiers m USING(ModifierId)
            JOIN DynamicModifiers d USING(ModifierType) JOIN ModifierArguments a USING(ModifierId)
            WHERE p.PolicyType='POLICY_AGOGE'"""):
            if (kind,group,effect,owner,subject)!=("MODIFIER_PLAYER_CITIES_ADJUST_UNIT_TAG_ERA_PRODUCTION",
                    "COLLECTION_PLAYER_CITIES","EFFECT_ADJUST_UNIT_TAG_ERA_PRODUCTION",None,None):
                raise ValueError("unsupported policy condition")
            args[mid][key]=value
        allowed={(a["EraType"],a["UnitPromotionClass"]):int(a["Amount"]) for a in args.values()}
        if len(args)!=6 or allowed!={("ERA_"+e,"PROMOTION_CLASS_"+c):50
                for e in ("ANCIENT","CLASSICAL") for c in ("MELEE","RANGED","ANTI_CAVALRY")}:
            raise ValueError("changed policy targets")
        result: dict[str,int]={}
        for unit,pc,tech,civic,te,ce in db.execute("""
            SELECT u.UnitType,u.PromotionClass,u.PrereqTech,u.PrereqCivic,t.EraType,c.EraType
            FROM Units u LEFT JOIN Technologies t ON t.TechnologyType=u.PrereqTech
            LEFT JOIN Civics c ON c.CivicType=u.PrereqCivic"""):
            if tech and not te or civic and not ce or te and ce and te!=ce:
                raise ValueError("ambiguous unit era")
            # 无前置的起始兵按远古处理。只用于这几段记录。
            pair=(te or ce or "ERA_ANCIENT",pc)
            if pair in allowed:
                result[unit]=allowed[pair]
        return result


def _panels(lines: list[str],bonus: dict[str,int]) -> dict[_Key,_Panel]:
    panels: dict[_Key,_Panel]={}
    orders: dict[_Key,str]={}
    cards: dict[tuple[int,int],list[str]]={}
    for line in lines:
        if not line.startswith("PairTrial: PAIR5|"):
            continue
        r=line.split("|")
        t,s=int(r[2]),int(r[3])
        if r[4]=="deck":
            cards[t,s]=r[5].split(",")
        elif r[4]=="observed" and r[5] in ("build","district"):
            uid,item,*_=r[6].split(",")
            orders[t,s,int(uid)]=item
        elif r[4]=="snapshot":
            k=t,s,int(r[5])
            item=r[-4]
            a,c,h=map(_fixed,r[-3:])
            fresh=k in orders
            # 恢复建造时新下单也可能已有进度，进度以本席面板为准。
            if (k in panels or not 0<=a<c or a%Q or h<0 or (fresh and orders[k]!=item)):
                raise ValueError("inconsistent panel")
            extra=bonus.get(item,0) if "POLICY_AGOGE" in cards[t,s] else 0
            panels[k]=_Panel(item,a,c,h,extra,fresh)
    return panels


def _align(panels: dict[_Key,_Panel],rows: list[_Receipt]) -> tuple[dict[_Key,_Receipt],dict[str,object]]:
    """按整段进度识别城名，排除一位小数读数不足以分辨的结果。"""
    turns: dict[int,list[_Receipt]]=defaultdict(list)
    for row in rows:
        turns[row.turn].append(row)
    def matches(p: _Panel,r: _Receipt) -> bool:
        # 两个保留一位小数的量相减，向两端各放宽 0.1 锤。
        delta=(r.total-r.added)*Q-10*p.progress
        return p.item==r.item and p.cost==r.cost*Q and -Q<=delta<11*Q
    votes: dict[tuple[int,int],Counter[str]]=defaultdict(Counter)
    for (t,s,u),p in panels.items():
        votes[s,u].update(r.name for r in turns[t+1] if matches(p,r))
    names: dict[tuple[int,int],str]={}
    for city,counts in votes.items():
        top=counts.most_common(2)
        if not top or top[0][1]<2 or (len(top)>1 and top[0][1]<=2*top[1][1]):
            raise ValueError("ambiguous city identity")
        names[city]=top[0][0]
    used: set[tuple[int,str]]=set()
    labels: dict[_Key,_Receipt]={}
    excluded: list[tuple[_Key,str]]=[]
    switches: list[_Key]=[]
    for k,p in panels.items():
        t,s,u=k
        name=names[s,u]
        found=[r for r in turns[t+1] if r.name==name]
        if (t,name) in used or len(found)>1:
            raise ValueError("ambiguous production entry")
        used.add((t,name))
        if not found:
            excluded.append((k,"missing"))
            continue
        row=found[0]
        if not matches(p,row):
            excluded.append((k,"different_item" if row.item!=p.item else "inconsistent"))
            continue
        nxt=panels.get((t+1,s,u))
        if row.total==10*row.cost and not (nxt and nxt.fresh):
            excluded.append((k,"rounded_boundary"))
            continue
        if nxt and nxt.fresh!=(row.total>=10*row.cost):
            switches.append(k)
        labels[k]=row
    return labels,dict(panels=len(panels),excluded=excluded,switch_disagreements=switches,
                       matches=[(s,u,v.most_common(2)) for (s,u),v in votes.items()])


def _read(name: str,bonus: dict[str,int]) -> tuple[dict[_Key,_Panel],dict[_Key,_Receipt],dict[str,object]]:
    folder=CLIENT.parent/f"runs/local-{name}/long"
    log=(folder/"Lua.log").read_bytes()
    data=(folder/"City_BuildQueue.csv").read_bytes()
    if hashlib.sha256(log).hexdigest()!=_LOGS[name] or hashlib.sha256(data).hexdigest()!=_CSV[name]:
        raise ValueError("changed local trial")
    panels=_panels(log.decode("utf8",errors="replace").splitlines(),bonus)
    records=csv.reader(data.decode("utf-8-sig").splitlines(),skipinitialspace=True)
    next(records)
    def tenths(x: str) -> int:
        whole,digit=x.split(".")
        if len(digit)!=1 or not whole.isdigit():
            raise ValueError("unexpected production precision")
        return int(whole)*10+int(digit)
    rows=[_Receipt(int(t),m,tenths(b),i,tenths(f),int(c)) for t,m,b,i,f,c,_ in records]
    labels,audit=_align(panels,rows)
    return panels,labels,audit


class _Options(NamedTuple):
    memory: bool
    overflow: bool
    fraction: int


def _forecast(panels: dict[_Key,_Panel],opts: _Options,policy: bool=True) -> dict[_Key,_Estimate]:
    """用连续面板追踪小数。换单时只结转估算的基础锤余量。"""
    result: dict[_Key,_Estimate]={}
    for k in sorted(panels):
        t,s,u=k
        p=panels[k]
        prev=t-1,s,u
        fraction=opts.fraction if p.progress else 0
        carry=0
        if prev in result:
            old=panels[prev]
            last=result[prev]
            if p.fresh:
                if opts.overflow:
                    carry=last.spill
            elif (opts.memory and old.item==p.item and old.cost==p.cost
                  and last.total//Q==p.progress//Q):
                fraction=last.total%Q
        base=p.rate+carry
        extra=p.bonus if policy else 0
        rate=p.rate*(100+extra)//100
        start=p.progress+fraction
        total=start+base*(100+extra)//100
        result[k]=_Estimate(total,rate,max(0,start+base-p.cost))
    return result


def _mark(panels: dict[_Key,_Panel],labels: dict[_Key,_Receipt],
          predicted: dict[_Key,_Estimate]) -> dict[str,int]:
    late=early=error=done=close=0
    for k,r in labels.items():
        actual=r.total>=10*r.cost
        finished=predicted[k].total>=panels[k].cost
        difference=abs(10*predicted[k].total-Q*r.total)
        done+=actual
        late+=actual and not finished
        early+=finished and not actual
        error+=difference
        close+=difference<=Q
    return dict(n=len(labels),completed=done,late=late,early=early,within_tenth=close,
                error_q8_tenths=error)


def _train(panels: dict[_Key,_Panel],labels: dict[_Key,_Receipt]) -> tuple[_Options,list[dict[str,object]]]:
    history: list[dict[str,object]]=[]
    rank: list[tuple[int,int,_Options]]=[]
    for m,o,f in product((False,True),(False,True),range(0,Q,Q//4)):
        opts=_Options(m,o,f)
        score=_mark(panels,labels,_forecast(panels,opts))
        history.append(dict(options=opts,score=score))
        rank.append((score["early"]+score["late"],score["error_q8_tenths"],opts))
    return min(rank)[-1],history


def _horizon(p: _Panel,e: _Estimate) -> int:
    if e.total>=p.cost:
        return 1
    if e.rate<=0:
        return 11
    return min(11,1+(p.cost-e.total+e.rate-1)//e.rate)


def _timing(panels: dict[_Key,_Panel],labels: dict[_Key,_Receipt],
            predicted: dict[_Key,_Estimate]) -> dict[str,int]:
    """只核对连续可跟踪到完工或第十步的队首。第 11 档表示十步内未完成。"""
    n=hits=finished=exact=0
    for (t,s,u),p in panels.items():
        eta=_horizon(p,predicted[t,s,u])
        for j in range(1,11):
            key=t+j-1,s,u
            r=labels.get(key)
            if not r or r.item!=p.item or (j>1 and panels[key].fresh):
                break
            if r.total>=10*r.cost or j==10:
                done=r.total>=10*r.cost
                n+=1
                finished+=done
                hits+=eta==(j if done else 11)
                exact+=done and eta==j
                break
    return dict(n=n,hits=hits,completed=finished,completed_hits=exact,excluded=len(panels)-n)


def _correct(rows: list[_Case],panels: dict[_Key,_Panel],
             predicted: dict[_Key,_Estimate]) -> list[_Case]:
    """把首轮额外进度折进剩余成本，只用于沿用上版的完工时间输入。"""
    result: list[_Case]=[]
    for row in rows:
        p,e=panels[row.key],predicted[row.key]
        if (row.view.item,row.view.remaining,row.view.rate)!=(p.item,p.cost-p.progress,p.rate):
            raise ValueError("different city snapshots")
        view=row.view._replace(remaining=max(1,p.cost-e.total+e.rate),rate=e.rate)
        if _plan(view,"steady").when!=_horizon(p,e):
            raise ValueError("unsupported completion time")
        result.append(row._replace(view=view))
    return result


def _report(panels: dict[_Key,_Panel],labels: dict[_Key,_Receipt],
            opts: _Options) -> tuple[dict[_Key,_Estimate],dict[str,object]]:
    report: dict[str,object]={}
    for title,variant,policy in (("panel",_Options(False,False,0),False),
                                 ("card",_Options(False,False,0),True),
                                 ("trained",opts,True)):
        result=_forecast(panels,variant,policy)
        misses=[dict(key=k,item=panels[k].item,cost=r.cost,forecast=result[k].total/Q,
                     actual=r.total/10) for k,r in labels.items()
                if (result[k].total>=panels[k].cost)!=(r.total>=10*r.cost)]
        report[title]=dict(single=_mark(panels,labels,result),timing=_timing(panels,labels,result),
                           misses=misses)
    return result,report


def _experiment(game: Path) -> dict[str,object]:
    bonus=_policy()
    first,labels,audit=_read("55a",bonus)
    opts,history=_train(first,labels)
    report: dict[str,object]={}
    batches: list[_Case]=[]
    with TemporaryDirectory() as tmp:
        exe=_compile(Path(tmp))
        for name in ("55a","61c","70c"):
            if name=="55a":
                panels=first
            else:
                panels,labels,audit=_read(name,bonus)
            estimates,detail=_report(panels,labels,opts)
            original,_=_load(game,name)
            revised=_correct(original,panels,estimates)
            if name=="55a":
                metrics=_compact(exe,revised,8)
                weights=_winner(metrics)
                reference=_reference([r.view for r in revised])
                if metrics!=_ratings(revised,reference):
                    raise ValueError("training mismatch")
            growth: dict[str,object]={}
            for label,rows,w in (("original",original,(5,0,1)),("new_eta",revised,(5,0,1)),
                                 ("retrained",revised,weights)):
                paths=[_predict(_plan(r.view,"rank",w)) for r in rows]
                growth[label]={str(t):_score(rows,paths,t) for t in (1,5,10)}
            report[name]=dict(audit=audit,orders=detail,growth=growth)
            batches.extend(revised)
        views=[r.view for r in batches]
        start=perf_counter_ns()
        expected=_reference(views)
        python_ns=perf_counter_ns()-start
        timings: list[int]=[]
        for _ in range(5):
            start=perf_counter_ns()
            output,_=_run(exe,views,8,1)
            timings.append(perf_counter_ns()-start)
            if output!=expected:
                raise ValueError("native trajectory mismatch")
    count=len(views)*len(metrics)
    return dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                logs=_LOGS,csv=_CSV,eligible=bonus,options=opts,training=history,
                growth_weights=weights,growth_metrics=metrics,results=report,
                speed=dict(paths=count,threads=8,python_ns=python_ns,native_ns=timings,
                           per_second=round(count*1e9/median(timings))))


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_experiment(parser.parse_args().game),indent=2))
