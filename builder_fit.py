"""用合成六邻接距离题学习有限次数下的施工顺序，不模拟游戏回合。"""
from random import Random


def builder_menu(first: tuple[int,...],dist: tuple[tuple[int,...],...],charges: int
                 ) -> tuple[list[tuple[int,...]],list[int]]:
    n=len(first)
    if (type(charges) is not int or not 1<=charges<=3 or not 1<=n<=10 or len(dist)!=n
            or any(len(row)!=n for row in dist) or any(type(d) is not int or not 1<=d<=5 for d in first)):
        raise ValueError("invalid route bounds")
    for i,row in enumerate(dist):
        for j,d in enumerate(row):
            if (type(d) is not int or d!=dist[j][i] or (i==j)!=(d==0)
                    or not abs(first[i]-first[j])<=d<=first[i]+first[j]):
                raise ValueError("invalid distance")
    k=min(charges,n)
    features: list[tuple[int,...]]=[]
    costs: list[int]=[]
    for i,row in enumerate(dist):
        near=sorted(d for d in row if d)
        one=near[0] if k>=2 else 0
        two=near[1] if k>=3 else 0
        onward=0
        extra=one
        if k==3:
            through=[(row[j],min(dist[j][h] for h in range(n) if h!=i and h!=j))
                     for j in range(n) if j!=i]
            onward=min(tail for hop,tail in through if hop==one)
            extra=min(2*hop+tail for hop,tail in through)
        features.append((k*first[i],(k-1)*one,two,onward,
                         int(k==3 and two==one),int(k==3 and first[i]==1)))
        costs.append(k*first[i]+extra)
    return features,costs


def sample_route(rng: Random,seen: set[tuple]) -> tuple[tuple[int,...],tuple[tuple[int,...],...],int]:
    """随机连通六邻接图，起点和目标间均按可通行边数计距离。"""
    directions=((1,0),(1,-1),(0,-1),(-1,0),(-1,1),(0,1))
    while True:
        cells=[(0,0)]
        for _ in range(rng.randint(16,46)):
            x,y=rng.choice(cells)
            a,b=rng.choice(directions)
            if (x+a,y+b) not in cells:
                cells.append((x+a,y+b))
        index={cell:i for i,cell in enumerate(cells)}
        edges=[[index[(x+a,y+b)] for a,b in directions if (x+a,y+b) in index] for x,y in cells]

        def walk(start: int) -> list[int]:
            steps=[-1]*len(cells)
            steps[start]=0
            queue=[start]
            for i in queue:
                for j in edges[i]:
                    if steps[j]==-1:
                        steps[j]=steps[i]+1
                        queue.append(j)
            return steps

        start=walk(0)
        sites=[i for i,d in enumerate(start) if 1<=d<=5]
        if len(sites)<3:
            continue
        selected=rng.sample(sites,rng.randint(3,min(10,len(sites))))
        matrix: list[tuple[int,...]]=[]
        for i in selected:
            path=walk(i)
            matrix.append(tuple(path[j] for j in selected))
        task=(tuple(start[i] for i in selected),tuple(matrix),rng.choice((2,3,3)))
        # Exclude reordered versions of a training menu from the holdout.
        key=(task[2],tuple(sorted((task[0][i],tuple(sorted((task[0][j],d)
             for j,d in enumerate(row)))) for i,row in enumerate(matrix))))
        if key not in seen:
            seen.add(key)
            return task


def route_scores(features: list[tuple[int,...]],weights: list[int]) -> list[int]:
    return [sum(a*b for a,b in zip(row,weights)) for row in features]


def fit_routes(n: int,seen: set[tuple]) -> list[int]:
    if type(n) is not int or n<1:
        raise ValueError("positive sample size required")
    rng=Random(196151)
    w=[0]*6
    total=[0]*6
    for _ in range(n):
        xs,ys=builder_menu(*sample_route(rng,seen))
        scores=route_scores(xs,w)
        best=min(range(len(xs)),key=lambda i:(ys[i],-scores[i]))
        other=max(range(len(xs)),key=lambda i:scores[i]+ys[i]-ys[best])
        for j,x in enumerate(xs[best]):
            if ys[other]>ys[best]:
                w[j]+=x-xs[other][j]
            total[j]+=w[j]
    return total


def train_routes() -> dict[str,object]:
    seen: set[tuple]=set()
    weights=fit_routes(12000,seen)
    rng=Random(196152)
    optimal=[0,0]
    excess=[0,0]
    better=worse=0
    for _ in range(3000):
        task=sample_route(rng,seen)
        xs,ys=builder_menu(*task)
        scores=route_scores(xs,weights)
        old=min(range(len(xs)),key=task[0].__getitem__)
        new=max(range(len(xs)),key=scores.__getitem__)
        better+=int(ys[new]<ys[old])
        worse+=int(ys[new]>ys[old])
        for i,pick in enumerate((old,new)):
            optimal[i]+=int(ys[pick]==min(ys))
            excess[i]+=ys[pick]-min(ys)
    return dict(scope="visible-builder-route",games=0,weights=weights,training=12000,test=3000,
                better=better,worse=worse,nearest=dict(optimal=optimal[0],excess=excess[0]),
                learned=dict(optimal=optimal[1],excess=excess[1]))
