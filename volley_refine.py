"""集中纠正可能造成最大击杀损失的首箭选择，沿用已有的十五维特征。"""
from random import Random
import hashlib

if __name__!="code_probe":
    from volley_fit import dot, features, oracle, sample


def unseen_menu(rng: Random,n: int,seen: set[str]) -> tuple[tuple[int,...],tuple[tuple[int | None,...],...]]:
    while True:
        menu=sample(rng,n)
        key=repr(menu)
        if key not in seen:
            seen.add(key)
            return menu


def prior_cases() -> set[str]:
    seen: set[str]=set()
    for seed,size,n in ((617201,6000,0),(617202,1200,2),(617203,1200,3),(617204,2048,0)):
        rng=Random(seed)
        for i in range(size):
            unseen_menu(rng,n or 2+i%2,seen)
    return seen


def refine(count: int,seen: set[str]) -> list[float]:
    if type(count) is not int or count<1:
        raise ValueError("positive training size required")
    rng=Random(729401)
    weights=[0.0]*15
    sums=[0.0]*15
    for step in range(count):
        menu=unseen_menu(rng,2+step%2,seen)
        rows=features(*menu)
        values=oracle(*menu)
        scores=[dot(x,weights) for x in rows]
        top=max(range(len(rows)),key=lambda j:(values[j],scores[j]))
        rival=max(range(len(rows)),key=lambda j:scores[j]-values[j])
        gap=values[top]-values[rival]
        violation=gap+scores[rival]-scores[top]
        if gap>1e-8 and violation>0:
            direction=[a-b for a,b in zip(rows[top],rows[rival])]
            rate=min(gap,violation/(0.01+sum(x*x for x in direction)))
            for i,x in enumerate(direction):
                weights[i]+=rate*x
        for i,w in enumerate(weights):
            sums[i]+=w
    return [round(x/count,10) for x in sums]


def holdout(seen: set[str],count: int) -> list[tuple[tuple[int,...],tuple[tuple[int | None,...],...]]]:
    rng=Random(729402)
    return [unseen_menu(rng,2+i%2,seen) for i in range(count)]


def train_refined() -> dict[str,object]:
    seen=prior_cases()
    size=16000
    weights=refine(size,seen)
    cases=holdout(seen,3072)
    return dict(scope="ranged-regret",games=0,training=size,weights=weights,
                holdout_sha256=hashlib.sha256(repr(cases).encode()).hexdigest())
