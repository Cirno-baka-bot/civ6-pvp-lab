"""核查本机政策数据及 Mod 指纹，在计算虚拟机训练免费换卡排序。"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET

from client import vm_check
from client.train_volley import _train
from code_probe import DLL_SHA256, MOD_DIGESTS, verify_inputs

ROOT=vm_check.ROOT
_UNIT="MODIFIER_PLAYER_UNITS_ADJUST_UNIT_PRODUCTION"
RULES={
    "POLICY_URBAN_PLANNING":("CIVIC_CODE_OF_LAWS","URBAN_PLANNING_ALLCITYPRODUCTION",
        "MODIFIER_PLAYER_CITIES_ADJUST_CITY_YIELD_CHANGE",{"Amount":"1","YieldType":"YIELD_PRODUCTION"}),
    "POLICY_COLONIZATION":("CIVIC_EARLY_EMPIRE","COLONIZATION_SETTLERPRODUCTION",_UNIT,
        {"Amount":"50","UnitType":"UNIT_SETTLER"}),
    "POLICY_ILKUM":("CIVIC_CRAFTSMANSHIP","ILKUM_BUILDERPRODUCTION",_UNIT,
        {"Amount":"30","UnitType":"UNIT_BUILDER"}),
}


def verify_cards(xml: ET.Element) -> None:
    for name,(civic,mod,kind,args) in RULES.items():
        policy=xml.find(f"./Policies/Row[@PolicyType='{name}']")
        if (policy is None or policy.get("GovernmentSlotType")!="SLOT_ECONOMIC"
                or policy.get("PrereqCivic")!=civic):
            raise ValueError("card or prerequisite changed")
        bindings=[r.findtext("ModifierId") for r in xml.findall("./PolicyModifiers/Row")
                  if r.findtext("PolicyType")==name]
        types=[r.findtext("ModifierType") for r in xml.findall("./Modifiers/Row")
               if r.findtext("ModifierId")==mod]
        values=[(r.findtext("Name"),r.findtext("Value")) for r in xml.findall("./ModifierArguments/Row")
                if r.findtext("ModifierId")==mod]
        if bindings!=[mod] or types!=[kind] or len(values)!=len(args) or dict(values)!=args:
            raise ValueError("production modifier changed")


def source(game: Path) -> bytes:
    verify_inputs(game)
    doc=ET.parse(game/"Base/Assets/Gameplay/Data/Policies.xml")
    verify_cards(doc.getroot())
    finish="""
model=train_cards()
model["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""
    return "\n".join([vm_check._SETUP,"rules="+json.dumps(RULES,sort_keys=True),
                      (ROOT/"card_fit.py").read_text(encoding="utf8"),finish]).encode()


def verified(game: Path,path: Path) -> list[float]:
    data=json.loads(path.read_text(encoding="utf8"))
    if (data.get("scope")!="policy-production-window" or data.get("dll")!=DLL_SHA256
            or data.get("mods")!=MOD_DIGESTS or data.get("source_sha256")!=hashlib.sha256(source(game)).hexdigest()):
        raise ValueError("wrong policy model or training source")
    weights: list[float]=data["weights"]
    literal(weights)
    return weights


def literal(weights: list[float]) -> str:
    if (not isinstance(weights,list) or len(weights)!=7 or not any(weights)
            or any(type(w) not in (int,float) or not math.isfinite(w) or abs(w)>100 for w in weights)):
        raise ValueError("bad policy weights")
    return "local cardWeights={"+",".join(map(str,weights))+"}"


def module(weights: list[float]) -> str:
    lines=[literal(weights),"local rules={"]
    for name,(civic,mod,kind,values) in RULES.items():
        args=",".join(f'{key}="{value}"' for key,value in values.items())
        lines.append(f'{name}={{civic="{civic}",mod="{mod}",kind="{kind}",args={{{args}}}}},')
    lines.extend(["}","local chooseCard=(function()",
                  (ROOT/"client/card_rank.lua").read_text(encoding="utf8"),"end)()",
                  (ROOT/"client/duo_cards.lua").read_text(encoding="utf8")])
    return "\n".join(lines)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    _train(source(args.game),args.target)
