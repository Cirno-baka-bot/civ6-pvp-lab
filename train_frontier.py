"""两席在独立生成的地图上轮换先手，只按终局选拔策略。"""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
import json
import sys

from frontier import Match, Vector, WIDTH

SIZE=24
ROUNDS=22
MAPS=4
STREAMS=8
type Task=tuple[int,Vector,Vector]


def pair(job: Task) -> tuple[int,int]:
    seed,a,b=job
    return Match(seed,(a,b)).play(),Match(seed,(b,a)).play()


def save(path: Path, obj: object) -> None:
    with path.open("x",encoding="utf8") as file:
        json.dump(obj,file,ensure_ascii=False,allow_nan=False)


def breed(pop: list[Vector], rng: Random, step: int) -> list[Vector]:
    elite=pop[:6]
    children=elite.copy()
    for _ in range(SIZE-len(elite)):
        a,b=rng.choices(elite,k=2)
        rate=rng.choice((.08,.25,.5))
        strength=.75/(1+step/15)
        children.append(tuple((x if rng.random()<.83 else y)+
                              (rng.gauss(0,strength) if rng.random()<rate else 0)
                              for x,y in zip(a,b,strict=True)))
    return children


def tournament(pool: ProcessPoolExecutor, pop: list[Vector], rounds: int,
               first: int, rng: Random) -> tuple[list[Vector],int,list[int]]:
    pairs: list[tuple[int,int,int]]=[]
    for r in range(rounds):
        ids=list(range(len(pop)))
        rng.shuffle(ids)
        pairs.extend((first+r,i,j) for i,j in zip(ids[::2],ids[1::2],strict=True))
    scores=[0]*len(pop)
    decisive=0
    for (_,i,j),(x,y) in zip(pairs,pool.map(pair,((seed,pop[i],pop[j]) for seed,i,j in pairs)),strict=True):
        for win,order in ((x,(i,j)),(y,(j,i))):
            if win!=-1:
                scores[order[win]]+=1
                scores[order[1-win]]-=1
                decisive+=1
    ids=list(range(len(pop)))
    rng.shuffle(ids)
    ids.sort(key=scores.__getitem__,reverse=True)
    return [pop[i] for i in ids],decisive,[scores[i] for i in ids]


def train(out: Path, league: int) -> None:
    out.mkdir(exist_ok=False)
    rng=Random(9217+league*135)
    pop=[tuple(rng.gauss(0,1) for _ in range(WIDTH)) for _ in range(SIZE)]
    save(out/"initial.json",pop)
    history: list[Vector]=[]
    counts: list[int]=[]
    with ProcessPoolExecutor(max_workers=STREAMS) as pool:
        for step in range(ROUNDS):
            pop,wins,scores=tournament(pool,pop,MAPS,league*500+step*MAPS,rng)
            counts.append(wins)
            print(step+1,wins,scores[:4],flush=True)
            history.extend(pop[:2])
            if step in (0,6,13,ROUNDS-1):
                save(out/f"gen-{step+1}.json",pop)
            if step+1<ROUNDS:
                pop=breed(pop,rng,step)
        candidates=list(dict.fromkeys(pop[:8]+history[::3]))[:16]
        if len(candidates)%2:
            candidates.pop()
        final,decisive,scores=tournament(pool,candidates,12,2000+league*100,rng)
        save(out/"selected.json",final[:2])
        save(out/"training.json",{"games":SIZE*MAPS*ROUNDS,"decisive":counts,
                                  "validation":len(final)*12,"val_decisive":decisive,"scores":scores})
        print("validation",scores,flush=True)
        maps=range(6000+league*100,6060+league*100)
        result=list(pool.map(pair,((k,final[0],final[1]) for k in maps)))
        baseline=list(pool.map(pair,((k,final[0],tuple([0.0]*WIDTH)) for k in maps)))
        save(out/"test.json",{"head":result,"untrained":baseline})
        for batch in [result,baseline]:
            flat=[v if i==0 or v==-1 else 1-v for row in batch for i,v in enumerate(row)]
            print(flat.count(0),flat.count(1),flat.count(-1),flush=True)


if __name__=="__main__":
    train(Path(sys.argv[1]),int(sys.argv[2]))
