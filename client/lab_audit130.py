"""核对两份同回合实验，保留招募后的中断，不将部分回合当作胜负。"""
import argparse
import hashlib
import json
from pathlib import Path

from client.lab_audit117 import _audit_branch
from client.lab_branch130 import PREVIOUS, _resume130


def _evidence(lines: list[str],second: bool) -> dict[str,object]:
    receipts=[line.split("|",5)[5] for line in lines if line.startswith("PairTrial: PAIR5|")
              and "|130|1|observed|" in line]
    steps=["move|3932187,27,22,27,23","move|5898273,26,21,27,22",
           "skip|6619186,26,21,26,21","recruit|GREAT_PERSON_INDIVIDUAL_ZHOU_DAGUAN"]
    stop="6750260|UNIT_GREAT_MERCHANT"
    if second:
        steps.insert(1,"move|4456456,26,20,26,19")
        steps.extend(["move|6750260,26,21,26,20","recruit|GREAT_PERSON_INDIVIDUAL_ANA_NZINGA"])
        stop="6815797|UNIT_GREAT_GENERAL"
    if [r for r in receipts if r in steps]!=steps:
        raise ValueError("missing or reordered movement or recruitment")
    if lines[-3]!=f"PairTrial: NoOrder|130|1|{stop}|26|21|4|nil":
        raise ValueError("wrong final civilian")
    traces=[s for s in lines if s.startswith("PairTrial: CityTrace|130|1|5963804|")]
    if traces!=[f"PairTrial: CityTrace|130|1|5963804|532|531|{hp}|0|6|1|0|false|true"
                for hp in (43,24,1,0)]:
        raise ValueError("unexpected courser observations")
    return dict(confirmed_steps=steps,blocked=stop,city_health=[43,24,1,0],listed=False,permitted=True)


def _audit130(game: Path,second: bool) -> dict[str,object]:
    folder=PREVIOUS.parents[1]/("local-63b/long" if second else "local-63a/long")
    script=(folder/"PairTrial.lua").read_bytes()
    expected=("578f47601c4a4f2c86dac663322309c29fcf561484c29fdd7ebcd299d135bb51" if second else
              "3a35fa01e26c7406aa8fd8276115c0ebf25c081fb73b3bbf4bff312349913d62")
    if hashlib.sha256(script).hexdigest()!=expected or (second and script!=_resume130(game)["PairTrial.lua"]):
        raise ValueError("wrong experiment")
    summary=_audit_branch(game,folder,130,script)
    if summary["hands"]!=1 or summary["stop"]!=["130","1","refuse","no_order"] or summary["pending"]:
        raise ValueError("wrong interruption")
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    return dict(**summary,exit_check=_evidence(lines,second))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    args=parser.parse_args()
    print(json.dumps([_audit130(args.game,b) for b in (False,True)],indent=2))
