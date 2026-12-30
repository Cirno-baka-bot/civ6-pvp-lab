"""已获通行资格后的边境寻城实验。模型输入不包含城市坐标。"""
from random import Random
if __name__!="code_probe":
    from explore_fit import Field


class Border:
    def __init__(self,width: int,height: int,land: list[int],owners: dict[int,int],
                 cities: dict[int,int],majors: list[int]):
        self.field=Field(width,height,False,land,[])
        self.owners=owners
        self.cities=cities
        self.majors=set(majors)
        self.tests: list[tuple[int,int]]=[]
        self.views={i:{i,*r[0],*r[1]} for i,r in self.field.rings.items()}
        for i in sorted(self.field.land-cities.keys()):
            seat=owners.get(i,-1)
            if seat!=-1 and seat not in self.majors:
                continue
            neighbors={owners.get(j,-1) for j in self.field.routes[i] if j not in cities}
            visible={cities[j] for j in self.views[i] if j in cities}
            for rival in sorted((neighbors&self.majors)-{seat}-visible):
                self.tests.append((i,rival))

    def inputs(self,now: int,rival: int,home: int,seen: set[int],
               visits: dict[int,int]) -> list[tuple[int,tuple[int,...]]]:
        field=self.field
        view=self.views[now]
        rows: list[tuple[int,tuple[int,...]]]=[]
        for j in field.routes[now]:
            owner=self.owners.get(j,-1)
            if owner not in (-1,home,rival) or j in self.cities:
                continue
            one,two,three=field.rings[j]
            factors=(sum(i not in seen for i in one),sum(i not in seen for i in two),
                     sum(i not in seen for i in three),visits.get(j,0),
                     sum(visits.get(i,0) for i in one),sum(i in view and i in field.land for i in one),
                     int(owner==rival),sum(i in view and self.owners.get(i)==rival for i in one))
            rows.append((j,factors))
        return rows

    def route(self,start: int,rival: int,w: list[int]) -> tuple[list[int],bool]:
        if len(w)!=8:
            raise ValueError("expected eight weights")
        home=self.owners.get(start,-1)
        visits: dict[int,int]={}
        trail=[start]
        seen: set[int]=set()
        for _ in range(13):
            now=trail[-1]
            seen.update(self.views[now])
            if any(self.cities.get(p)==rival for p in self.views[now]):
                return trail,True
            if len(trail)==13:
                break
            menu=self.inputs(now,rival,home,seen,visits)
            if not menu:
                break
            j=max(menu,key=lambda row:sum(a*b for a,b in zip(w,row[1])))[0]
            visits[j]=visits.get(j,0)+1
            trail.append(j)
        return trail,False

    def measure(self,w: list[int]) -> dict[str,int]:
        found=cost=steps=0
        for start,other in self.tests:
            trail,hit=self.route(start,other,w)
            found+=int(hit)
            steps+=len(trail)-1
            cost+=len(trail)-1 if hit else 13
        return dict(tests=len(self.tests),found=found,cost=cost,steps=steps)


def learn_border(data: dict[str,list[object]],previous: list[int]) -> dict[str,object]:
    fields={k:Border(*args) for k,args in data.items()}
    baseline=previous+[0,0]
    rng=Random(125739)
    candidates: list[tuple[int,int,list[int]]]=[]
    seen: set[tuple[int,...]]=set()
    while len(candidates)<80:
        if not candidates:
            w=baseline
        elif len(candidates)<20:
            w=[rng.randint(-36,36) for _ in range(8)]
        else:
            parent=rng.choice(candidates[:5])[2]
            w=[v+(rng.randint(-16,16) if rng.randrange(3)==0 else 0) for v in parent]
        if tuple(w) in seen or not any(w):
            continue
        seen.add(tuple(w))
        results=[f.measure(w) for f in fields.values()]
        candidates.append((sum(r["found"] for r in results),-sum(r["cost"] for r in results),w))
        candidates.sort(reverse=True)
    winner=candidates[0][2]
    return dict(scope="border-search-v1",weights=winner,base=previous,candidates=len(candidates),
                training={k:dict(before=f.measure(baseline),after=f.measure(winner)) for k,f in fields.items()})
