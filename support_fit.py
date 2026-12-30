"""一箭后有一个近战机会，学习是否需要集火。输入是已给定的普通战斗预览。"""
from functools import lru_cache
from random import Random

if __name__!="code_probe":
    from code_probe import Q,WORD,_equal_strength_pairs,_surviving_hp,wound_q8
    from volley_fit import rolls,lethal

_PAIR_WEIGHTS=_equal_strength_pairs()


@lru_cache(maxsize=4096)
def net_melee(own: int,hp: int,q: int) -> float:
    """单次近战击杀概率减自身阵亡概率，允许不打。"""
    hits=rolls(q)
    counters=rolls(-q)
    if own>counters[-1][0]:
        return lethal(q,hp)/WORD
    if hp>hits[-1][0]:
        return 0.0
    value=0
    for (i,j),weight in _PAIR_WEIGHTS.items():
        a,b=_surviving_hp(own,hp,hits[i-24][0],counters[j-24][0])
        value+=weight*((b==0)-(a==0))
    return max(0,value)/(WORD*WORD)


def follow_up(own: int,hp: int,ranged: int,melee: int) -> float:
    """固定其余修正，射后按剩余血量重新判断近战，并允许跳过。"""
    if not (1<=own<=100 and 1<=hp<=100 and -16<=ranged<=10 and -12<=melee<=10):
        raise ValueError("unsupported support preview")
    base=melee*Q-wound_q8(hp)
    return sum(w*net_melee(own,hp-hit,base+wound_q8(hp-hit))
               for hit,w in rolls(ranged*Q) if hit<hp)/WORD


def support_features(own: int,hp: int,ranged: int,melee: int) -> list[float]:
    shot=rolls(ranged*Q)[6][0]
    finish=rolls(melee*Q)[6][0]
    counter=rolls(-melee*Q)[6][0]
    # Approximate margins are policy inputs only. Labels use all damage bins.
    margin=(shot+finish-hp)/max(1,shot+finish)
    survive=(own-counter)/counter
    cover=min(1.0,max(0.0,0.75+3.5*margin))
    safe=min(1.0,max(0.0,0.8+2.5*survive))
    return [1.0,cover,safe,cover*safe,cover*(1-safe)*min(1.0,max(0.0,margin+survive)),
            cover*(1-cover),safe*(1-safe)*cover,cover*(1-safe)*shot/50,cover*safe*shot/50]


def predict(weights: list[float],x: list[float],kill: float) -> float:
    return (1-kill)*min(1.0,max(0.0,sum(w*f for w,f in zip(weights,x))))


def choose_support(weights: list[float],own: int,hp: int,ranged: int,melee: int,alt: int,other: int) -> tuple[bool,bool,float]:
    """返回联合决策、单看射击决策和按精确后续期望的优势。"""
    direct=lethal(ranged*Q,hp)/WORD
    separate=lethal(other*Q,alt)/WORD
    def effective(d: int,life: int) -> int:
        return sum(w*min(hit,life) for hit,w in rolls(d*Q))
    baseline=direct>separate or (direct==separate and effective(ranged,hp)>=effective(other,alt))
    alternative=separate+net_melee(own,hp,melee*Q)
    gain=direct+predict(weights,support_features(own,hp,ranged,melee),direct)-alternative
    better=direct+follow_up(own,hp,ranged,melee)-alternative
    return (baseline if abs(gain)<1e-8 else gain>0),baseline,better


def train_support(n: int=24000,test: int=6000) -> dict[str,object]:
    def example(rng: Random) -> tuple[int,int,int,int]:
        return rng.randint(10,100),rng.randint(10,90),rng.randint(-16,10),rng.randint(-12,10)
    rng=Random(413638)
    weights=[0.0]*9
    total=[0.0]*9
    for i in range(n):
        own,hp,d,m=example(rng)
        x=support_features(own,hp,d,m)
        p=lethal(d*Q,hp)/WORD
        target=follow_up(own,hp,d,m)
        err=target-(1-p)*sum(w*f for w,f in zip(weights,x))
        for j,f in enumerate(x):
            weights[j]+=0.08*err*(1-p)*f
            if i>=n//2:
                total[j]+=weights[j]
    weights=[w/(n-n//2) for w in total]
    rng=Random(550132)
    cost=baseline_cost=0.0
    learned=naive=decisive=changed=0
    worst=0.0
    for _ in range(test):
        case=example(rng)
        picked,old,margin=choose_support(weights,*case,rng.randint(10,75),rng.randint(-16,10))
        if abs(margin)<1e-8:
            continue
        decisive+=1
        best=margin>0
        learned+=picked==best
        naive+=old==best
        changed+=picked!=old
        if picked!=best:
            cost+=abs(margin)
            worst=max(worst,abs(margin))
        if old!=best:
            baseline_cost+=abs(margin)
    return dict(scope="one-shot-one-melee",train=n,test=test,weights=weights,decisive=decisive,
                learned_correct=learned,baseline_correct=naive,changed=changed,regret=cost/test,
                baseline_regret=baseline_cost/test,worst_regret=worst,games=0)
