"""仅从核实终局的零权重双席试验做一次策略梯度更新。"""
import argparse
from dataclasses import asdict,dataclass
import hashlib
import json
import math
from pathlib import Path
import zipfile

from client.check_duo import inspect_long
from client.field_audit import report as field_report
from client.live_summary import _verify_generation,_verify_modding,_verify_save

ROOT=Path(__file__).resolve().parents[1]
ARCHIVE_SHA="42e5f2cf00af866fac75f30a2f01c17f12a53c89e49e4fadec74b953413b3b83"
_DUEL_54="043df00bb35e83bf436205dea4872192b9ffe268e740dc746ee54628e7ff6a0c"
_DUEL_55="c189742d4561c552f225133e8d39b9002be967610a50b7a091e71d8a8677af2c"
_DUEL_57="028703837d3cc282eb3190ba62fa0ec5290537e04c5d6d83c4da242de3e03f09"
_DUEL_58="67795b5c922a5d6eed20b7c45ba0e4056acea44a47bd0ff36d130fd59c057a63"
_DUEL_59="ce1f400195e985a70ca5cca9515fddc4415ca75978895dd3d658b1e21d9cbbe6"
_REQUIRE_CAPTURE=(_DUEL_54,_DUEL_55,_DUEL_57,_DUEL_58,_DUEL_59)


@dataclass(frozen=True)
class Decision:
    turn: int
    seat: int
    cities: int
    army: int
    prices: tuple[int,...]
    selected: int
    key: str


