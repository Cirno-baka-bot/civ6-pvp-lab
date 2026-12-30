"""独立的边境争夺实验。棋盘、经济和战斗均使用本实验的原创规则。"""

from dataclasses import dataclass, field
from functools import lru_cache
from random import Random
from typing import Callable

W, H = 15, 9
CELLS = tuple(range(W*H))
LIMIT = 90
SUPPLY = 12
RESERVE = 22
type Vector = tuple[float, ...]
type Log = Callable[["Match", int, list[str]], None]


def _distance(a: int, b: int) -> int:
    dy = a//W - b//W
    dx = a%W - b%W - a//W//2 + b//W//2
    return max(abs(dx), abs(dy), abs(dx+dy))


DIST = tuple(tuple(_distance(a,b) for b in CELLS) for a in CELLS)
NEAR = tuple(tuple(j for j in CELLS if DIST[i][j] == 1) for i in CELLS)
SIGHT = tuple(frozenset(j for j in CELLS if DIST[i][j] <= 2) for i in CELLS)
FAR = tuple(frozenset(j for j in CELLS if DIST[i][j] <= 3) for i in CELLS)
# 支出、射程、攻击、生命
TROOPS = {"开拓者": (14,0,0,35), "盾卫": (9,1,21,82), "弓手": (13,2,19,54),
          "骑兵": (16,1,30,72)}
WORKS = {"农场": 6, "矿井": 9, "书院": 12, "军营": 13}
COST = {**WORKS, **{k:v[0] for k,v in TROOPS.items()}}
TECH = ("弓术", "驯马", "精炼")
CIVIC = ("屯田", "工匠行会", "军医")
KEYS = tuple(COST)+TECH+CIVIC
WIDTH = len(KEYS)*4+18


@dataclass
class Unit:
    uid: int
    side: int
    kind: str
    at: int
    hp: int
    back: int = -1


@dataclass
class Town:
    uid: int
    side: int
    at: int
    hp: int = 110
    pop: int = 1
    food: int = 0
    item: str = ""
    progress: int = 0
    works: dict[str, int] = field(default_factory=dict)


@dataclass
class Realm:
    tech: list[str] = field(default_factory=list)
    civic: list[str] = field(default_factory=list)
    study: str = ""
    law: str = ""
    science: int = 0
    culture: int = 0
    recruits: int = RESERVE
    seen: set[int] = field(default_factory=set)
    memory: set[int] = field(default_factory=set)
    frontier: set[int] = field(default_factory=lambda: set(CELLS))


@dataclass(frozen=True)
class Map:
    land: tuple[int, ...]
    starts: tuple[int, int]


@lru_cache(maxsize=384)
def terrain(seed: int) -> Map:
    rng = Random(seed)
    land = tuple(rng.choices((0,1,2,3), (4,3,2,2), k=len(CELLS)))
    # 0 草地、1 原野、2 林地、3 丘陵
    return Map(land, (rng.randrange(2,H-2)*W+1, rng.randrange(2,H-2)*W+W-2))


