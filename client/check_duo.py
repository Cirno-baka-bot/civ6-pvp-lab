"""校验双席短程试验的先后手、指令、反馈和回合末记录。只核对格式和顺序。"""
import argparse
import hashlib
import zipfile
from collections import Counter
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re

from code_probe import Q, damage_counts, wound_q8
from client import combat_table
from client.train_builder import LAND
from client.campaign_audit import Ledger
from client.governor_audit import Titles
from client.study import check_plan
from client import contact_pack,formation_pack,veteran_pack,upgrade_pack
from client.train_governor import literal as order_literal

_ITEM = {"tech": "TECH_", "civic": "CIVIC_", "unit": "UNIT_"}
_NUMBER = re.compile(r"-?[0-9]{1,10}(?:\.[0-9]{1,12})?")


@dataclass(frozen=True)
class Audit:
    first_turn: int
    rounds: int
    requests: dict[str,int]
    total_observed: int
    seat_snapshots: int
    unchanged: int
    unattributed: int


@dataclass(frozen=True)
class CampaignAudit(Audit):
    retained_capitals: list[tuple[int,int]]
    all_recorded_cities_held_by: int | None
    winning_seat: int | None
    victory: str | None
    unconfirmed: str | None
    retention_pending: bool


def _name(kind: str, value: str) -> bool:
    return bool(re.fullmatch(_ITEM[kind]+r"[a-zA-Z0-9_]+", value))


def _action(kind: str, key: str, goal: str) -> bool:
    if kind=="found":
        return key=="UNIT_SETTLER" and goal=="-"
    if kind in _ITEM:
        return _name(kind,key) and (goal=="-" if kind=="unit" else _name(kind,goal))
    if kind not in ("move","skip","melee","ranged") or goal!="-" or not re.fullmatch(r"[0-9]+(?:,[0-9]+){4}",key):
        return False
    _,x,y,u,v=key.split(",")
    return ((x,y)==(u,v))==(kind=="skip")


def _site_step(key: str,goal: str,visits: Counter[tuple[int,int]]) -> None:
    if not _action("move",key,"-"):
        raise ValueError("invalid settler movement")
    _,ox,oy,x,y=map(int,key.split(","))
    label,*options=goal.split("/")
    if not 1<=len(options)<=6:
        raise ValueError("invalid site menu")
    candidates: dict[tuple[int,int],tuple[int,int,int]]={}
    for item in options:
        if not re.fullmatch(r"(?:[0-9]{1,6},){2}[1-4],[0-4],[0-4],[0-9]{1,5}",item):
            raise ValueError("invalid site factors")
        a,b,d1,d2,d3,seen=map(int,item.split(","))
        if ((a,b)==(ox,oy) or (a,b) in candidates or d2>d1+1 or d3>d2+1
                or (d2==0 and d3>0) or seen!=visits[a,b]):
            raise ValueError("inconsistent site menu")
        depth=next((i for i,d in enumerate((d1,d2,d3),1) if d==4),4)
        candidates[a,b]=(depth,seen,-d1)
    chosen=min(candidates,key=candidates.__getitem__)
    if (x,y)!=chosen or label!=f"site,{candidates[chosen][0]}":
        raise ValueError("incorrect site choice")


def _shot_checks(lines: list[str],required: bool) -> dict[int,list[str]]:
    """把旁路精度记录绑定到紧随其后的 PAIR5 射击，旧包仍按整数核对。"""
    checks: dict[int,list[str]]={}
    pending: list[str] | None=None
    for line in lines:
        if "ShotCheck|" in line:
            if pending is not None or "PAIR5|" in line or not required:
                raise ValueError("unexpected shot check")
            pending=line.partition("ShotCheck|")[2].strip().split("|")
            if len(pending)!=13:
                raise ValueError("malformed shot check")
        if "PAIR5|" not in line:
            continue
        event=line.partition("PAIR5|")[2].strip().split("|")
        if pending is None:
            if required and event[3:4]==["shot"]:
                raise ValueError("missing shot check")
            continue
        if (len(event)!=12 or event[3]!="shot" or pending[:6]!=event[:3]+event[4:7]
                or not re.fullmatch("[1-9][0-9]{0,8}",event[0]) or int(event[0]) in checks):
            raise ValueError("unmatched shot check")
        checks[int(event[0])]=pending[6:]
        pending=None
    if pending is not None:
        raise ValueError("orphan shot check")
    return checks


