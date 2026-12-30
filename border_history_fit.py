"""用已有访问记录和不同视野复测边境寻城。真实对局不作为样本。"""
if __name__!="code_probe":
    from border_fit import Border


def border_history_score(field: Border,weights: list[int],history: int) -> dict[str,int]:
    """在同一局部移动菜单中比较 12 次决策内的首次发现和回访。"""
    if len(weights)!=8 or history<0:
        raise ValueError("invalid search experiment")
    found=cost=returns=0
    for start,rival in field.tests:
        home=field.owners.get(start,-1)
        visits: dict[int,int]={start:history} if history else {}
        seen: set[int]=set()
        now=start
        path={start}
        for step in range(13):
            view=field.views[now]
            seen.update(view)
            if any(field.cities.get(i)==rival for i in view):
                found+=1
                cost+=step
                break
            menu=field.inputs(now,rival,home,seen,visits) if step<12 else []
            if not menu:
                cost+=13
                break
            now=max(menu,key=lambda row:sum(a*b for a,b in zip(weights,row[1])))[0]
            returns+=int(now in path)
            path.add(now)
            visits[now]=visits.get(now,0)+1
    return dict(tests=len(field.tests),found=found,cost=cost,returns=returns)


def border_cases(field: Border,weights: list[int]) -> dict[str,dict[str,int]]:
    """同一起点分别以两格和一格视野、零次和四次历史访问评估。"""
    full=field.views
    results: dict[str,dict[str,int]]={}
    try:
        for radius in (2,1):
            if radius==1:
                field.views={i:{i,*field.field.near[i]} for i in full}
            for prior in (0,4):
                results[f"view{radius}_prior{prior}"]=border_history_score(field,weights,prior)
    finally:
        field.views=full
    return results


def fit_history(data: dict[str,list[object]],base: list[int]) -> dict[str,object]:
    """固定地形与边境特征，只搜索两项访问权重。"""
    fields={name:Border(*args) for name,args in data.items()}
    grid=(-64,-32,-16,-8,0,8,16,32)
    candidates=[base]+[base[:3]+[a,b]+base[5:] for a in grid for b in grid]
    def evaluate(weights: list[int]) -> dict[str,dict[str,dict[str,int]]]:
        return {name:border_cases(field,weights) for name,field in fields.items()}
    def score(rows: dict[str,dict[str,dict[str,int]]]) -> tuple[int,int,int]:
        values=[v for group in rows.values() for v in group.values()]
        return sum(v["found"] for v in values),-sum(v["returns"] for v in values),-sum(v["cost"] for v in values)
    original=evaluate(base)
    best,metrics=base,original
    for weights in candidates[1:]:
        result=evaluate(weights)
        if score(result)>score(metrics):
            best,metrics=weights,result
    return dict(scope="border-history",weights=best,base=base,candidates=len(candidates),
                before=original,after=metrics)