class Match:
    def __init__(self, seed: int, players: tuple[Vector,Vector], log: Log | None = None) -> None:
        if any(len(v)!=WIDTH for v in players):
            raise ValueError("策略长度不符")
        self.board = terrain(seed)
        self.players = players
        self.rng = Random(seed+90000000)
        self.realms = (Realm(), Realm())
        self.units: dict[int, Unit] = {}
        self.towns: dict[int, Town] = {}
        self.serial = 0
        self.log = log
        self.events: list[str] = []
        self.hits: list[tuple[int,int,int,bool]]=[]
        self.turn = 0
        self.winner = -1
        for s,j in enumerate(self.board.starts):
            self.spawn(s, "开拓者", j)

    def spawn(self, s: int, kind: str, j: int) -> None:
        if j in self.units:
            raise ValueError("单位重叠")
        self.serial += 1
        self.units[j] = Unit(self.serial,s,kind,j,TROOPS[kind][3])

    def visible(self, s: int) -> set[int]:
        tiles: set[int] = set()
        for u in self.units.values():
            if u.side == s:
                tiles.update(FAR[u.at] if u.kind=="开拓者" else SIGHT[u.at])
        for c in self.towns.values():
            if c.side == s:
                tiles.update(FAR[c.at])
        return tiles

    def observe(self, s: int) -> tuple[list[int], list[int]]:
        r = self.realms[s]
        sight = self.visible(s)
        r.seen.update(sight)
        r.frontier.difference_update(sight)
        r.memory.difference_update(sight)
        r.memory.update(j for j,c in self.towns.items() if j in sight and c.side!=s)
        foes = [j for j,u in self.units.items() if u.side!=s and j in sight]
        return foes, sorted(r.memory)

    def pick(self, s: int, choices: list[str], counts: dict[str,int], threat: bool) -> str:
        w = self.players[s]
        def score(k: str) -> float:
            a = KEYS.index(k)*4
            return (w[a]+w[a+1]*counts.get(k,0)+w[a+2]*threat+
                    w[a+3]*min(1,self.turn/35)+self.rng.uniform(-.12,.12))
        return max(choices,key=score)

    def found(self, u: Unit) -> None:
        s = u.side
        sites = [j for j in (u.at,*NEAR[u.at]) if (j==u.at or j not in self.units)
                 and all(DIST[j][p]>=3 for p in self.towns if p in FAR[u.at])]
        if sites:
            w = self.players[s][-18:]
            homes = [p for p,c in self.towns.items() if c.side==s]
            def rank(j: int) -> float:
                return (w[0]*sum(self.board.land[v]==0 for v in NEAR[j])+
                        w[1]*sum(self.board.land[v]==3 for v in NEAR[j])+
                        w[2]*min((DIST[j][p] for p in homes),default=0)+
                        w[3]*(self.board.land[j]==2)+self.rng.uniform(-.1,.1))
            loc = max(sites,key=rank)
            del self.units[u.at]
            self.serial += 1
            self.towns[loc] = Town(self.serial,s,loc)
            if self.log:
                self.events.append(f"开拓者在 {coord(loc)} 建立 {town_name(loc)}")
        else:
            self.act(u)

    def plan(self, s: int) -> None:
        towns = [c for c in self.towns.values() if c.side==s]
        if not towns:
            return
        r = self.realms[s]
        foes,_ = self.observe(s)
        threat = bool(foes)
        counts = {k:0 for k in COST}
        for unit in self.units.values():
            if unit.side==s:
                counts[unit.kind]+=1
        for c in towns:
            if c.item:
                counts[c.item]+=1
        counts["开拓者"] += len(towns)-1
        deployed = sum(u.side==s for u in self.units.values())
        r.science += sum(1+c.pop//3+2*("书院" in c.works) for c in towns)
        r.culture += 1+sum(c.pop//3 for c in towns)
        for choices,active,points,done in ((TECH,"study","science",r.tech),(CIVIC,"law","culture",r.civic)):
            if len(done)==len(choices):
                continue
            item = getattr(r,active) or self.pick(s,[k for k in choices if k not in done],counts,threat)
            need = 10+10*len(done)
            if getattr(r,points)>=need:
                setattr(r,points,getattr(r,points)-need)
                done.append(item)
                if self.log:
                    self.events.append("完成 · "+item)
                item = ""
            setattr(r,active,item)
        for c in towns:
            j = c.at
            c.food += 1+("农场" in c.works)+("屯田" in r.civic)+(self.board.land[j]==0)
            if c.food>=5+c.pop*3:
                c.food -= 5+c.pop*3
                c.pop += 1
            used = set(c.works.values())
            free = [v for v in NEAR[j] if v not in used and v not in self.towns and
                    all(v not in other.works.values() for other in self.towns.values() if other.at in SIGHT[j])]
            if not c.item:
                legal: list[str] = []
                if deployed<SUPPLY and r.recruits:
                    legal.append("盾卫")
                    if "弓术" in r.tech:
                        legal.append("弓手")
                    if "驯马" in r.tech:
                        legal.append("骑兵")
                if free:
                    legal.extend(k for k in WORKS if k not in c.works)
                if deployed<SUPPLY and r.recruits and counts["开拓者"]<2:
                    legal.append("开拓者")
                if not legal:
                    continue
                c.item = self.pick(s,legal,counts,threat)
                counts[c.item]+=1
            k = c.item
            if k in TROOPS and (deployed>=SUPPLY or not r.recruits):
                c.item=""
                continue
            c.progress += 2+(self.board.land[j]==3)+min(2,c.pop//3)+("矿井" in c.works)+("工匠行会" in r.civic)
            if c.progress<COST[k]:
                continue
            if k in WORKS:
                if not free:
                    c.item=""
                    continue
                c.works[k]=self.rng.choice(free)
            else:
                slots=[a for a in (j,*NEAR[j]) if a not in self.units and
                       (a not in self.towns or self.towns[a].side==s)]
                if not slots:
                    continue
                self.spawn(s,k,slots[0])
                deployed+=1
                r.recruits-=1
            if self.log:
                self.events.append(town_name(j)+" 完成 "+k)
            c.progress-=COST[k]
            c.item=""

    def capture(self, s: int, city: Town) -> None:
        city.side=s
        city.hp=60
        city.progress=0
        city.item=""
        self.realms[s].memory.discard(city.at)
        self.realms[1-s].memory.add(city.at)
        if self.log:
            self.events.append("攻占 "+town_name(city.at)+" "+coord(city.at))
        if all(c.side==s for c in self.towns.values()):
            self.winner=s

    def act(self, u: Unit) -> None:
        s,j=u.side,u.at
        foes,cities=self.observe(s)
        r=self.realms[s]
        w=self.players[s][-14:]
        homes=[c.at for c in self.towns.values() if c.side==s]
        reach,attack,life=TROOPS[u.kind][1:]
        actions: list[tuple[float,str,int]]=[]
        home=min((DIST[j][v] for v in homes),default=0)
        enemy=min((DIST[j][v] for v in foes),default=0)
        goal=min((DIST[j][v] for v in cities),default=0)
        for v in (j,*NEAR[j]):
            if v!=j and (v in self.units or (v in self.towns and self.towns[v].side!=s)):
                continue
            distance=DIST[v]
            own=min((distance[p] for p in homes),default=0)
            score=(w[0]*(v==j)+w[1]*(v==u.back)+w[2]*(self.board.land[v]==3)+
                   w[3]*len(SIGHT[v]&r.frontier)/4+
                   w[4]*(own-home)+w[5]*(self.board.land[v]==2)+
                   w[6]*(min((distance[p] for p in foes),default=0)-enemy)+
                   w[7]*(min((distance[p] for p in cities),default=0)-goal)+
                   w[8]*(v==j)*(1-u.hp/life))
            actions.append((score+self.rng.uniform(-.35,.35),"move",v))
        if attack:
            for k in foes:
                if DIST[j][k]<=reach:
                    victim=self.units[k]
                    score=w[9]+w[10]*(victim.hp<=attack)+w[11]*victim.hp/80
                    actions.append((score+self.rng.uniform(-.2,.2),"unit",k))
            for k in cities:
                if DIST[j][k]<=reach:
                    score=w[12]+w[13]*(self.towns[k].hp<=attack)
                    actions.append((score+self.rng.uniform(-.2,.2),"town",k))
        _,kind,k=max(actions)
        if kind=="move":
            if k==j:
                u.hp=min(life,u.hp+7+("军医" in r.civic)*5)
                return
            del self.units[j]
            self.units[k]=u
            u.back,u.at=j,k
            if self.log:
                self.events.append(f"{u.kind} {coord(j)} → {coord(k)}")
            return
        power=attack+4*("精炼" in r.tech)+self.rng.randint(-4,4)
        if any("军营" in self.towns[v].works for v in homes):
            power+=3
        if kind=="unit":
            victim=self.units[k]
            loss=min(victim.hp,power-3*(self.board.land[k]==2))
            victim.hp-=loss
            if self.log:
                self.events.append(f"{u.kind} {coord(j)} 攻击 {victim.kind} {coord(k)} −{loss}"+(" 击杀" if not victim.hp else ""))
            if not victim.hp:
                del self.units[k]
        else:
            town=self.towns[k]
            loss=min(town.hp,power)
            town.hp-=loss
            if self.log:
                self.events.append(f"{u.kind} {coord(j)} 攻击 {town_name(k)} −{loss}")
            if town.hp<=0:
                if k in self.units and self.units[k].side!=s:
                    del self.units[k]
                    if self.log:
                        self.events.append("城内守军撤出战场")
                self.capture(s,town)
        if self.log:
            self.hits.append((j,k,loss,kind=="town"))

    def play(self) -> int:
        if self.log:
            self.log(self,-1,[])
        for turn in range(1,LIMIT+1):
            self.turn=turn
            for s in (0,1):
                self.events=[]
                self.hits=[]
                ready=[u for u in self.units.values() if u.side==s]
                self.plan(s)
                for u in ready:
                    if u.kind=="开拓者":
                        self.found(u)
                    else:
                        self.act(u)
                    if self.winner!=-1:
                        break
                self.observe(s)
                if self.log:
                    self.log(self,s,self.events)
                if self.winner!=-1:
                    return self.winner
        return -1


def town_name(j: int) -> str:
    return "松岚星川鹿岬霜岭沙岩云泉橡海月"[j%W]+"港谷城原台关堡湾丘"[j//W]


def coord(j: int) -> str:
    return f"({j%W},{j//W})"