def _shot_differences(health: str,delta: str,method: str,details: list[str]) -> tuple[int,...]:
    """返回与伤势、预览和选靶结果兼容的所有战力差，按升序排列。"""
    if len(details)!=7 or any(not re.fullmatch(r"-?[0-9]{1,5}",n) for n in details):
        raise ValueError("invalid shot numbers")
    own,ap,bp,aw,bw,expected,preview=map(int,details)
    if (not 1<=own<=100 or ap<=0 or ap-bp!=int(delta) or aw not in (0,1) or bw not in (0,1)):
        raise ValueError("invalid visible strength")
    def correction(hp: int) -> int:
        wound=wound_q8(hp)
        return ((wound+Q//2)//Q)*Q-wound
    da,db=aw*correction(own),bw*correction(int(health))
    q=int(delta)*Q+da-db
    candidates={q,q-Q*(da==Q//2)+Q*(db==Q//2)}
    matched: list[int]=[]
    for candidate in candidates:
        if abs(candidate)<=combat_table._BATTLE_LIMIT:
            middle=combat_table._battle_rolls(candidate)[6]
            if preview in (middle,min(int(health),middle)):
                matched.append(candidate)
    # Two saturated previews may have distinct raw damage, but identical
    # kill probability and effective damage for every possible roll.
    saturated=(len(matched)==2 and preview==100 and method=="single"
               and expected==min(matched) and expected>16*Q
               and all(min(combat_table._battle_rolls(v))>=int(health) for v in matched))
    nonlethal=(len(matched)==2 and method=="single" and expected==min(matched)
               and max(combat_table._battle_rolls(max(matched)))<int(health))
    if matched!=[expected] and not (saturated or nonlethal):
        raise ValueError("wrong or ambiguous shot preview")
    return tuple(sorted(matched))


def _shot(row: list[str], key: str, effect: str | None, last_shot: bool=False,
          details: list[str] | None=None) -> None:
    source,target,health,delta,freq,shooters,targets,method=row
    if (source!=key.split(",")[0] or not re.fullmatch(r"-?[0-9]{1,2}",delta)
            or any(not re.fullmatch(r"[0-9]{1,10}",field) for field in (source,target,health,freq,shooters,targets))
            or not 1<=int(health)<=100 or method not in ("learned","single","support","support_checked","last_shot")
            or min(int(shooters),int(targets))<1):
        raise ValueError("malformed ranged preview")
    differences=(_shot_differences(health,delta,method,details) if details is not None
                 else (int(delta)*Q,))
    q=differences[0]
    if method in ("support","support_checked") and ((shooters,targets)!=("1","2") or not -16*Q<=q<=10*Q):
        raise ValueError("outside support domain")
    if method=="last_shot" and (not last_shot or shooters!="1" or targets not in ("2","3")
                                or abs(q)>16*Q):
        raise ValueError("outside last-shot domain")
    if method=="learned" and (int(shooters) not in (2,3) or int(targets) not in (2,3)
                              or not -16*Q<=q<=10*Q):
        raise ValueError("outside model domain")
    counts=damage_counts(q) if details is None else combat_table._weighted(combat_table._battle_rolls(q))
    lethal=sum(n for hit,n in counts.items() if hit>=int(health))
    if int(freq)!=lethal:
        raise ValueError("incorrect damage frequency")
    if effect is None or (effect=="vacant" and lethal>0):
        return
    if not re.fullmatch(r"hp_[0-9]{1,2}",effect) or not 1<=int(effect[3:])<int(health):
        raise ValueError("invalid ranged observation")
    observed=int(health)-int(effect[3:])
    if observed not in counts and not any(observed in combat_table._battle_rolls(v) for v in differences[1:]):
        raise ValueError("observed damage outside supported distribution")


def _snapshot(row: list[str], multi: bool=False) -> dict[str,str]:
    if len(row)!=14 or not row[0].isdecimal() or not row[1].isdecimal() or int(row[1])<1:
        raise ValueError("invalid city")
    items = dict(tech=row[2],civic=row[6],unit=row[10])
    if any(not _name(k,v) and not (multi and k=="unit" and re.fullmatch(r"(?:BUILDING|DISTRICT)_[a-zA-Z0-9_]+",v))
           for k,v in items.items()):
        raise ValueError("invalid current item")
    for start in (3,7,11):
        if (any(not _NUMBER.fullmatch(v) for v in row[start:start+3])
                or float(row[start+1])<=0):
            raise ValueError("invalid numeric snapshot")
    return items


def _valid_deck(key: str,request: bool) -> bool:
    government,*slots=key.split(",")
    if government=="NONE":
        return not slots and not request
    if (not re.fullmatch(r"GOVERNMENT_[a-zA-Z0-9_]+",government)
            or len(slots)>32 or (request and (not slots or "EMPTY" in slots))):
        return False
    actions=[s for s in slots if s!="EMPTY"]
    return len(actions)==len(set(actions)) and all(re.fullmatch(r"POLICY_[a-zA-Z0-9_]+",s) for s in actions)


def inspect(lines: list[str], rounds: int) -> Audit:
    if type(rounds) is not int or not 1<=rounds<=10:
        raise ValueError("invalid round count")
    return _inspect(lines,rounds,None)


def inspect_long(lines: list[str], archive: Path) -> CampaignAudit:
    """只核验协议与所选包一致，日志和包均不能证明实机来源。"""
    with zipfile.ZipFile(archive) as z:
        header,_,body=z.read("PairTrial/PairTrial.lua").partition(b"\n")
        change=z.read("PairTrial/PairTrialChange.lua")
    digest=hashlib.sha256(body+b"\0"+change).hexdigest()
    config=re.match(rb"local trial=\{game=([0-9]+),map=([0-9]+),seat=0,edges=[^\n]+\n"
                    rb"trial\.rounds=([0-9]+)\ntrial\.campaign=true\ntrial\.choice=([0-9]+)\n",body)
    if header!=f'local longTrial="{digest}"'.encode() or not config or not 11<=int(config[3])<=150:
        raise ValueError("invalid long trial archive")
    session=[digest,*(value.decode("ascii") for value in config.groups())]
    model=re.search(rb"^local exploreWeights=(\{[-0-9,]+\})$",body,re.M)
    weights=list(map(int,model[1][1:-1].split(b","))) if model else None
    if weights is not None and len(weights)!=6:
        raise ValueError("invalid exploration inputs")
    model=re.search(rb"^local borderWeights=(\{[-0-9,]+\})$",body,re.M)
    border=list(map(int,model[1][1:-1].split(b","))) if model else None
    if border is not None and (len(border)!=8 or not weights):
        raise ValueError("invalid border inputs")
    model=re.search(rb"^local teamWeights=(\{[-0-9,]+\})$",body,re.M)
    team=list(map(int,model[1][1:-1].split(b","))) if model else None
    if team is not None and (not weights or len(team)!=6 or not any(team) or max(map(abs,team))>1024):
        raise ValueError("invalid team inputs")
    flags=body[config.end():]
    paired=re.findall(rb"^trial\.shotSeat=(.*)$",flags,re.M)
    if paired and (paired not in ([b"0"],[b"1"]) or b"\ntrial.lastShot=true\n" not in flags):
        raise ValueError("invalid last-shot seat")
    order=re.search(rb"^local orderWeights=\{([0-9,]+)\}$",body,re.M)
    promotions=list(map(int,order[1].split(b","))) if order else None
    if promotions is not None:
        order_literal(promotions)
    audit=_inspect(lines,int(config[3]),session,weights,border,flags.startswith(b"trial.reviewIdle=true\n"),
                   flags.startswith(b"trial.reviewIdle=true\ntrial.government=true\n"),team,promotions,
                   flags.startswith(b"trial.reviewIdle=true\ntrial.government=true\ntrial.counsel=true\n"),
                   b"\ntrial.lastShot=true\n" in flags,int(paired[0]) if paired else None,
                   b"\ntrial.study=true\n" in flags,b"\ntrial.people=true\n" in flags,contact_pack.embedded(body),
                   b"\ntrial.settler=true\n" in flags,formation_pack.embedded(body),veteran_pack.embedded(body),
                   upgrade_pack.embedded(body),_shot_checks(lines,b'"ShotCheck"' in body))
    if not isinstance(audit,CampaignAudit):
        raise ValueError("missing long trial")
    return audit


def _inspect(lines: list[str], rounds: int, session: list[str] | None, weights: list[int] | None=None,
             border: list[int] | None=None, review_idle: bool=False, government: bool=False,
             team: list[int] | None=None, promotions: list[int] | None=None, counsel: bool=False,
             last_shot: bool=False,shot_seat: int | None=None,study: bool=False,people: bool=False,
             contact_model: list[int] | None=None,settler: bool=False,formation: list[int] | None=None,
             veteran: str | None=None,upgrade: list[int] | None=None,
             checks: dict[int,list[str]] | None=None) -> Audit:
    if formation is not None and contact_model is None:
        raise ValueError("missing formation baseline")
    records: list[list[str]] = []
    if any("PAIR5|" in line for line in lines)!=(session is not None):
        raise ValueError("long trial requires matching archive")
    campaign=session is not None or any("PAIR4|" in line for line in lines)
    cards=campaign or any("PAIR3|" in line for line in lines)
    multi=cards or any("PAIR2|" in line for line in lines)
    prefix="PAIR5|" if session else "PAIR4|" if campaign else "PAIR3|" if cards else "PAIR2|" if multi else "PAIR1|"
    completed: dict[int,list[str]]={}
    for line in lines:
        if session and "PAIR4|" in line:
            raise ValueError("mixed session versions")
        if (multi and "PAIR1|" in line) or (cards and "PAIR2|" in line) or (campaign and "PAIR3|" in line):
            raise ValueError("mixed session versions")
        if prefix not in line:
            if session and line.startswith(("PairTrial: FinishedTech|","PairTrial: FinishedCivic|",
                                            "PairTrial: PairTrial completed\t")):
                completed.setdefault(len(records),[]).append(line)
            continue
        fields=line.partition(prefix)[2].strip().split("|")
        if (len(fields)<4 or fields[0]!=str(len(records)+1)
                or not re.fullmatch(r"[0-9]{1,8}",fields[1]) or fields[2] not in ("0","1")):
            raise ValueError("missing, repeated or malformed event")
        records.append(fields[1:])
    if not records:
        raise ValueError("no session")
    first=int(records[0][0])
    pos=0
    hands=0
    counts: Counter[str]=Counter()
    previous: dict[int,dict[str,str]]={}
    regimes: dict[int,str]={}
    levels: dict[int,int]={}
    cities: dict[int,str]={}
    locations: list[dict[str,tuple[str,str]]]=[{},{}]
    ledger=Ledger(locations)
    titles=[Titles(promotions),Titles(promotions)] if promotions else []
    strategic=session is not None or (campaign and any(row[2]=="research" for row in records))
    idle_setting: str | None=None
    charges: dict[tuple[int,str],int]={}
    position: dict[tuple[int,str],tuple[str,str]]={}
    visits: list[Counter[tuple[int,int]]]=[Counter(),Counter()]
    improved: set[tuple[str,str]]=set()
    allocated: set[tuple[str,str]]=set()
    plot_ids: set[str]=set()
    districts: set[tuple[int,str,str]]=set()
    beliefs: dict[int,str]={}
    promoted_units: set[tuple[int,int]]=set()
    upgraded_units: set[tuple[int,int]]=set()
    recruited: dict[str,tuple[int,str,str,str]]={}
    people_ids: set[str]=set()
    used_people: set[str]=set()
    people_classes: dict[str,str]={}
    guides: dict[str,str]={}
    last_era=[0,0]
    unchanged=unattributed=0

    def read(tag: str, length: int) -> list[str]:
        nonlocal pos
        if pos>=len(records):
            raise ValueError("incomplete handoff")
        turn,seat=first+hands//2,hands%2
        t,s,event,*args=records[pos]
        if (t,s,event)!=(str(turn),str(seat),tag) or len(args)!=length:
            raise ValueError(f"expected {tag} at event {pos+1}, received {event}")
        pos+=1
        return args

    def terminal() -> bool:
        return campaign and pos<len(records) and records[pos][2]=="terminal"

    def report(outstanding: str | None=None) -> CampaignAudit:
        winner: int | None=None
        victory: str | None=None
        if terminal():
            who,victory,action=read("terminal",3)
            if (who not in ("0","1") or not re.fullmatch("VICTORY_[A-Z0-9_]+",victory)
                    or (session and victory=="VICTORY_RELIGIOUS")
                    or action!=(outstanding or "-") or hands<2):
                raise ValueError("invalid terminal result")
            winner=int(who)
        if pos!=len(records):
            raise ValueError("trailing records")
        return CampaignAudit(first,hands//2,dict(counts),sum(counts.values()),hands,unchanged,unattributed,
                             ledger.capitals,ledger.all_held,winner,victory,outstanding,ledger.keep is not None)

    if session and read("session",5)!=session:
        raise ValueError("trial package mismatch")
    for _ in range(rounds*2):
        seat=hands%2
        ledger.defenses.clear()
        if terminal():
            return report()
        read("start",0)
        if terminal():
            return report()
        read("begin",0)
        if session and hands<2:
            civ,leader=read("identity",2)
            if not re.fullmatch("CIVILIZATION_[A-Za-z0-9_]+",civ) or not re.fullmatch("LEADER_[A-Za-z0-9_]+",leader):
                raise ValueError("invalid seat identity")
        inherited: dict[str,str]={}
        if strategic:
            tech,civic,setting=read("research",3)
            if setting not in ("on","off","unknown") or idle_setting not in (None,setting):
                raise ValueError("changed research settings")
            idle_setting=setting
            for kind,value in (("tech",tech),("civic",civic)):
                if value!="-":
                    if not _name(kind,value):
                        raise ValueError("invalid inherited research")
                    inherited[kind]=value
        selected: dict[str,str]={}
        placed_cost: dict[str,int]={}
        submitted: str | None=None
        adopted: str | None=None
        balance: int | None=None
        credited: dict[str,int]={}
        chosen: set[str]=set()
        quota=0
        owned=locations[seat]
        follow_contact: contact_pack.Positions | None=None
        upgrade_balance: tuple[str,str] | None=None
        partial=False
        while pos<len(records) and records[pos][2] in ("sent","preview","shot","siege","advance","intent",
                                                      "explore","team","search","contact","clash"):
            tag=records[pos][2]
            clash=read("clash",2) if tag=="clash" else None
            if clash and (not contact_model or not ledger.at_war or pos>=len(records) or records[pos][2]!="preview"):
                raise ValueError("unavailable contact order")
            contact=read("contact",4) if tag=="contact" else None
            explore=read(tag,3) if tag in ("explore","team","search") else None
            if (contact or explore) and (not weights or pos>=len(records) or records[pos][2]!="sent"):
                raise ValueError("unexpected exploration")
            intent=read("intent",6) if strategic and records[pos][2]=="intent" else None
            advance=read("advance",1) if campaign and pos<len(records) and records[pos][2]=="advance" else None
            siege=read("siege",6) if campaign and pos<len(records) and records[pos][2]=="siege" else None
            if pos>=len(records):
                raise ValueError("truncated preview")
            shot = read("shot",8) if records[pos][2]=="shot" else None
            details=checks.get(pos) if checks and shot else None
            if pos>=len(records):
                raise ValueError("truncated shot")
            preview = read("preview",6) if records[pos][2]=="preview" else None
            kind,key,goal=read("sent",3)
            if kind!="upgrade":
                upgrade_balance=None
            if contact and (not border or kind!="declare" or goal!="border"):
                raise ValueError("unexpected contact")
            if explore:
                action,factors,score=explore
                model=border if tag=="search" else team if tag=="team" else weights
                if (kind!="move" or goal!="-" or key!=action or not model
                        or (tag=="search" and not ledger.at_war)
                        or not re.fullmatch(r"(?:[0-9]{1,6},){5,7}[0-9]{1,6}",factors)):
                    raise ValueError("invalid exploration decision")
                values=list(map(int,factors.split(",")))
                caps=(6,12,18,9600,9600,6,1,6)[:len(model)]
                if (len(values)!=len(model) or any(x>cap for x,cap in zip(values,caps,strict=True))
                        or score!=str(sum(x*w for x,w in zip(values,model,strict=True)))):
                    raise ValueError("incorrect exploration score")
            if (intent is not None)!=(strategic and kind in ("tech","civic")):
                raise ValueError("missing or misplaced research intent")
            if intent:
                suggested,checked,need,total,first_node,remaining=intent
                if kind in inherited:
                    last=previous.get(seat,{}).get(kind)
                    # A boost may complete an unchanged head during this hand.
                    # Require both UI checks before intent, or a cleared head
                    # between sending and observing the scientist activation.
                    intent_pos=pos-2
                    t,s=records[intent_pos][:2]
                    proof=completed.get(intent_pos,[])
                    match=re.fullmatch(r"PairTrial: Finished(Tech|Civic)\|(\d+)\|([01])\|(\d+)\|\4\|true\|true",
                                       proof[0]) if len(proof)==2 and proof[0]==proof[1] else None
                    finished=bool(match and match.groups()[:3]==(kind.title(),t,s))
                    activation=records[intent_pos-3:intent_pos]
                    cleared=completed.get(intent_pos-2,[])
                    if (len(cleared)==1 and re.fullmatch(r"PairTrial: PairTrial completed\t"+kind+r"\t\d+",cleared[0])
                            and len(activation)==3 and activation[0][:4]==[t,s,"sent","activate"]
                            and activation[1][:3]==[t,s,"effect"] and activation[2][:4]==[t,s,"observed","activate"]):
                        finished=True
                    if (not review_idle or idle_setting!="on" or not last or key in (last,inherited[kind])
                            or (last==inherited[kind] and not finished)):
                        raise ValueError("invalid inherited research replacement")
                if (not _name(kind,suggested) or checked!=goal or first_node!=key
                        or not re.fullmatch("[1-9][0-9]{0,5}",need)
                        or not _NUMBER.fullmatch(total) or not _NUMBER.fullmatch(remaining)
                        or not 0<float(remaining)<=float(total)):
                    raise ValueError("invalid research intent")
            if ledger.keep and kind!="keep":
                raise ValueError("capture not retained")
            if advance and (kind!="move" or goal!="-" or not ledger.at_war or
                            not re.fullmatch(r"(?:[0-9]{1,10},){3}[1-9][0-9]*",advance[0])):
                raise ValueError("invalid advance")
            if (kind in ("assault","shell"))!=(siege is not None):
                raise ValueError("missing or orphan siege preview")
            if (kind=="ranged")!=(shot is not None):
                raise ValueError("missing or orphan ranged preview")
            if shot:
                if shot_seat is not None and not ledger.at_war:
                    raise ValueError("paired shot before declaration")
                uses_last=last_shot and shot_seat in (None,seat)
                if shot[-1] in ("support","support_checked") and (not campaign or not ledger.at_war):
                    raise ValueError("invalid support session")
                if session and terminal():
                    if not _action(kind,key,goal):
                        raise ValueError("invalid ranged action")
                    _shot(shot,key,None,uses_last,details)
                    return report(kind)
                _shot(shot,key,read("effect",1)[0],uses_last,details)
            if (kind=="melee")!=(preview is not None):
                raise ValueError("missing or orphan combat preview")
            if preview is not None:
                if clash and contact_model:
                    count=clash[1].count("/")+1
                    if count>=3:
                        partial=count==3
                    model=formation if partial and formation is not None else contact_model
                    follow_contact=contact_pack.audit(clash,model,key,preview,follow_contact)
                else:
                    follow_contact=None
                if (any(not re.fullmatch(r"[0-9]{1,10}",x) for x in preview)
                        or preview[0]!=key.split(",")[0] or int(preview[4])+int(preview[5])>2**32
                        or int(preview[4])<int(preview[5])):
                    raise ValueError("bad melee preview")
                if session and terminal():
                    if not _action(kind,key,goal):
                        raise ValueError("invalid melee action")
                    return report(kind)
                outcome=read("effect",1)[0]
                if outcome!="damage":
                    follow_contact=None
                if outcome not in ("damage","advanced","attacker_missing"):
                    raise ValueError("unsupported observed melee outcome")
            if siege:
                if not _action("move",key,goal):
                    raise ValueError("invalid siege command")
                site=ledger.preview(seat,key,siege)
                if terminal():
                    return report(kind)
                ledger.effect(seat,kind,site,siege,read("effect",1)[0])
            elif campaign and kind=="declare":
                if contact:
                    ledger.border(seat,key,contact)
                elif goal=="-":
                    ledger.declare(seat,key)
                else:
                    raise ValueError("missing contact")
                if session and terminal():
                    return report(kind)
                if read("effect",1)!=["war"]:
                    raise ValueError("unconfirmed war")
            elif campaign and kind=="keep":
                if goal!="-" or key!=ledger.keep:
                    raise ValueError("wrong city")
                if terminal():
                    return report(kind)
                if read("effect",1)!=["kept"]:
                    raise ValueError("missing retention")
                ledger.retain(seat,key,first+hands//2)
            elif multi and kind=="district":
                if (not re.fullmatch(r"[0-9]{1,10},DISTRICT_[a-zA-Z0-9_]+,[0-9]{1,6},[0-9]{1,6}",key)
                        or not re.fullmatch(r"[0-9]{1,10},[0-9]{1,10},[0-9]{1,6},[1-9][0-9]{0,8}",goal)):
                    raise ValueError("invalid placement")
                cid,name,x,y=key.split(",")
                plot=goal.split(",")[0]
                if (cid not in owned or cid in selected or (seat,cid,name) in districts
                        or (x,y) in allocated or (x,y) in improved or plot in plot_ids
                        or any((x,y) in d.values() for d in locations)):
                    raise ValueError("unavailable site or city")
                if session and terminal():
                    return report(kind)
                effect=read("effect",1)[0]
                if not re.fullmatch(r"placed,"+plot+r",[1-9][0-9]{0,8}",effect):
                    raise ValueError("placement feedback mismatch")
                placed_cost[cid]=int(effect.split(",")[2])
                selected[cid]=name
                allocated.add((x,y))
                plot_ids.add(plot)
                districts.add((seat,cid,name))
            elif multi and kind=="improve":
                if goal!="-" or not re.fullmatch(r"(?:[0-9]{1,10},){3}[1-9][0-9]?,IMPROVEMENT_[A-Z_]+",key):
                    raise ValueError("invalid improvement")
                unit,x,y,before,name=key.split(",")
                n=int(before)
                if (name.removeprefix("IMPROVEMENT_") not in LAND or (x,y) in improved or (x,y) in allocated
                        or position.get((seat,unit),(x,y))!=(x,y)
                        or charges.get((seat,unit),n)!=n or any((x,y) in d.values() for d in locations)):
                    raise ValueError("invalid site or builder charges")
                if session and terminal():
                    return report(kind)
                if read("effect",1)!=["consumed" if n==1 else f"charges_{n-1}"]:
                    raise ValueError("missing improvement feedback")
                charges[seat,unit]=n-1
                position[seat,unit]=(x,y)
                improved.add((x,y))
            elif session and settler and kind=="move" and goal.startswith("site,"):
                _site_step(key,goal,visits[seat])
            elif session and people and kind=="move" and goal.startswith("campus,"):
                if (not _action(kind,key,"-") or
                        not re.fullmatch(r"campus(?:,(?:0|[1-9][0-9]{0,8})){3},[1-9][0-9]{0,5}",goal)):
                    raise ValueError("invalid campus route")
                unit,ox,oy,x,y=key.split(",")
                _,index,tx,ty,distance=goal.split(",")
                person=next((name for name,info in recruited.items() if info[3]==index),None)
                if (not person or person in used_people or recruited[person][:2]!=(seat,"GREAT_PERSON_CLASS_SCIENTIST")
                        or guides.get(index,unit)!=unit or position.get((seat,unit),(ox,oy))!=(ox,oy)
                        or (distance=="1")!=((tx,ty)==(x,y)) or (ox,oy)==(tx,ty)):
                    raise ValueError("inconsistent campus route")
                guides[index]=unit
                position[seat,unit]=(x,y)
            elif multi and kind=="move" and goal!="-":
                if (not _action(kind,key,"-") or
                        not re.fullmatch(r"[0-9]{1,10},(?:[1-9]|10),[1-9][0-9]?,[0-9]{1,10}",goal)):
                    raise ValueError("invalid route")
                uid,ox,oy,x,y=key.split(",")
                target,count,remaining,raw=goal.split(",")
                if (charges.setdefault((seat,uid),int(remaining))!=int(remaining)
                        or position.get((seat,uid),(ox,oy))!=(ox,oy)
                        or (count=="1" and target!=raw)):
                    raise ValueError("route inconsistent with builder")
                position[seat,uid]=(x,y)
            elif session and people and kind=="recruit":
                if (not owned or key in recruited or not re.fullmatch(r"GREAT_PERSON_INDIVIDUAL_[A-Za-z0-9_]+",key)
                        or not re.fullmatch(r"GREAT_PERSON_CLASS_[A-Za-z0-9_]+(?:,(?:0|[1-9][0-9]{0,8})){2},"
                                            r"(?:0|[1-9][0-9]{0,7})(?:\.[0-9]{1,12})?(?:,[1-9][0-9]{0,4}){2}",goal)):
                    raise ValueError("invalid great person selection")
                group,category,index,price,slot,size=goal.split(",")
                if (index in people_ids or int(slot)!=1+(int(session[4])+seat)%int(size)
                        or people_classes.get(category,group)!=group
                        or (category not in people_classes and group in people_classes.values())):
                    raise ValueError("inconsistent great person menu")
                if terminal():
                    return report(kind)
                if read("effect",1)!=[f"{seat},{category},{index},{first+hands//2}"]:
                    raise ValueError("unconfirmed great person")
                recruited[key]=(seat,group,category,index)
                people_classes[category]=group
                people_ids.add(index)
            elif session and people and kind=="activate":
                if (not owned or key in used_people
                        or not re.fullmatch(r"(?:0|[1-9][0-9]{0,9})(?:,(?:0|[1-9][0-9]{0,8})){4}",goal)):
                    raise ValueError("invalid activation")
                unit,x,y,category,index=goal.split(",")
                if (recruited.get(key)!=(seat,"GREAT_PERSON_CLASS_SCIENTIST",category,index)
                        or guides.get(index,unit)!=unit
                        or position.get((seat,unit),(x,y))!=(x,y)):
                    raise ValueError("incorrect scientist")
                if terminal():
                    return report(kind)
                if read("effect",1)!=[f"{seat},{unit},{category},{index}"]:
                    raise ValueError("unconfirmed activation")
                used_people.add(key)
            elif session and upgrade and kind=="upgrade":
                unit_id,effect=upgrade_pack.audit(upgrade,key,goal)
                gold,_,stock,_=goal.split("/",1)[0].split(",")
                if upgrade_balance is not None and upgrade_balance!=(gold,stock):
                    raise ValueError("discontinuous upgrade balance")
                if not owned or (seat,unit_id) in upgraded_units:
                    raise ValueError("unexpected repeated upgrade")
                if terminal():
                    return report(kind)
                if read("effect",1)!=[effect]:
                    raise ValueError("unit or payment mismatch")
                upgraded_units.add((seat,unit_id))
                _,_,gold,stock=effect.split(",")
                upgrade_balance=(gold,stock)
            elif session and veteran and kind=="veteran":
                unit_id,effect=veteran_pack.audit(veteran,key,goal)
                if not ledger.at_war or not owned or (seat,unit_id) in promoted_units:
                    raise ValueError("unexpected warrior promotion")
                if terminal():
                    return report(kind)
                if read("effect",1)!=[effect]:
                    raise ValueError("missing promotion or healing")
                promoted_units.add((seat,unit_id))
            elif session and counsel and kind=="envoy":
                if (not owned or not re.fullmatch("[1-9][0-9]{0,4}",key) or int(key)<2
                        or not re.fullmatch(r"[1-9][0-9]{0,5},(?:0|[1-9][0-9]{0,5})(?:,[1-9][0-9]{0,5}){2}",goal)):
                    raise ValueError("invalid envoy target")
                left,before,slot,size=map(int,goal.split(","))
                if (balance not in (None,left) or credited.get(key,before)!=before
                        or slot!=1+(int(session[4])+seat+left)%size):
                    raise ValueError("inconsistent envoy selection")
                if terminal():
                    return report(kind)
                effect=read("effect",1)[0]
                if not re.fullmatch(r"(?:0|[1-9][0-9]{0,5}),[1-9][0-9]{0,5}",effect):
                    raise ValueError("invalid envoy effect")
                balance,credited[key]=map(int,effect.split(","))
                if balance!=left-1 or credited[key]<=before:
                    raise ValueError("unconfirmed envoy")
            elif session and counsel and kind=="dedicate":
                if (hands<2 or not owned or key in chosen or not re.fullmatch(r"COMMEMORATION_[a-zA-Z0-9_]+",key)
                        or not re.fullmatch(r"[1-9][0-9]{0,4}(?:,[1-9][0-9]{0,4}){4}",goal)):
                    raise ValueError("invalid dedication")
                era,index,allowed,slot,size=map(int,goal.split(","))
                if (index!=len(chosen)+1 or not index<=allowed<=size+len(chosen)
                        or slot!=1+(int(session[4])+seat)%size or quota not in (0,allowed)
                        or (era!=last_era[seat] if chosen else era<=last_era[seat])):
                    raise ValueError("inconsistent dedication selection")
                if terminal():
                    return report(kind)
                last_era[seat],quota=era,allowed
                chosen.add(key)
            elif session and kind=="pantheon":
                if (seat in beliefs or key in beliefs.values() or not owned
                        or not re.fullmatch("BELIEF_[A-Za-z0-9_]+",key)
                        or not re.fullmatch(r"(?:normal|no_wait),[1-9][0-9]{0,4},[1-9][0-9]{0,4}",goal)):
                    raise ValueError("invalid pantheon")
                _,slot,size=goal.split(",")
                if int(slot)!=1+(int(session[4])+seat)%int(size):
                    raise ValueError("invalid belief selection")
                if terminal():
                    return report(kind)
                beliefs[seat]=key
            elif session and titles and kind in ("appoint","assign","promote"):
                titles[seat].check(kind,key,goal,owned)
                if terminal():
                    return report(kind)
            elif session and government and kind=="government":
                if (submitted or adopted or not owned or not re.fullmatch(r"GOVERNMENT_[a-zA-Z0-9_]+",key)
                        or not re.fullmatch(r"(?:NONE|GOVERNMENT_[a-zA-Z0-9_]+),(?:-1|[0-4]),[0-4],[1-9][0-9]?,[1-9][0-9]?",goal)):
                    raise ValueError("invalid government change")
                old,low,high,slot,size=goal.split(",")
                if (old==key or int(high)<=int(low) or (old=="NONE")!=(low=="-1")
                        or (old=="GOVERNMENT_CHIEFDOM")!=(low=="0") or (key=="GOVERNMENT_CHIEFDOM")!=(high=="0")
                        or regimes.get(seat,old) not in (old,"NONE") or levels.get(seat,int(low))!=int(low)
                        or int(slot)!=1+(int(session[4])+seat)%int(size)):
                    raise ValueError("inconsistent government selection")
                if terminal():
                    return report(kind)
                adopted=key
                levels[seat]=int(high)
            elif cards and kind=="cards":
                if submitted or goal not in ("fill","learned","corrected") or not _valid_deck(key,True):
                    raise ValueError("invalid policy change")
                submitted=key
            elif multi and kind in ("found","settle"):
                if not _action("skip",key,goal) or (kind=="found")!=bool(not owned):
                    raise ValueError("invalid settlement")
                if session and terminal() and kind=="settle":
                    return report(kind)
                cid,x,y=read("founded",3)
                if (not re.fullmatch(r"0|[1-9][0-9]{0,9}",cid) or cid in owned
                        or [x,y]!=key.split(",")[-2:] or (x,y) in allocated
                        or any((x,y) in d.values() for d in locations)):
                    raise ValueError("invalid new city")
                owned[cid]=(x,y)
                if campaign:
                    ledger.found(seat,(x,y),kind=="found")
            elif multi and kind=="build":
                cid,_,item=key.partition(",")
                if (cid not in owned or cid in selected
                        or (goal!="-" and (not study or ledger.at_war))
                        or not re.fullmatch(r"(?:UNIT|BUILDING)_[a-zA-Z0-9_]+",item)):
                    raise ValueError("invalid production order")
                if goal!="-":
                    scientist="GREAT_PERSON_INDIVIDUAL_HYPATIA"
                    check_plan(item,goal,len(owned),hypatia=scientist in used_people and recruited[scientist][0]==seat)
                selected[cid]=item
            elif not _action(kind,key,goal) or (multi and kind=="unit"):
                raise ValueError("invalid action")
            if session and terminal() and kind in ("move","skip","cards","build","tech","civic"):
                return report(kind)
            if read("observed",2)!=[kind,key]:
                raise ValueError("unmatched action")
            if settler and kind=="move":
                x_dest,y_dest=map(int,key.split(",")[-2:])
                visits[seat][x_dest,y_dest]+=1
            if hands<2 and not selected and kind!="found":
                raise ValueError("expected settlement first")
            if kind in _ITEM or kind=="found":
                if kind in selected or (kind=="found" and hands>=2):
                    raise ValueError("duplicate city or research action")
                selected[kind]=key
            counts[kind]+=1
        if terminal():
            return report()
        if ledger.keep:
            raise ValueError("outstanding retention")
        if len(chosen)!=quota:
            raise ValueError("incomplete dedications")
        if hands<2 and "found" not in selected:
            raise ValueError("missing initial settlement")
        if cards:
            deck=read("deck",1)[0]
            if not _valid_deck(deck,False) or (submitted and submitted!=deck):
                raise ValueError("missing or changed policy slots")
            if government:
                regime=deck.split(",",1)[0]
                if adopted and (regime!=adopted or not _valid_deck(deck,True)):
                    raise ValueError("unconfirmed government deck")
                if not adopted and regimes.get(seat,regime) not in ("NONE",regime):
                    raise ValueError("unexplained government change")
                regimes[seat]=regime
        row=read("snapshot",14)
        items=_snapshot(row,multi)
        if strategic:
            for kind in ("tech","civic"):
                if items[kind]!=selected.get(kind,inherited.get(kind)):
                    raise ValueError("unexplained research change")
        if multi:
            names=sorted(owned,key=int)
            for i,cid in enumerate(names):
                other=row if i==0 else read("snapshot",14)
                city_items=_snapshot(other,True)
                if cid in placed_cost and float(other[12])!=placed_cost[cid]:
                    raise ValueError("district cost changed within hand")
                if other[0]!=cid or other[2:10]!=row[2:10]:
                    raise ValueError("city missing or inconsistent research")
                items[cid]=city_items["unit"]
            del items["unit"]
        elif cities.setdefault(seat,row[0])!=row[0]:
            raise ValueError("city changed")
        for kind,key in items.items():
            if kind in selected:
                if selected[kind]!=key:
                    raise ValueError("queue or research changed after acknowledgement")
            elif previous.get(seat,{}).get(kind)==key:
                unchanged+=1
            else:
                unattributed+=1
        previous[seat]=items
        read("end_requested",0)
        hands+=1
    if terminal():
        return report()
    read("cutoff" if session else "complete",0)
    if campaign:
        return report()
    if pos!=len(records):
        raise ValueError("trailing records")
    return Audit(first,rounds,dict(counts),sum(counts.values()),hands,unchanged,unattributed)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log",type=Path)
    limits=parser.add_mutually_exclusive_group(required=True)
    limits.add_argument("--rounds",type=int)
    limits.add_argument("--long-archive",type=Path,help="校验长局脚本摘要、种子和回合上限")
    args=parser.parse_args()
    try:
        lines=args.log.read_text(encoding="utf-8-sig").splitlines()
        audit=inspect_long(lines,args.long_archive) if args.long_archive else inspect(lines,args.rounds)
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:
        parser.error(str(exc))
    extra: dict[str,str]={}
    if args.long_archive and isinstance(audit,CampaignAudit):
        extra["end"]="cutoff" if audit.victory is None else "terminal"
        extra["source"]="simulated" if "SIMULATED_API_ONLY" in lines else "unverified"
    print(json.dumps(dict(scope="protocol-only",**extra,**asdict(audit))))
