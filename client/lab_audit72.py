"""离线核对第 201 回合本席的标准编制金币菜单。"""
import csv
import hashlib
from pathlib import Path
import re

from client.lab_audit70 import _audit70
from client.lab_branch201 import PREVIOUS
from client.lab_gold72 import _buy72, _measure72, _probe72
from client.lab_probe94 import _compare

CONTROL=PREVIOUS.parents[1]/"local-70c/long"


def _menu(rows: list[str]) -> dict[str,object]:
    header=rows[0].split("|") if rows else []
    if (len(header)!=5 or header[:3]!=["begin","201","0"] or rows[-1]!="end"
            or rows[1:-1]!=sorted(set(rows[1:-1]))):
        raise ValueError("malformed menu")
    balance,n=map(int,header[3:])
    cities: dict[int,list[int]]={}
    choices: dict[str,list[int]]={}
    seen: set[tuple[int,str]]=set()
    for row in rows[1:-1]:
        fields=row.split("|")
        if fields[0]=="city" and len(fields)==6:
            city,x,y,count,head=map(int,fields[1:])
            if city in cities or not (0<=x<40 and 0<=y<40 and count>=0):
                raise ValueError("bad city")
            cities[city]=[x,y,count,head]
            continue
        kind,key,unit,price,legal,afford,resource,stock,cost=fields
        city=int(key)
        if (kind!="unit" or city not in cities or (city,unit) in seen
                or not re.fullmatch("UNIT_[A-Za-z0-9_]+",unit)
                or legal not in ("0","1") or afford not in ("0","1")
                or not re.fullmatch("-|RESOURCE_[A-Za-z0-9_]+",resource)
                or min(int(price),int(stock),int(cost))<0
                or resource=="-" and (stock,cost)!=("0","0")):
            raise ValueError("bad purchase row")
        seen.add((city,unit))
        if legal==afford=="1":
            if int(price)>balance:
                raise ValueError("over budget")
            choices.setdefault(unit,[]).append(city)
    if (set(cities)!={65536,131073,196610,262147,327684,589830}
            or len({tuple(v[:2]) for v in cities.values()})!=6 or balance<0
            or sum(map(len,choices.values()))!=n):
        raise ValueError("incomplete purchase menu")
    return dict(balance=balance,cities=cities,visible=len(seen),available=n,choices=choices)


def _samples(lines: list[str]) -> dict[str,object]:
    data=[s.removeprefix("PairTrial: ") for s in lines
          if s.startswith(("PairTrial: Gold72|","PairTrial: Limits72|"))]
    mid=len(data)//2
    if (mid<3 or data[:mid]!=data[mid:] or not data[0].startswith("Limits72|")
            or len(data[0].split("|"))!=6 or not all(s.startswith("Gold72|") for s in data[1:mid])):
        raise ValueError("unstable gold samples")
    rows=[s.removeprefix("Gold72|") for s in data[1:mid]]
    return dict(**_menu(rows),limits=data[0].split("|")[1:],rows=rows)