def _parse(fields: list[str],streams: list[int]) -> Decision:
    if len(fields)!=9:
        raise ValueError("invalid ECON1")
    _,turn,seat,cities,army,raw,draw,picked,key=fields
    row=Decision(int(turn),int(seat),int(cities),int(army),tuple(map(int,raw.split(","))),int(picked)-1,key)
    choices=[i for i,x in enumerate(row.prices) if x>0]
    if (not choices or len(row.prices)!=5 or min(row.prices)<0 or row.seat not in (0,1)
            or row.turn<1 or row.army<0 or row.cities<1):
        raise ValueError("invalid production state")
    seed=streams[row.seat]*48271%2147483647
    if seed!=int(draw) or row.selected!=choices[seed*len(choices)//2147483647]:
        raise ValueError("production draw mismatch")
    streams[row.seat]=seed
    item=key.split(",")
    if len(item)<2 or not item[0].isdecimal():
        raise ValueError("invalid item")
    name=item[1]
    if not (name.startswith("UNIT_") and name not in ("UNIT_BUILDER","UNIT_SETTLER"),
            name=="UNIT_BUILDER",name=="UNIT_SETTLER",name.startswith("DISTRICT_"),
            name.startswith("BUILDING_"))[row.selected]:
        raise ValueError("wrong production category")
    return row


def decisions(lines: list[str]) -> list[Decision]:
    """逐个核对宣战后的抽样、订单和客户端队首回执。"""
    streams=[381630,381630+104729]
    rows: list[Decision]=[]
    declared=False
    pending: Decision | None=None
    sent=False
    for line in lines:
        if line.startswith("PairTrial: ECON1|"):
            if not declared or pending is not None:
                raise ValueError("out of order draw")
            pending=_parse(line.removeprefix("PairTrial: ").split("|"),streams)
        elif line.startswith("PairTrial: PAIR5|"):
            r=line.split("PAIR5|")[1].split("|")
            if r[3:5]==["observed","declare"]:
                if declared:
                    raise ValueError("repeated war")
                declared=True
            if not declared or r[3] not in ("sent","observed") or r[4] not in ("build","district"):
                continue
            if pending is None or r[3]!=("observed" if sent else "sent"):
                raise ValueError("missing production sample or receipt")
            kind="district" if pending.selected==3 else "build"
            if r[1:6]!=[str(pending.turn),str(pending.seat),r[3],kind,pending.key]:
                raise ValueError("order or confirmation mismatch")
            if sent:
                rows.append(pending)
                pending=None
            sent=not sent
    if pending is not None or {r.seat for r in rows}!={0,1}:
        raise ValueError("incomplete economic trajectory")
    return rows


def update(rows: list[Decision],winner: int) -> list[list[float]]:
    """对同一局两席的零初始化 softmax 采样求胜负梯度，按全局决策数归一化。"""
    if winner not in (0,1) or {r.seat for r in rows}!={0,1}:
        raise ValueError("missing duel result")
    weights=[[0.0]*4 for _ in range(5)]
    for r in rows:
        sign=1 if winner==r.seat else -1
        count=sum(x>0 for x in r.prices)
        for i,turns in enumerate(r.prices):
            if turns:
                features=(1.0,r.cities/(r.cities+1),r.army/(r.army+r.cities),turns/(turns+1))
                scale=sign*(int(i==r.selected)-1/count)/math.sqrt(len(rows))
                for j,x in enumerate(features):
                    weights[i][j]+=scale*x
    return weights


def _verified(folder: Path,archive: Path) -> list[str]:
    if hashlib.sha256(archive.read_bytes()).hexdigest() not in (ARCHIVE_SHA,*_REQUIRE_CAPTURE):
        raise ValueError("unknown sampling policy")
    with zipfile.ZipFile(archive) as z:
        if z.read("PairTrial/PairTrial.lua")!=(folder/"PairTrial.lua").read_bytes():
            raise ValueError("controller mismatch")
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    if any("SIMULATED_API_ONLY" in s for s in lines):
        raise ValueError("fixture")
    if [s.split("DUEL1|")[1] for s in lines if "DUEL1|" in s]!=["setup","host","launch"]:
        raise ValueError("unexpected launch")
    _verify_modding((folder/"Modding.log").read_text(encoding="utf8",errors="replace"))
    _verify_generation(lines)
    events=[s.split("PAIR5|")[1].split("|") for s in lines if s.startswith("PairTrial: PAIR5|")]
    if not events or not 1<=int(events[-1][1])<=150:
        raise ValueError("missing trial turns")
    saved: set[str]=set()
    for turn in range(1,int(events[-1][1])+1):
        data=(folder/"auto"/f"AutoSave_{turn:04d}.Civ6Save").read_bytes()
        _verify_save(data,True)
        saved.add(hashlib.sha256(data).hexdigest())
    if len(saved)!=int(events[-1][1]):
        raise ValueError("repeated save")
    return lines


def _confirm_capture(folder: Path,lines: list[str],winner: int) -> None:
    """核对两边首都、末击目标及守方扣血。仅支持最后一击直接触发征服的样本。"""
    prefix="PairTrial: PAIR5|"
    rows=[s.removeprefix(prefix).split("|") for s in lines if s.startswith(prefix)]
    end="EndGameMenu: Showing EndGame Menu"
    if winner not in (0,1) or len(rows)<3 or lines.count(end)!=1:
        raise ValueError("missing endgame screen")
    preview,order,terminal=rows[-3:]
    who=str(winner)
    t=terminal[1]
    if (terminal[2:]!=[who,"terminal",who,"VICTORY_CONQUEST","assault"]
            or lines.index(prefix+"|".join(terminal))>=lines.index(end)
            or order[1:5]!=[t,who,"sent","assault"] or preview[1:4]!=[t,who,"siege"]):
        raise ValueError("no direct conquest")
    cities: dict[str,list[str]]={}
    for r in rows:
        if r[3:5]==["observed","found"]:
            if r[2] in cities or r[1]!="1":
                raise ValueError("unexpected capital")
            cities[r[2]]=r[5].split(",")
    actor,_,_,x,y=order[5].split(",")
    if set(cities)!={"0","1"} or cities[str(1-winner)]!=[preview[4],x,y,x,y]:
        raise ValueError("not the original capital")
    field=field_report(folder)
    hits=field["counterattacks"]
    if not isinstance(hits,list) or not hits or field["interrupted"] is not None:
        raise ValueError("missing final attack")
    last=hits[-1]
    # field_report matches the city's district ID to the actual attack, not the city ID.
    if (field["actions"].get("ending_assault")!=1 or last["actor"].split(":")[0]!=actor or last["turn"]!=int(t)
            or last["dealt"]<int(preview[5]) or int(preview[6])!=0):
        raise ValueError("unconfirmed capital damage")


def _fit(folder: Path,archive: Path) -> dict[str,object]:
    lines=_verified(folder,archive)
    audit=inspect_long(lines,archive)
    if audit.winning_seat not in (0,1) or audit.victory!="VICTORY_CONQUEST":
        raise ValueError("no confirmed conquest")
    source=hashlib.sha256(archive.read_bytes()).hexdigest()
    if source in _REQUIRE_CAPTURE:
        _confirm_capture(folder,lines,audit.winning_seat)
    elif source!=ARCHIVE_SHA or "EndGameMenu: Showing EndGame Menu" not in lines:
        raise ValueError("missing endgame screen or changed archive")
    rows=decisions(lines)
    return {"policy":"ECON1","source":source,
            "log_sha256":hashlib.sha256((folder/"Lua.log").read_bytes()).hexdigest(),
            "winner":audit.winning_seat,"victory":audit.victory,"evaluated":False,
            "weights":update(rows,audit.winning_seat),"samples":[asdict(r) for r in rows]}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    report=_fit(ROOT/"runs/local-51a/long",ROOT/"runs/PairDuel-51.zip")
    with args.output.open("x",encoding="utf8") as stream:
        json.dump(report,stream,indent=2,allow_nan=False)
