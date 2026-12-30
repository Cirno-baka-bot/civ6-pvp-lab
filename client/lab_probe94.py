"""只在本机内存生成第 94 回合的热座预览。无安装、退出或指令功能。"""
import argparse
import hashlib
import json
from pathlib import Path

from client.check_duo import _shot_differences
from client.combat_table import rolls
from client.first_trial import V58_HEADER, _reference
from client.local_panels import local_panels
from client.live_summary import _verify_modding, _verify_save
from food_probe import _City, _fixed, _history, _observe, _step, _stock
from saves import read_save, unpack
from seat_archive import _audit, _collect
from state_probe import _catalog, _groups, _objects, _parse

CLIENT=Path(__file__).resolve().parent
MATCH=CLIENT.parent/"runs/local-57a/long"
SOURCE=MATCH/"auto/AutoSave_0094.Civ6Save"
SAVE_SHA="9ca746fecf03d9f13ef04a4d845bab952ca4a2e2c229b3f1cf69427b523e8abc"


def _stocks(data: bytes, catalog: dict[int,str],count: int=12) -> dict[tuple[int,int],int]:
    """仅供复验两位玩家的城内存粮。"""
    starts,ends=_groups(data,15),_groups(data,8)
    stocks: dict[tuple[int,int],int]={}
    for seat in (0,1):
        start=starts[seat]
        stop=next(g for g in ends if g>start)
        objects=list(_objects(data,start,stop,51,catalog,40))
        bounds=[p-12 for _,p in objects[1:]]+[stop]
        for (uid,p),end in zip(objects,bounds,strict=True):
            stocks[seat,uid]=_stock(data[p:end])
    if len(stocks)!=count:
        raise ValueError("city coverage")
    return stocks


def _compare(game: Path, folder: Path,start: int=94) -> dict[str,int]:
    """比对重新结算生成的回合初档。完整地图只供赛后校验。"""
    if start==241:
        from client.lab_branch241 import SOURCE as source, SAVE_SHA as expected
        count=18
    elif start==201:
        from client.lab_branch201 import SOURCE as source, SAVE_SHA as expected
        count=16
    elif start==186:
        from client.lab_branch186 import SOURCE as source, SAVE_SHA as expected
        count=16
    elif start==173:
        from client.lab_branch173 import SOURCE as source, SAVE_SHA as expected
        count=17
    elif start==151:
        from client.lab_branch66 import SOURCE as source, SAVE_SHA as expected
        count=15
    elif start==142:
        from client.lab_branch65 import SOURCE as source, SAVE_SHA as expected
        count=13
    elif start==130:
        from client.lab_branch130 import SOURCE as source, SAVE_SHA as expected
        count=15
    elif start==117:
        from client.lab_branch117 import SOURCE as source, SAVE_SHA as expected
        count=15
    elif start==94:
        source,expected,count=SOURCE,SAVE_SHA,12
    else:
        raise ValueError("unknown reference")
    return _compare_copy(game,folder,start,source,expected,count)


def _compare_copy(game: Path,folder: Path,start: int,source: Path,expected: str,count: int) -> dict[str,int]:
    _verify_modding((folder/"Modding.log").read_text(encoding="utf8",errors="replace"))
    copy=folder/"auto"/source.name
    original,loaded=source.read_bytes(),copy.read_bytes()
    if hashlib.sha256(original).hexdigest()!=expected:
        raise ValueError("wrong reference")
    _verify_save(loaded,True)
    if read_save(source,start-1)!=read_save(copy,start-1):
        raise ValueError("changed history")
    catalog=_catalog(game)
    a,b=unpack(original)[1],unpack(loaded)[1]
    state=_parse(a,catalog,side=40)
    if state!=_parse(b,catalog,side=40):
        raise ValueError("changed parsed state")
    stocks=_stocks(a,catalog,count)
    if stocks!=_stocks(b,catalog,count):
        raise ValueError("changed stored food")
    return dict(tiles=len(state.tiles),cities=len(state.cities),districts=len(state.districts),
                units=len(state.units),vision=len(state.vision),stocks=len(stocks),
                byte_differences=sum(x!=y for x,y in zip(a,b))+abs(len(a)-len(b)))


