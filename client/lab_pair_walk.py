"""同一目标的双单位短期记忆训练，只使用局部视野和合法邻步。"""
import argparse
import json
from pathlib import Path

from client.lab_walk import _DEPTHS, _pairs, _run
from client.train_explore import HELD, TRAIN, inputs
from code_probe import verify_inputs

type _Row=tuple[int,int,int,int,int]
type _Results=dict[int,list[_Row]]


def _trial(field: list[object],seed: int,depths: tuple[int,...],*,
           losses: list[dict[str,object]] | None=None) -> _Results:
    if not depths or len(set(depths))!=len(depths) or not set(depths)<=set(_DEPTHS):
        raise ValueError("invalid team trial")
    w,h,wrap,land,cases=_cases(field,seed)
    results=_decode(_run(w,h,wrap,land,cases,depths,team=True),depths)
    if losses is not None and len(depths)==2 and depths[0]==0:
        for case,old,new in zip(cases,results[0],results[depths[1]],strict=True):
            if old[:2]==(1,1) and new[:2]!=(1,1):
                goal,x,y=map(int,case.split())
                losses.append(dict(goal=goal,starts=[x,y],old=old,new=new))
    return results


def _cases(field: list[object],seed: int) -> tuple[int,int,bool,list[int],list[str]]:
    w,h,wrap,land,_=field
    if (type(w) is not int or type(h) is not int or type(wrap) is not bool
            or not isinstance(land,list) or not all(type(i) is int for i in land)
            or w<4 or h<4 or len(set(land))!=len(land) or not set(land)<=set(range(w*h))):
        raise ValueError("invalid team trial")
    pairs=_pairs(w,h,wrap,land,seed)
    cases: list[str]=[]
    for (goal,a),(other,b) in zip(pairs[::2],pairs[1::2],strict=True):
        if goal!=other or a==b:
            raise ValueError("mispaired starting positions")
        cases.append(f"{goal} {a} {b}")
    return w,h,wrap,land,cases


def _decode(rows: list[str],variants: tuple[int,...]) -> _Results:
    results: _Results={d:[] for d in variants}
    for i,row in enumerate(rows):
        a,b,steps,backs,escapes=map(int,row.split())
        if (a not in (0,1) or b not in (0,1) or not 0<=steps<=48
                or not 0<=backs<=steps or not 0<=escapes<=steps):
            raise ValueError("invalid team trace")
        results[variants[i%len(variants)]].append((a,b,steps,backs,escapes))
    return results


def _scores(results: _Results) -> dict[int,dict[str,int]]:
    scores: dict[int,dict[str,int]]={}
    for d,rows in results.items():
        common=[(a[2],b[2]) for a,b in zip(results[0],rows,strict=True) if a[0] and a[1] and b[0] and b[1]]
        both=sum(a*b for a,b,*_ in rows)
        first,second,steps,backs,escapes=map(sum,zip(*rows))
        scores[d]=dict(total=len(rows),both=both,hits=first+second,steps=steps,backs=backs,escapes=escapes,
                       gained=both-len(common),lost=sum(a*b for a,b,*_ in results[0])-len(common),
                       common_old_steps=sum(a for a,b in common),common_steps=sum(b for a,b in common))
    return scores


def _fit(game: Path) -> dict[str,object]:
    verify_inputs(game)
    training: _Results={d:[] for d in _DEPTHS}
    for i,field in enumerate(inputs(game,TRAIN).values()):
        trials=_trial(field,65000+i,_DEPTHS)
        for d in _DEPTHS:
            training[d].extend(trials[d])
    scores=_scores(training)
    best=min(scores,key=lambda d:(-scores[d]["both"],-scores[d]["hits"],scores[d]["backs"],scores[d]["steps"],d))
    review: dict[str,dict[int,dict[str,int]]]={}
    losses: dict[str,list[dict[str,object]]]={}
    for i,(name,field) in enumerate(inputs(game,HELD).items()):
        losses[name]=[]
        review[name]=_scores(_trial(field,75000+i,(0,best) if best else (0,),losses=losses[name]))
    return dict(training=scores,depth=best,held=review,losses=losses)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    args=parser.parse_args()
    print(json.dumps(_fit(args.game),indent=2))
