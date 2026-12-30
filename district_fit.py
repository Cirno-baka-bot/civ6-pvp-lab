"""区域候选之间的地块冲突。每行对应一类区域，每列对应一个地块。"""
from random import Random


def district_menu(rows: list[dict[int,int]]) -> tuple[list[int],list[tuple[int,...]],list[int]]:
    """固定第一类区域，求各个首选格子能保留的最佳组合。"""
    if not 1<=len(rows)<=5 or any(not row or len(row)>64 for row in rows):
        raise ValueError("empty or oversized placement menu")
    values: list[dict[int,int]]=[]
    for row in rows:
        if any(type(i) is not int or i<0 or type(v) is not int or v<0 for i,v in row.items()):
            raise ValueError("invalid placement")
        peak=max(row.values())
        values.append({i:1000+(100*v//peak if peak else 0) for i,v in row.items()})
    plots=sorted(set().union(*rows))
    ids=sorted(rows[0])
    xs: list[tuple[int,...]]=[]
    ys: list[int]=[]
    for chosen in ids:
        lost: list[int]=[]
        shared=0
        for row in values[1:]:
            if chosen in row:
                shared+=1
                lost.append(max(row.values())-max((v for i,v in row.items() if i!=chosen),default=0))
        penalty=max(lost,default=0)
        xs.append((values[0][chosen]-1000,min(penalty,100),sum(min(d,100) for d in lost),
                   100*int(penalty>=1000),25*shared,25*sum(d>0 for d in lost)))
        # Each other district may be placed once. A transition consumes one free plot.
        dp={0:values[0][chosen]}
        for plot in plots:
            if plot==chosen:
                continue
            after=dp.copy()
            for j,row in enumerate(values[1:]):
                bit=1<<j
                if plot in row:
                    for mask,v in dp.items():
                        if not mask&bit:
                            after[mask|bit]=max(after.get(mask|bit,0),v+row[plot])
            dp=after
        ys.append(max(dp.values()))
    return ids,xs,ys


def sample_districts(rng: Random,seen: set[tuple]) -> list[dict[int,int]]:
    while True:
        count=rng.randint(3,8)
        result: list[dict[int,int]]=[]
        for i in range(rng.randint(2,5)):
            plots=rng.sample(range(count),rng.randint(2 if i==0 else 1,count))
            result.append({p:rng.randint(0,6) for p in plots})
        signature=tuple(sorted(tuple(r.get(p,-1) for r in result) for p in range(count)
                               if any(p in r for r in result)))
        if signature not in seen:
            seen.add(signature)
            return result


def district_scores(xs: list[tuple[int,...]],w: list[int]) -> list[int]:
    return [sum(a*b for a,b in zip(x,w)) for x in xs]


def fit_districts(n: int,seen: set[tuple]) -> list[int]:
    if type(n) is not int or n<=0:
        raise ValueError("positive training size required")
    rng=Random(91682)
    weights=[0]*6
    sums=[0]*6
    for _ in range(n):
        _,xs,ys=district_menu(sample_districts(rng,seen))
        scores=district_scores(xs,weights)
        best=max(range(len(xs)),key=lambda i:(ys[i],scores[i]))
        rival=max(range(len(xs)),key=lambda i:scores[i]-50*ys[i])
        for j in range(6):
            if ys[best]>ys[rival]:
                weights[j]+=xs[best][j]-xs[rival][j]
            sums[j]+=weights[j]
    return sums


def train_districts() -> dict[str,object]:
    seen: set[tuple]=set()
    weights=fit_districts(18000,seen)
    rng=Random(91683)
    correct=[0,0]
    missed=[0,0]
    better=worse=informative=0
    for _ in range(4000):
        rows=sample_districts(rng,seen)
        ids,xs,ys=district_menu(rows)
        top=max(ys)
        scores=district_scores(xs,weights)
        old=max(range(len(xs)),key=lambda i:rows[0][ids[i]])
        new=max(range(len(xs)),key=scores.__getitem__)
        for j,index in enumerate((old,new)):
            correct[j]+=int(ys[index]==top)
            missed[j]+=top//1000-ys[index]//1000
        informative+=int(min(ys)!=top)
        better+=int(ys[new]>ys[old])
        worse+=int(ys[new]<ys[old])
    return dict(scope="district-site-conflicts",training=18000,test=4000,games=0,weights=weights,
                informative=informative,better=better,worse=worse,
                greedy=dict(optimal=correct[0],slots_lost=missed[0]),
                learned=dict(optimal=correct[1],slots_lost=missed[1]))
