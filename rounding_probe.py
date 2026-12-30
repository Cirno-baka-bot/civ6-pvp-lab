"""从已有实机近战记录的血量和面板战力独立重算预览。"""
import json
from pathlib import Path

from client.combat_table import rolls
from code_probe import Q,wound_q8

ROOT=Path(__file__).resolve().parent


def _delta(a: int,b: int,ap: int,bp: int,precise: bool) -> int:
    if min(ap,bp)<=0 or not 1<=a<=100 or not 1<=b<=100:
        raise ValueError("unsupported melee input")

    def strength(hp: int,power: int) -> int:
        penalty=wound_q8(hp) if precise else 0
        # A displayed total rounds half up, so the corresponding penalty rounds half down.
        return (power+(penalty+127)//Q)*Q-penalty

    return strength(a,ap)-strength(b,bp)


def _adjust(a: int,b: int,taken: int,dealt: int) -> tuple[int,int]:
    if taken>=a and dealt>=b:
        if taken-a<=dealt-b:
            taken=a-1
        else:
            dealt=b-1
    return taken,dealt


def preview(a: int,b: int,ap: int,bp: int,*,precise: bool) -> tuple[int,int]:
    """返回攻守预览承伤。双方都将阵亡时只修正幸存者的伤害。"""
    diff=_delta(a,b,ap,bp,precise)
    return _adjust(a,b,rolls(-diff)[6],rolls(diff)[6])


def inspect(lines: list[str]) -> dict[str,int]:
    """只读实机的原始输入与伤害，忽略旧计算值、校验标签及是否执行。"""
    counts=dict(rows=0,integer=0,precise=0,only_integer=0,only_precise=0,neither=0)
    for line in lines:
        if not line.startswith("PairTrial: MeleeCheck|"):
            continue
        fields=line.split("|")
        if len(fields)!=15:
            raise ValueError("unknown MeleeCheck format")
        a,b,ap,bp=map(int,fields[5:9])
        actual=tuple(map(int,fields[10:12]))
        first=preview(a,b,ap,bp,precise=False)==actual
        second=preview(a,b,ap,bp,precise=True)==actual
        counts["rows"]+=1
        counts["integer"]+=first
        counts["precise"]+=second
        counts["only_integer"]+=first and not second
        counts["only_precise"]+=second and not first
        counts["neither"]+=not (first or second)
    if not counts["rows"]:
        raise ValueError("missing melee observations")
    return counts


def audit(version: int) -> dict[str,int]:
    path=ROOT/f"runs/local-{version}a/long/Lua.log"
    return inspect(path.read_text(encoding="utf8",errors="replace").splitlines())


if __name__=="__main__":
    print(json.dumps({v:audit(v) for v in (50,51)},indent=2))
