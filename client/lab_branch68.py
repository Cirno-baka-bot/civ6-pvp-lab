"""核查第 173 回合本席城市生产和通知。"""
import hashlib
from pathlib import Path

from client.lab_branch94 import CLIENT, _once
from client.lab_branch173 import _base173, _probe173
from client.lab_land67 import _candidate


def _seal(body: bytes) -> bytes:
    return f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body


def _probe68(game: Path) -> dict[str,bytes]:
    files=_probe173(game)
    body=files["PairTrial.lua"].partition(b"\n")[2]
    body=_once(body,(CLIENT/"lab_queue66.lua").read_bytes(),(CLIENT/"lab_production68.lua").read_bytes())
    body=_once(body,b'local ok=inspect(p,expected.samples)',b'''local ran,ok=pcall(inspect,p,expected.samples)
        if not ran or ok~=true then
            print("ProductionError68",tostring(ok))
            return finish("refuse|probe_error")
        end''')
    files["PairTrial.lua"]=_seal(body)
    return files


def _queues(body: bytes) -> bytes:
    body=_once(body,b'        if (size==0)~=(h==0) or size<0 then return nil,"queue_shape" end',
               b'''        local done
        if size>0 and h==0 then
            local row=completed68(c,q)
            if row then done=row.Hash end
        end
        if size<0 or ((size==0)~=(h==0) and not done) then return nil,"queue_shape" end''')
    body=_once(body,b"if h~=heads[id].hash or size~=heads[id].size then",
               b"if done~=heads[id].done or h~=heads[id].hash or size~=heads[id].size then")
    body=_once(body,b"heads[id]={size=size,hash=h}",b"""heads[id]={size=size,hash=h,done=done}
            if done then print(table.concat({"Job68",trial.turn,trial.seat,id,done},"|")) end""")
    return _once(body,b"if q:GetSize()>0 then\n            local row=GameInfo.Units[q:GetCurrentProductionTypeHash()]",
                 b"if q:GetSize()>0 and q:GetCurrentProductionTypeHash()~=0 then\n            local row=GameInfo.Units[q:GetCurrentProductionTypeHash()]")


def _resume68(game: Path) -> dict[str,bytes]:
    files=_base173(game)
    files["PairTrial.lua"]=_production(files["PairTrial.lua"])
    return files


def _production(original: bytes) -> bytes:
    script=_candidate(original,(CLIENT.parent/"runs/land-review-67.json").read_bytes())
    body=_queues(script.partition(b"\n")[2])
    marker=b"local empire=(function()"
    body=_once(body,marker,(CLIENT/"lab_completed68.lua").read_bytes()+b"\n"+marker)
    marker=b"local u,b=GameInfo.Units[h],GameInfo.Buildings[h]"
    body=_once(body,marker,b"if h==0 then return nil end\n        "+marker)
    body=_once(body,b"""    local unit=GameInfo.Units[hash]
    local item,progress,cost
    if unit then""",b"""    local unit=hash~=0 and GameInfo.Units[hash]
    local item,progress,cost
    if hash==0 then
        local b
        b,progress,cost=completed68(city,q)
        if not b then return nil end
        item=b.BuildingType
        print(table.concat({"Completed68",trial.turn,trial.seat,city:GetID(),item,progress,cost},"|"))
    elseif unit then""")
    marker=b'        return finish("refuse|blocker")'
    body=_once(body,marker,b'''        if blocker==EndTurnBlockingTypes.ENDTURN_BLOCKING_PRODUCTION then
            local note=NotificationManager.FindEndTurnBlocking(blocker,trial.seat)
            if note and note:GetPlayerID()==trial.seat and note:IsTargetValid() then
                local owner,id,kind=note:GetTarget()
                print(table.concat({"Pending68",trial.turn,trial.seat,owner,id,kind},"|"))
            end
        end
'''+marker)
    return _seal(body)