def _probe(game: Path) -> dict[str,bytes]:
    """生成只载入固定副本、只读取先手本席记忆的本地文件。"""
    audit=_audit(game,MATCH,94)
    if (audit!=json.loads((MATCH/"seats.json").read_text(encoding="utf8"))
            or hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SAVE_SHA):
        raise ValueError("checkpoint changed")
    session=str(audit["session"])
    lines=(MATCH/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    hand=_collect(lines,session,93)[-2]
    if (hand.turn,hand.seat,hand.sequence)!=(93,0,10359) or hashlib.sha256(
            "\n".join(hand.pages).encode()).hexdigest()!="6f7a20439a8fbd8ef77be2259467e64bd9eae574f9603104a5361dbff5d4f337":
        raise ValueError("unexpected seat memory")
    files=local_panels(game)
    def read(name: str) -> bytes:
        return (CLIENT/name).read_bytes()
    for panel,old,new in (("HostGame.lua","duel_host.lua","lab_load94.lua"),
                           ("StagingRoom.lua","duel_room.lua","lab_room94.lua")):
        if not files[panel].endswith(read(old)):
            raise ValueError("unexpected front end")
        files[panel]=files[panel].removesuffix(read(old))+read(new)
    change=files["PlayerChange.lua"]
    marker=b"if lastSeat==seat and lastTurn==turn then return end"
    flag=b"GameConfiguration.IsSavedGame()~=false"
    if change.count(marker)!=1 or change.count(flag)!=1:
        raise ValueError("unexpected seat panel")
    files["PlayerChange.lua"]=change.replace(marker,marker+b"\n        if seat~=0 or turn~=94 then return end").replace(
        flag,b"GameConfiguration.IsSavedGame()~=true")
    archived=_reference(V58_HEADER)["PairTrial/PairTrial.lua"]
    prefix,marker,rest=archived.partition(b"-- Both isolated trials share")
    if not marker or b"local volley=" not in prefix or b"RequestOperation" in prefix:
        raise ValueError("unexpected shot selector")
    chunks: list[bytes]=[prefix]
    for name,source in (("duel","duel_rules.lua"),("_,sampleResources","resource_view.lua"),
                        ("capture","seat_memory.lua"),("decode","read_memory.lua")):
        code=read(source)
        if name!="decode" and code not in rest:
            raise ValueError("changed "+source)
        chunks.extend([b"local "+name.encode()+b"=(function()",code,b"end)()"])
    pages=",".join(json.dumps(page) for page in hand.pages)
    chunks.append(f'local function restore94() return decode({{{pages}}},"{session}",93,0,10359,capture) end'.encode())
    chunks.append(read("lab_probe94.lua"))
    files["PairTrial.lua"]=b"\n".join(chunks)
    return files


def _growth(cities: dict[int,_City],rows: list[list[str]]) -> dict[int,int]:
    """用交接时的粮食和增长系数预测关闭换人面板时的存粮。"""
    gains: dict[int,int]={}
    for row in rows:
        uid,pop,stock,food,hammers=row
        key=int(uid)
        if key not in cities or key in gains:
            raise ValueError("unrecognized or repeated city")
        before=cities[key]
        expected=_step(before.pop,before.stored,before.net,before.modifier)
        if (int(pop),_fixed(stock))!=expected or (_fixed(food),_fixed(hammers))!=(before.food,before.production):
            raise ValueError("unexpected growth or yields")
        gains[key]=expected[1]-before.stored
    if gains.keys()!=cities.keys() or len(gains)!=5:
        raise ValueError("missing cities")
    return gains


def _review(game: Path) -> dict[str,object]:
    """只复验已归档的本机两次载入，退出错误也保留在结果中。"""
    first,second=(MATCH.parents[1]/f"local-60{version}/long" for version in ("a","b"))
    results=[_compare(game,folder) for folder in (first,second)]
    digest=hashlib.sha256((second/"PairTrial.lua").read_bytes()).hexdigest()
    if digest!="5cf3562856a55ac1390a569b1dc4e5f1ab753a4f5afbace2d6a1fc8020bc6514":
        raise ValueError("unrecognized live experiment")
    source=(MATCH/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    live=(second/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    history=_history(game,MATCH)
    # No second hand at 94. The seven Babylon observations were never made.
    observed=_observe(source,{k:v for k,v in history.items() if k[:2]!=(93,1)})
    cities={key[2]:city for key,city in observed.items() if key[:2]==(93,0)}
    events=[line.split("|")[1:] for line in live if line.startswith("PairTrial: Lab94|")]
    if ([e[0] for e in events]!=["context","phase","phase"]+["city"]*5+["study","preview","stop"]
            or events[0][1:]!=["true"] or events[-1][1:]!=["preview"]
            or [e[1:4] for e in events[1:3]]!=[[t,"0","-109025925"] for t in ("93","94")]):
        raise ValueError("wrong handoff")
    gains=_growth(cities,[row[1:] for row in events[3:8]])
    study=events[-3][1:]
    draws=[line.split("|")[6] for line in source if line.startswith("PairTrial: ECON1|") and line.split("|")[2]=="0"]
    if study!=["TECH_GUNPOWDER","CIVIC_HUMANISM",draws[-1]]:
        raise ValueError("research or production draw")
    def report(lines: list[str]) -> list[str]:
        return [line for line in lines if line.startswith("PairTrial: Resource56|94|0|")]
    if len(report(source))!=1 or report(live)!=report(source):
        raise ValueError("resource panel changed")
    unit,target,hp,*details=events[-2][1:]
    if ((unit,target,hp)!=("2490374","2883592","25")
            or details[7:]!=["-","single","1","2490374,15,17,14,18"]):
        raise ValueError("unexpected selection")
    q,=_shot_differences(hp,str(int(details[1])-int(details[2])),"single",details[:7])
    if min(rolls(q))<int(hp):
        raise ValueError("not a guaranteed kill")
    errors=[i for i,line in enumerate(live) if line.startswith("Runtime Error:")]
    if len(errors)!=1 or errors[0]<=live.index("PairTrial: Lab94|stop|preview") or "PairTrial.lua:1828:" not in live[errors[0]]:
        raise ValueError("unexpected error history")
    return dict(reloads=results,original_observations=len(observed),food_gain_q8=gains,
                research=study[:2],production_draw=int(study[2]),resource_match=True,
                shot=dict(unit=int(unit),target=int(target),hp=int(hp),min_damage=min(rolls(q)),
                          max_damage=max(rolls(q)),issued=False),exit_helper_failed=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_review(parser.parse_args().game),indent=2))
