"""离线核对已知城市的转手、保留和原始首都。策略不读这份账本。"""
from dataclasses import dataclass, field
import re

Point=tuple[str,str]


@dataclass
class Ledger:
    locations: list[dict[str,Point]]
    origins: dict[Point,tuple[int,bool]]=field(default_factory=dict)
    capitals: list[tuple[int,int]]=field(default_factory=list)
    defenses: dict[Point,tuple[int,int]]=field(default_factory=dict)
    keep: str | None=None
    at_war: bool=False
    all_held: int | None=None

    def found(self,seat: int,site: Point,first: bool) -> None:
        if site in self.origins or any(str(int(s))!=s for s in site):
            raise ValueError("duplicate or malformed city")
        self.origins[site]=(seat,first)
        self.all_held=None

    def declare(self,seat: int,key: str) -> None:
        if (self.at_war or not re.fullmatch(r"[01],[0-9]+,[0-9]+",key)
                or key[0]!=str(1-seat) or tuple(key.split(",")[1:]) not in self.locations[1-seat].values()):
            raise ValueError("unexpected declaration")
        self.at_war=True

    def border(self,seat: int,key: str,contact: list[str]) -> None:
        unit,ox,oy,target=contact
        if (self.at_war or key!=target or not re.fullmatch(r"[01],[0-9]{1,6},[0-9]{1,6}",key)
                or key[0]!=str(1-seat) or not re.fullmatch(r"[0-9]{1,10}",unit)
                or not all(re.fullmatch(r"[0-9]{1,6}",s) for s in (ox,oy))):
            raise ValueError("invalid border declaration")
        _,x,y=key.split(",")
        if ((x,y)==(ox,oy) or abs(int(y)-int(oy))>1
                or (abs(int(x)-int(ox))>1 and min(int(x),int(ox))!=0)
                or any((x,y) in owned.values() for owned in self.locations)):
            raise ValueError("invalid border contact")
        self.at_war=True

    def preview(self,seat: int,key: str,row: list[str]) -> Point:
        if not self.at_war or any(not re.fullmatch("[0-9]{1,10}",s) for s in row):
            raise ValueError("invalid siege preview")
        _,_,_,x,y=key.split(",")
        if self.locations[1-seat].get(row[0])!=(x,y):
            raise ValueError("incorrect city target")
        hp,wall=map(int,row[1:3])
        if self.defenses.get((x,y),(hp,wall))!=(hp,wall):
            raise ValueError("stale defense preview")
        return x,y

    def effect(self,seat: int,kind: str,site: Point,row: list[str],effect: str) -> None:
        if re.fullmatch("defense,[0-9]{1,10},[0-9]{1,10}",effect):
            hp,wall=map(int,row[1:3])
            after,outer=map(int,effect.split(",")[1:])
            if after>hp or outer>wall or after+outer>=hp+wall:
                raise ValueError("unconfirmed damage")
            self.defenses[site]=(after,outer)
            return
        if kind!="assault" or not re.fullmatch(r"captured,(?:0|[1-9][0-9]{0,9}),[01],[01]",effect):
            raise ValueError("invalid capture")
        _,new,original,capital=effect.split(",")
        if new in self.locations[seat] or self.origins[site]!=(int(original),capital=="1"):
            raise ValueError("city identity mismatch")
        del self.locations[1-seat][row[0]]
        self.locations[seat][new]=site
        self.keep=",".join((new,*site))
        self.all_held=None

    def retain(self,seat: int,key: str,turn: int) -> None:
        if key!=self.keep:
            raise ValueError("incorrect retention")
        self.keep=None
        site=self.locations[seat][key.split(",")[0]]
        if self.origins[site]==(1-seat,True):
            self.capitals.append((turn,seat))
        if not self.locations[1-seat] and {v[0] for v in self.origins.values()}=={0,1}:
            self.all_held=seat
