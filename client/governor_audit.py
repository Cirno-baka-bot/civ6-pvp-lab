"""按本席分别检查普通总督指令、消耗与两种晋升顺序的评分。"""
import re

from governor_fit import advantages


class Titles:
    def __init__(self,weights: list[int]):
        self.weights=weights
        self.spent=0
        self.total=0
        self.appointed: set[str]=set()
        self.assigned: dict[str,str]={}
        self.skills: set[tuple[str,str]]=set()

    def check(self,kind: str,key: str,goal: str,owned: dict[str,tuple[str,str]]) -> None:
        parts=goal.split(",")
        if (len(parts) not in (2,9) or (kind!="promote" and len(parts)!=2)
                or any(not re.fullmatch(r"-?(?:0|[1-9][0-9]{0,6})",x) for x in parts)):
            raise ValueError("invalid title totals")
        spent,total,*params=map(int,parts)
        name,_,target=key.partition(",")
        if (not owned or not re.fullmatch(r"GOVERNOR_[A-Za-z0-9_]+",name)
                or not self.spent<=spent<=total or total<self.total or (kind!="assign" and spent==total)):
            raise ValueError("invalid governor or title balance")
        if kind=="appoint":
            if key!=name or name in self.appointed:
                raise ValueError("duplicate appointment")
            self.appointed.add(name)
        elif name not in self.appointed:
            raise ValueError("unknown governor")
        elif kind=="assign":
            if target not in owned or target in self.assigned.values() or name in self.assigned:
                raise ValueError("invalid governor destination")
            self.assigned[name]=target
        elif kind=="promote":
            if (name not in self.assigned or not re.fullmatch(r"GOVERNOR_PROMOTION_[A-Za-z0-9_]+",target)
                    or (name,target) in self.skills):
                raise ValueError("invalid promotion")
            if params:
                pop,s,x,c,y,proposed,checked=params
                if (name!="GOVERNOR_THE_EDUCATOR" or not 1<=pop<=20 or not 10<=s<=1000 or not 10<=c<=1000
                        or not 1<=x<=40*s or not 1<=y<=40*c):
                    raise ValueError("outside governor training domain")
                delta=advantages((pop,s,x,c,y),[8,6])
                expected=sum(w*v for w,v in zip(self.weights,delta[:4],strict=True))
                role="RESEARCHER" if (checked or proposed)>=0 else "CONNOISSEUR"
                if (expected!=proposed or checked!=sum(delta)
                        or target!="GOVERNOR_PROMOTION_EDUCATOR_"+role):
                    raise ValueError("inconsistent governor forecast")
            self.skills.add((name,target))
        else:
            raise ValueError("unknown governor action")
        self.spent=spent+int(kind!="assign")
        self.total=total
