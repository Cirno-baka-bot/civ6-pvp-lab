"""独立核对第 94 回合读档的换人时序和射击菜单。不会启动游戏。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from client.check_duo import _shot_differences
from client.combat_table import rolls
from client.field_audit import report
from client.lab_probe94 import MATCH, _compare
from client.mixed_audit import _replay
from food_probe import _fixed, _step
from saves import check_step, read_save, unpack
from state_probe import _catalog, _parse


def _foods(lines: list[str]) -> list[str]:
    return [line for line in lines if line.startswith("PlayerChange: Food55|94|0|")]


def _handoff(lines: list[str],preview: bool) -> dict[int,int]:
    """检查同一份日志中换人前后各一次采样与一次增长预测。"""
    before=_foods(lines)
    original=_foods((MATCH/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines())
    if len(before)!=5 or before!=original:
        raise ValueError("pre-turn cities changed")
    prefix="PairTrial: Lab94|city|" if preview else "PairTrial: Branch94|city|0|"
    after=[(i,line.removeprefix(prefix)) for i,line in enumerate(lines) if line.startswith(prefix)]
    close=lines.index("UnitPanel: OnPlayerChangeClose: 0, GameConfiguration.IsPaused()=true")
    if not after or not lines.index(before[-1])<close<after[0][0]:
        raise ValueError("wrong sample order")
    changes: dict[int,int]={}
    for old,(_,current) in zip(before,after,strict=True):
        f=old.split("|")
        uid,pop,food,yield_food,yield_production=current.split("|")
        stored=_fixed(f[5])
        expected=_step(int(f[4]),stored,_fixed(f[8]),_fixed(f[9]))
        if (uid!=f[3] or (int(pop),_fixed(food))!=expected
                or (yield_food,yield_production)!=(f[7],f[13])):
            raise ValueError("unexpected city tick")
        changes[int(uid)]=expected[1]-stored
    return changes


def _options(lines: list[str]) -> list[str]:
    result: list[str]=[]
    for line in lines:
        if line.startswith("PairTrial: Lab94|option|"):
            _,_,index,data=line.split("|",3)
            if index!=str(len(result)+1):
                raise ValueError("option order")
            fields=data.split("|")
            if len(fields)!=14:
                raise ValueError("unexpected option")
            delta=str(int(fields[7])-int(fields[8]))
            candidates=_shot_differences(fields[5],delta,"single",fields[6:13])
            if fields[13]!=(str(candidates[1]) if len(candidates)==2 else "-"):
                raise ValueError("wrong strength range")
            result.append(data)
    if len(result)!=5 or len(set(result))!=5:
        raise ValueError("incomplete preview")
    return result


def _verified_menu() -> list[str]:
    folder=MATCH.parents[1]/"local-61a/long"
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    if (hashlib.sha256((folder/"PairTrial.lua").read_bytes()).hexdigest()!=
            "56598c3faca788e54c48e748c610e877ef63f1d460ca4e760e6ca10bc1835773"
            or lines[-2:]!=["PairTrial: Lab94|stop|preview","PairTrial: Lab94|exit|94"]
            or any("Runtime Error:" in line or "PAIR5|" in line for line in lines)):
        raise ValueError("unexpected preview run")
    return _options(lines)


def _preview_report(game: Path) -> dict[str,object]:
    folder=MATCH.parents[1]/"local-61a/long"
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    options=_verified_menu()
    lower,upper=map(int,(options[3].split("|")[11],options[3].split("|")[13]))
    return dict(snapshot=_compare(game,folder),growth_q8=_handoff(lines,True),options=len(options),
                capped_minimum=[min(rolls(q)) for q in (lower,upper)])


def _receipts(lines: list[str],session: str,start: int=94,*,seeds: tuple[int,int] | None=None) -> dict[str,object]:
    """从指定断点独立计数，拒绝缺失、重复或跨席位的回执。"""
    from client.lab_branch94 import _stop_turn
    stop=_stop_turn(start)
    number=hands=0
    stage="session"
    pending: list[str] | None=None
    result: list[str]=[]
    actions: Counter[str]=Counter()
    draws={94:[1470971315,1382270172],117:[2066440335,1664646213],130:[1371549840,1191375486],
           142:[292649573,143067707],151:[362022477,2032604699],173:[1979342082,508347653],
           186:[951067525,434276242],201:[1449290427,1430086296],241:[465265090,2001562383]}[start]
    cities={94:(5,7),117:(6,9),130:(6,9),142:(5,8),151:(6,9),173:(8,9),186:(7,9),
            201:(6,10),241:(7,11)}[start]
    if seeds is not None:
        draws=list(seeds)
    for line in lines:
        if not line.startswith("PairTrial: "):
            continue
        fields=line.removeprefix("PairTrial: ").split("|")
        key=[str(start+hands//2),str(hands%2)]
        if fields[0]=="ECON1":
            seat=hands%2
            if len(fields)!=9 or fields[1:3]!=key or stage!="active":
                raise ValueError("out of turn draw")
            draws[seat]=draws[seat]*48271%2147483647
            if int(fields[6])!=draws[seat]:
                raise ValueError("lost production stream")
        if fields[:2]==["Branch94","resume"]:
            if stage!="begin" or hands>1 or fields[2:]!=[key[1],str(draws[hands]),str(cities[hands])]:
                raise ValueError("wrong seat memory")
            stage="resumed"
        if fields[0]!="PAIR5":
            continue
        number+=1
        if result or fields[1:4]!=[str(number),*key] or len(fields)<5:
            raise ValueError("bad event sequence")
        kind=fields[4]
        if kind=="session" and stage=="session":
            if fields[5:]!=[session,"841729","381629",str(stop-start),"0"]:
                raise ValueError("bad branch identity")
            stage="start"
        elif kind=="start" and stage=="start":
            stage="begin"
        elif kind=="begin" and stage==("resumed" if hands<2 else "begin"):
            stage="active"
        elif kind in ("terminal","cutoff","refuse"):
            if kind=="cutoff" and (hands!=2*(stop-start) or stage!="start" or pending):
                raise ValueError("premature cutoff")
            result=fields[2:]
        elif stage!="active" or kind in ("start","begin","session"):
            raise ValueError("hand outside session")
        elif kind=="sent":
            if pending or len(fields)!=8:
                raise ValueError("duplicate order")
            pending=fields[5:7]
        elif kind=="observed":
            if not pending or fields[5:]!=pending:
                raise ValueError("wrong receipt")
            actions[pending[0]]+=1
            pending=None
        elif kind=="end_requested":
            if pending:
                raise ValueError("order still pending")
            hands+=1
            stage="start"
    if not result or (hands<2 and not (start==130 and hands==1 and stage=="active"
                                      and result==["130","1","refuse","no_order"] and pending is None)):
        raise ValueError("no completed branch round or no stop")
    return dict(rounds=hands//2,hands=hands,confirmed=actions.total(),actions=dict(actions),
                stop=result,pending=pending)


def _movement(lines: list[str]) -> dict[str,object]:
    """仅统计同一单位相邻两回合首尾相反的已确认步，不认定撤退有错。"""
    events=[line.split("|")[1:] for line in lines if line.startswith("PairTrial: PAIR5|")]
    last: dict[tuple[str,int],tuple[int,int,int,int,int,str]]={}
    transitions: Counter[str]=Counter()
    routes: Counter[str]=Counter()
    for i,row in enumerate(events):
        if row[3:5]!=["observed","move"]:
            continue
        if i<2 or events[i-1][3:6]!=["sent","move",row[5]]:
            raise ValueError("unbound move")
        uid,x,y,a,b=map(int,row[5].split(","))
        turn,seat=int(row[1]),row[2]
        reason=events[i-2][3]
        kind=reason if reason in ("advance","explore","search","team") else "other"
        key=seat,uid
        prior=last.get(key)
        if prior and prior[:5]==(turn-1,a,b,x,y):
            transitions[f"{seat}:{prior[5]}>{kind}"]+=1
            routes[f"{seat}:{uid}"]+=1
        last[key]=turn,x,y,a,b,kind
    return dict(reversals=transitions.total(),transitions=dict(transitions),most=dict(routes.most_common(5)))


def _branch_report(game: Path,folder: Path) -> dict[str,object]:
    """比对已结束的续局、下一轮自动档和战斗表，保留中断原因。"""
    from client.lab_branch94 import _resume
    script=(folder/"PairTrial.lua").read_bytes()
    if script!=_resume(game)["PairTrial.lua"]:
        raise ValueError("wrong branch controller")
    session=hashlib.sha256(script.partition(b"\n")[2]).hexdigest()
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    if any(t in line for line in lines for t in ("SIMULATED_API_ONLY","Runtime Error:","SeatMemoryRejected")):
        raise ValueError("unexpected runtime or memory error")
    summary=_receipts(lines,session)
    choices=[line.split("|",3)[3] for line in lines if line.startswith("PairTrial: ShotOption59|6|")]
    if choices!=_verified_menu():
        raise ValueError("first shot menu changed")
    before=read_save(folder/"auto/AutoSave_0094.Civ6Save",93)
    paths=sorted((folder/"auto").glob("AutoSave_*.Civ6Save"))
    if len(paths)<2 or len(paths)!=int(paths[-1].stem.split("_")[-1])-93:
        raise ValueError("bad next-turn saves")
    for t,path in enumerate(paths[1:],95):
        if path.name!=f"AutoSave_{t:04d}.Civ6Save":
            raise ValueError("nonconsecutive saves")
        after=read_save(path,t-1)
        check_step(before,after,t-1)
        before=after
    units=_parse(unpack(paths[1].read_bytes())[1],_catalog(game),side=40).units
    if (1,2883592) in units or (0,2490374) in units or units[1,3538965].damage!=94:
        raise ValueError("opening exchange not seen in turn 95")
    audit=report(folder)
    menu=_replay(game,lines)
    if summary["stop"]!=["117","1","refuse","command_limit"] or len(paths)!=24 or summary["pending"]:
        raise ValueError("unexpected stop")
    if lines[-1]!="PairTrial: Lab94|exit|117":
        raise ValueError("no recorded exit")
    return dict(**summary,checkpoints=len(paths),reload=_compare(game,folder),growth_q8=_handoff(lines,False),
                movement=_movement(lines),
                combat=audit["actions"],menu=menu,precise=audit["precise"],training_eligible=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_branch_report(args.game,args.folder),indent=2))