def _prompt(body: bytes) -> bytes:
    marker=b"local function read(p,known,heads)"
    body=_once(body,marker,(CLIENT/"lab_prompt68.lua").read_bytes()+b"\n"+marker)
    body=_once(body,b"        if q:GetSize()==0 then\n            local menu={}",
               b"""        local completed=requested68(c,q)
        if q:GetSize()==0 or completed then
            local menu={}""")
    body=_once(body,b"unitItem=unit,turns=turns,expand=item==",
               b"completed=completed,unitItem=unit,turns=turns,expand=item==")
    body=_once(body,b"if districts and (explore or not p:GetDiplomacy()",
               b"if not completed and districts and (explore or not p:GetDiplomacy()")
    marker=b"                local turns=q:GetTurnsLeft(row.Hash)"
    body=_once(body,marker,marker+b'''
                if completed then
                    print(table.concat({"Menu68",trial.turn,trial.seat,c:GetID(),row.Hash,tostring(turns)},"|"))
                end''')
    body=_once(body,b"if not gate() or city:GetOwner()~=trial.seat or q:GetSize()~=0 or q:GetCurrentProductionTypeHash()~=0",
               b"""if not gate() or city:GetOwner()~=trial.seat or q:GetCurrentProductionTypeHash()~=0
        or (not a.completed and q:GetSize()~=0)
        or (a.completed and (a.hash==a.completed or requested68(city,q)~=a.completed
            or not heads[a.city] or heads[a.city].done~=a.completed))""")
    body=_once(body,b"    CityManager.RequestOperation(city,k.BUILD,{[param]=a.hash,[k.PARAM_INSERT_MODE]=k.VALUE_APPEND})",
               b'''    local params={[param]=a.hash,[k.PARAM_INSERT_MODE]=k.VALUE_APPEND}
    if a.completed then
        params[k.PARAM_INSERT_MODE]=k.VALUE_REPLACE_AT
        params[k.PARAM_QUEUE_DESTINATION_LOCATION]=0
        print(table.concat({"Next68",trial.turn,trial.seat,a.city,a.completed,a.hash,a.key},"|"))
    end
    CityManager.RequestOperation(city,k.BUILD,params)''')
    marker=b"    local q=c:GetBuildQueue()\n    if q:GetSize()==0 then return false end\n    if q:GetSize()~=1 or q:GetCurrentProductionTypeHash()~=pending.hash then return nil end"
    return _once(body,marker,b"""    local q=c:GetBuildQueue()
    if pending.completed and q:GetCurrentProductionTypeHash()==0 and q:GetSize()==1 then
        local row=completed68(c,q)
        if row and row.Hash==pending.completed then return false end
        return nil
    end
    if q:GetSize()==0 then return false end
    if q:GetSize()~=1 or q:GetCurrentProductionTypeHash()~=pending.hash then return nil end""")


def _resume68c(game: Path) -> dict[str,bytes]:
    files=_resume68(game)
    files["PairTrial.lua"]=_seal(_prompt(files["PairTrial.lua"].partition(b"\n")[2]))
    return files


def _stalled(body: bytes) -> bytes:
    """工期为 -1 时保持该读数，不把它传给要求正工期的抽样器。"""
    body=_once(body,b"    local best,menus=nil,{}",b"    local best,menus,paused=nil,{},nil")
    marker=b'                if type(turns)~="number" or turns<1 then return end'
    body=_once(body,marker,b'''                if turns==-1 and completed and not unit and c:GetYield(YieldTypes.PRODUCTION)==0 then
                    local left=q:GetBuildingCost(row.Index)-q:GetBuildingProgress(row.Index)
                    if left>0 and (not paused or left<paused.remaining
                        or (left==paused.remaining and row.BuildingType<paused.row.BuildingType)) then
                        paused={kind="build",city=c:GetID(),key=c:GetID()..","..row.BuildingType,
                            completed=completed,unitItem=false,row=row,hash=row.Hash,turns=-1,remaining=left}
                    end
                end
'''+marker)
    marker=b'    if #menus>0 and not best then return nil,"no_production" end'
    body=_once(body,marker,b'    if paused and not best and #menus==1 then return paused end\n'+marker)
    marker=b'        or (a.forecast and not study.recheck(p,view,a))'
    body=_once(body,marker,b'''        or (a.remaining and (city:GetYield(YieldTypes.PRODUCTION)~=0 or a.turns~=-1
            or q:GetBuildingCost(a.row.Index)-q:GetBuildingProgress(a.row.Index)~=a.remaining))
'''+marker)
    marker=b'    if a.completed then\n        params[k.PARAM_INSERT_MODE]'
    return _once(body,marker,b'''    if a.remaining then
        print(table.concat({"Paused68",trial.turn,trial.seat,a.city,a.hash,a.turns,a.remaining},"|"))
    end
'''+marker)


def _resume68d(game: Path) -> dict[str,bytes]:
    files=_resume68c(game)
    files["PairTrial.lua"]=_seal(_stalled(files["PairTrial.lua"].partition(b"\n")[2]))
    return files
