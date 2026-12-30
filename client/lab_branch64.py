"""仅为 63b 的固定存档实验生成提前招募和可见邻城候选。"""
import hashlib
from pathlib import Path

from client.lab_branch94 import CLIENT, _once
from client.lab_branch130 import _resume130


def _schedule(code: bytes) -> bytes:
    """早期机会和回合末强制提示共用选择、资格、确认与归属逻辑。"""
    code=_once(code,b"""local function recruit(blocker)
    if not blocker or blocker~=EndTurnBlockingTypes.ENDTURN_BLOCKING_CLAIM_GREAT_PERSON then return false end""",
               b"""local function recruit(blocker,early)
    if pending then return false end
    if not early and (not blocker or blocker~=EndTurnBlockingTypes.ENDTURN_BLOCKING_CLAIM_GREAT_PERSON) then
        return false
    end""")
    code=_once(code,b"    local a,first=selectRecruit()",b"""    local a,first=selectRecruit()
    if early and not a and first=="empty" then return false end""")
    code=_once(code,b'if NotificationManager.GetFirstEndTurnBlocking(trial.seat)~=blocker then return refuse("blocker") end',
               b'if not early and NotificationManager.GetFirstEndTurnBlocking(trial.seat)~=blocker then return refuse("blocker") end')
    return code


def _civilian(code: bytes) -> bytes:
    return _once(code,b'''    local kind=GameInfo.Units[u:GetUnitType()].UnitType
    return (kind=="UNIT_SETTLER" or kind=="UNIT_BUILDER") and ready(u,seat)''',b'''    local row=GameInfo.Units[u:GetUnitType()]
    if row.Domain~="DOMAIN_LAND" or row.FormationClass~="FORMATION_CLASS_CIVILIAN" or not ready(u,seat) then
        return false
    end
    if row.UnitType=="UNIT_SETTLER" or row.UnitType=="UNIT_BUILDER" then return true end
    local person=u.GetGreatPerson and u:GetGreatPerson()
    local info=person and GameInfo.GreatPersonIndividuals[person:GetIndividual()]
    local class=info and GameInfo.GreatPersonClasses[info.GreatPersonClassType]
    return class and class.UnitType==row.UnitType''')


def _siege(code: bytes) -> bytes:
    marker=b"local function attack(p)"
    code=_once(code,marker,b'''-- A visible adjacent city can be clicked even when the overlay omits it.
-- No terrain in fog, no extension to distant targets or to field combat.
local function cityTargets(u)
    local ids={}
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local t=Map.GetAdjacentPlot(u:GetX(),u:GetY(),d)
        if t and visibleCity(t:GetX(),t:GetY()) then ids[#ids+1]=t:GetIndex() end
    end
    return ids
end

'''+marker)
    code=_once(code,b"else ids=UnitManager.GetReachableTargets(u) or {} end",b"else ids=cityTargets(u) end")
    return _once(code,b"for _,id in ipairs(UnitManager.GetReachableTargets(u) or {}) do",
                 b"for _,id in ipairs(cityTargets(u)) do")


def _unstack(code: bytes) -> bytes:
    """同类叠位且无法跳过时，允许普通陆地平民使用已核实的安全出口。"""
    code=_once(code,b'    if row.FormationClass=="FORMATION_CLASS_CIVILIAN" and safe and u.GetGreatPerson then',
               b'''    local civilian=row.FormationClass=="FORMATION_CLASS_CIVILIAN" and safe~=nil
    local worker=civilian and (row.UnitType=="UNIT_SETTLER" or row.UnitType=="UNIT_BUILDER")
    if civilian and not worker then
        if not u.GetGreatPerson then return end''')
    code=_once(code,b"(not person and row.FormationClass~=",b"(not civilian and row.FormationClass~=")
    code=_once(code,b"if person and not safe(x,y)",b"if civilian and not safe(x,y)")
    return _once(code,b"local allowedClass=person and",b"local allowedClass=civilian and")


def _resume64(game: Path,*,workers: bool=True) -> dict[str,bytes]:
    files=_resume130(game)
    original=files["PairTrial.lua"]
    if hashlib.sha256(original).hexdigest()!="578f47601c4a4f2c86dac663322309c29fcf561484c29fdd7ebcd299d135bb51":
        raise ValueError("changed reference experiment")
    files["PairTrial.lua"]=_orders64(original,workers=workers)
    return files


def _orders64(original: bytes,*,workers: bool) -> bytes:
    body=original.partition(b"\n")[2]
    for name,edit in (("duo_people.lua",_schedule),("lab_clear_exit.lua",_civilian)):
        module=(CLIENT/name).read_bytes()
        body=_once(body,module,edit(module))
    if workers:
        scout=(CLIENT/"duo_scout.lua").read_bytes()
        body=_once(body,scout,_unstack(scout))
    marker=b"    expected.cleared=expected.cleared or {}"
    body=_once(body,marker,b'''    if not expected.recruitChecked then
        if people.recruit(nil,true) then return end
        expected.recruitChecked=true
    end
'''+marker)
    start=body.index(b"local campaign=(function()")
    end=body.index(b"return {start=start,close=close,terminal=terminal",start)
    body=body[:start]+_siege(body[start:end])+body[end:]
    return f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body
