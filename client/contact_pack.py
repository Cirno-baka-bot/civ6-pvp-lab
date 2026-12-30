"""第 18 版只采用两轮换边复验均通过且可复现的固定策略。"""
import hashlib
import json
from pathlib import Path
import re

from client.train_contact import ROOT,load_weights,module
from contact_fit import Strike,chances,select
from code_probe import Q,wound_q8

REVIEW="7755b94e3bec116907d123041d5a5fcaaf800271970f9ae3ab08ad944d3df32e"
LEGACY_REVIEWS={"e8ee98daf27b7b9c0aff5f4065a761c63e16a9e76baaa14b954f381b90cd66e1",
                "504bfad1e79474e7483eb4878b785e792c022f09e17007a16ba7f94110c63679",
                "a14de3f4a96de9248e7b2ec62b99be6c89f84a205c43da9c54307dffc8b77946",
                "e7cc5e79bf6b35d3e8ad32807b394adcd3ea27d8c21554fcf6f79b9e1c7b711a",
                "d21073f8096862a109fb12ca90830215f63ae3271ea9f8b71d8df57cd9b235a0",
                "0be63f3b650679dc7a7437df4e18c2f757dfbddd68638c8ac7cca5a884542e85",
                "8f1316b17ea8da7fc2b4af9a9361cd90c4a1c996825d6c16899c42c1235ed272",
                "b4654804ac4469267b6bfc3cd098f2675f1485097f137b590eb4305d99087e4b"}
MODEL=ROOT/"runs/contact-18.json"
REPORT=ROOT/"runs/contact-review-18.json"


def verified(game: Path,path: Path,review: Path) -> list[int]:
    raw=review.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if digest!=REVIEW and digest not in LEGACY_REVIEWS:
        raise ValueError("unknown contact evaluation")
    report=json.loads(raw)
    if (report["model_sha256"]!=hashlib.sha256(path.read_bytes()).hexdigest()
            or report["check_sha256"]!=hashlib.sha256((ROOT/"client/check_contact.py").read_bytes()).hexdigest()
            or not all(report[stage]["passed"] for stage in ("evaluation","repeat"))):
        raise ValueError("contact qualification mismatch")
    if digest in LEGACY_REVIEWS:
        # The archived inputs are immutable. Verify the identical retrained policy on today's sources.
        if hashlib.sha256(REPORT.read_bytes()).hexdigest()!=REVIEW:
            raise ValueError("missing current qualification")
        weights=verified(game,MODEL,REPORT)
        if weights!=json.loads(path.read_bytes())["weights"]:
            raise ValueError("legacy policy changed")
        return weights
    return load_weights(game,path)


def embedded(body: bytes) -> list[int] | None:
    found=re.findall(rb"^local contactWeights=\{([^\n]*)\}$",body,re.M)
    if not found:
        return None
    if len(found)!=1 or not re.fullmatch(rb"-?\d{1,4}(?:,-?\d{1,4}){9}",found[0]):
        raise ValueError("invalid contact coefficients")
    weights=list(map(int,found[0].split(b",")))
    if body.count(module(weights).encode())!=1:
        raise ValueError("contact selector mismatch")
    return weights


Positions=dict[tuple[int,int],tuple[int,int,int,int,int]]


def audit(records: list[str],weights: list[int],key: str,preview: list[str],
          previous: Positions | None) -> Positions | None:
    score,encoded=records
    menu: list[Strike]=[]
    info: Positions={}
    own: dict[int,tuple[int,int,int]]={}
    foes: dict[int,tuple[int,int,int,int]]={}
    for text in encoded.split("/"):
        if (not re.fullmatch(r"(?:[0-9]{1,10},){4}-?[0-9]{1,2}(?:,[0-9]{1,10}){5}",text) or len(info)>=4):
            raise ValueError("malformed contact menu")
        i,j,a,b,d,plot,ox,oy,x,y=map(int,text.split(","))
        if ((i,j) in info or (menu and (i,j)<=(menu[-1].actor,menu[-1].target))
                or own.setdefault(i,(a,ox,oy))!=(a,ox,oy) or foes.setdefault(j,(b,plot,x,y))!=(b,plot,x,y)
                or (x,y)==(ox,oy) or d!=(20*Q-wound_q8(a)+128)//Q-(20*Q-wound_q8(b)+128)//Q):
            raise ValueError("inconsistent contact menu")
        info[i,j]=(plot,ox,oy,x,y)
        menu.append(Strike(i,j,a,b,d,*chances(a,b,d)))
    if len(own)==1:
        if not previous or any(previous.get(pair)!=row for pair,row in info.items()):
            raise ValueError("unconfirmed follow-up")
    elif len(own)!=2 or len(foes)!=2 or len(info)<3:
        raise ValueError("invalid contact formation")
    squares={v[1:] for v in own.values()}|{v[2:] for v in foes.values()}
    if len({v[1] for v in foes.values()})!=len(foes) or len(squares)!=len(own)+len(foes):
        raise ValueError("overlapping combatants")
    choice=select(menu,weights)
    if choice is None:
        raise ValueError("negative contact choice")
    from contact_fit import features
    value=sum(x*w for x,w in zip(features(choice,menu),weights,strict=True))
    i,j=choice.actor,choice.target
    plot,ox,oy,x,y=info[i,j]
    if (score!=str(value) or key!=f"{i},{ox},{oy},{x},{y}"
            or preview!=list(map(str,(i,j,plot,plot,choice.kill,choice.loss)))):
        raise ValueError("contact action mismatch")
    return {pair:row for pair,row in info.items() if pair[0]!=i} or None
