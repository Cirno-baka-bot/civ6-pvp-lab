"""从静态地图的局部可走格学习向已知目标接近。每步只看两个相邻圈。"""
from collections.abc import Callable
from random import Random


def rally_scores(width: int,height: int,wrap: bool,land: list[int],
                 neighbors: Callable[[int,int,bool,int],tuple[int,...]],
                 weights: list[tuple[int,int]],seed: int,goals: int=48,sources: int | None=48) -> tuple[int,list[int]]:
    """比较固定起终点的到达数。计分时只要求进入三格范围。"""
    if not weights or len(land)<goals or goals<1 or (sources is not None and sources<1):
        raise ValueError("invalid rally experiment")
    rng=Random(seed)
    near=[neighbors(width,height,wrap,i) for i in range(width*height)]
    ground=set(land)
    if len(ground)!=len(land) or not ground.issubset(range(len(near))):
        raise ValueError("invalid land")
    routes={i:sorted(ground.intersection(near[i])) for i in land}
    counts=[0]*len(weights)
    pairs=0
    for goal in rng.sample(sorted(ground),goals):
        # Distance uses only coordinates. Mountains, ocean and units never alter it.
        distance={goal:0}
        wave=[goal]
        for i in wave:
            if distance[i]>=16:
                break
            for j in near[i]:
                if j not in distance:
                    distance[j]=distance[i]+1
                    wave.append(j)
        eligible=sorted(i for i in wave if i in ground and 4<=distance[i]<=16)
        if not eligible or (sources is not None and len(eligible)<sources):
            raise ValueError("too few launch points")
        starts=eligible if sources is None else rng.sample(eligible,sources)
        pairs+=len(starts)
        # Strictly reducing distance makes this a DAG. Cache outcomes, never use
        # them in the decision. A candidate sees only its own neighbors.
        arrived: dict[int,list[bool]]={}
        for i in wave:
            if i not in ground:
                continue
            if distance[i]<=3:
                arrived[i]=[True]*len(weights)
                continue
            options: list[tuple[int,int,int]]=[]
            for j in routes[i]:
                if distance.get(j)!=distance[i]-1:
                    continue
                ahead=sum(distance[k]<distance[j] for k in routes[j])
                lateral=sum(distance[k]==distance[j] for k in routes[j])
                options.append((j,ahead,lateral))
            if not options:
                arrived[i]=[False]*len(weights)
            elif len(options)==1:
                arrived[i]=arrived[options[0][0]]
            else:
                arrived[i]=[arrived[max(options,key=lambda o:a*o[1]+b*o[2])[0]][slot]
                            for slot,(a,b) in enumerate(weights)]
        for start in starts:
            for slot,reached in enumerate(arrived[start]):
                counts[slot]+=int(reached)
    return pairs,counts