def _audit72(game: Path,folder: Path) -> dict[str,object]:
    script=_probe72(game)["PairTrial.lua"]
    if script!=(folder/"PairTrial.lua").read_bytes():
        raise ValueError("wrong probe")
    session=hashlib.sha256(script.partition(b"\n")[2]).hexdigest()
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    reference=(CONTROL/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    prefix=("PairTrial: PAIR5|","PairTrial: Resource56|","PairTrial: Branch94|resume|")
    expected=[s for s in reference if s.startswith(prefix)][:7]
    expected[0]=f"PairTrial: PAIR5|1|201|0|session|{session}|841729|381629|100|0"
    expected.append("PairTrial: PAIR5|6|201|0|refuse|gold_sampled")
    if ([s for s in lines if s.startswith(prefix)]!=expected or lines[-1]!="PairTrial: Lab94|exit|201"
            or any(t in s for s in lines for t in ("Runtime Error:","PairTrial API","SIMULATED_API_ONLY"))):
        raise ValueError("unexpected hand")
    return dict(reload=_compare(game,folder,201),**_samples(lines),training_eligible=False)


def _receipt(lines: list[str]) -> dict[str,int]:
    records=[s for s in lines if s.startswith(("PairTrial: Buy72|","PairTrial: PAIR5|"))]
    orders=[s for s in records if s.startswith("PairTrial: Buy72|")]
    if (len(orders)!=2 or records[5:7]!=orders
            or records[4]!="PairTrial: PAIR5|5|201|0|research|TECH_INDUSTRIALIZATION|CIVIC_CAPITALISM|on"):
        raise ValueError("purchase order missing or repeated")
    request,receipt=[s.split("|")[1:] for s in orders]
    if (len(request)!=12 or request[:10]!=["sent","201","0","65536","UNIT_INFANTRY","4121","800",
            "RESOURCE_NITER","50","10"] or request[10]!="40"
            or request[11]!="-1721899392" or len(receipt)!=12
            or receipt[:7]!=["observed",*request[1:5],"3321","45"] or receipt[11]!=request[11]):
        raise ValueError("wrong infantry receipt")
    uid,x,y,moves=map(int,receipt[7:11])
    if not (uid>0 and 0<=x<40 and 0<=y<40 and moves>=0):
        raise ValueError("invalid spawn")
    return dict(unit=uid,x=x,y=y,moves=moves,paid=800,shown_niter=10,spent_niter=5,reserved=int(request[10]))


def _stats(folder: Path,last: int) -> list[dict[str,int]]:
    """两边只比较同回合初的本国数据，避免把未完成回合拼进结果。"""
    result: list[dict[str,int]]=[]
    with (folder/"Player_Stats.csv").open(encoding="utf-8-sig",newline="") as stream:
        for row in csv.DictReader(stream,skipinitialspace=True):
            turn=int(row["Game Turn"])
            if turn>last or row["Player"]!="CIVILIZATION_ETHIOPIA":
                continue
            if turn!=201+len(result):
                raise ValueError("missing or duplicate stats")
            result.append(dict(turn=turn,cities=int(row["Num Cities"]),land=int(row["Land Units"]),
                               gold=int(row["BALANCE: Gold"]),population=int(row["Population"])))
    if not result or result[-1]["turn"]!=last:
        raise ValueError("missing comparison end")
    return result


def _measurement(game: Path,folder: Path) -> None:
    script=(folder/"PairTrial.lua").read_bytes()
    lines=(folder/"Lua.log").read_bytes()
    if (hashlib.sha256(lines).hexdigest()!="0ba1e5053156e4c917e7ee0624e2a5e69d076f3bd4155477b9d1c90598b89898"
            or script!=_measure72(game)["PairTrial.lua"]):
        raise ValueError("unexpected measurement")
    evidence=[r for r in lines.decode("utf8",errors="replace").splitlines()
              if r.startswith(("PairTrial: Buy72|","PairTrial: Measure72|"))]
    request="PairTrial: Buy72|sent|201|0|65536|UNIT_INFANTRY|4121|800|RESOURCE_NITER|50|10|40|-1721899392"
    if evidence!=[request]+[f"PairTrial: Measure72|{i}|3321.84375|45|1|-1721899392|46|1|5439494,UNIT_INFANTRY,9,16,0,0"
                           for i in range(3)]:
        raise ValueError("unverified niter debit")
    _compare(game,folder,201)


def _comparison(game: Path,folder: Path) -> dict[str,object]:
    """先按旧控制器的约束复盘正常指令，再单独核对开局购买及新增单位。"""
    _measurement(game,CONTROL.parents[1]/"local-72d/long")
    result=_audit70(game,folder,_buy72(game)["PairTrial.lua"])
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    debit=_receipt(lines)
    if (debit["x"],debit["y"],debit["moves"])!=(9,16,0):
        raise ValueError("spawn differs from measurement")
    return _track(folder,result,lines,debit)


def _track(folder: Path,result: dict[str,object],lines: list[str],debit: dict[str,int]) -> dict[str,object]:
    """从已经核验的购买回执查找同一支步兵的活动和战斗。"""
    result["purchase"]=debit
    last=min(210,200+int(result["rounds"]))
    if (result["stop"]!=["211","0","refuse","comparison_end"] or result["hands"]!=20
            or result["pending"] is not None or result["checkpoints"]!=11):
        raise ValueError("incomplete comparison")
    control,branch=_stats(CONTROL,last),_stats(folder,last)
    if control[0]!=branch[0]:
        raise ValueError("different opening")
    result["stats"]=dict(control=control,branch=branch)
    unit=str(debit["unit"])
    result["activity"]=[s.split("|")[2:] for s in lines if s.startswith("PairTrial: PAIR5|")
                        and s.split("|")[3:5]==["0","observed"] and s.split("|")[6].split(",")[0]==unit]
    fights: list[list[str]]=[]
    with (folder/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
        rows=csv.reader(stream,skipinitialspace=True)
        next(rows)
        for r in rows:
            if len(r)!=13:
                raise ValueError("wrong battle shape")
            a,b=r[4].split(":")
            if ((r[1],a,r[5])==("0",unit,"UNIT_INFANTRY")
                    or (r[2],b,r[6])==("0",unit,"UNIT_INFANTRY")):
                fights.append(r)
    result["fights"]=fights
    return result
