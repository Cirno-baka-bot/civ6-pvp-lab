-- Engine objects, unlocks and outcomes are controlled. UI functions can come from the local installation.
return function(play,own,order,unit,k,members,mode,rows)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local add=dofile((arg[7]:gsub("test_government%.lua$","test_cards.lua")))(play,own,order,unit,k,members,mode,true)
    add("POLICY_CHARISMATIC_LEADER","SLOT_DIPLOMATIC")
    GameInfo.GovernmentSlots[4]={GovernmentSlotType="SLOT_DIPLOMATIC"}
    local list={}
    for i,key in ipairs({"CHIEFDOM","AUTOCRACY","OLIGARCHY","CLASSICAL_REPUBLIC","MONARCHY"}) do
        local r={Index=i,Hash=500+i,GovernmentType="GOVERNMENT_"..key}
        if i>1 then r.Tier=i==5 and "Tier2" or "Tier1" end
        list[i],list[r.GovernmentType]=r,r
    end
    GameInfo.Governments=setmetatable(list,{__call=rows(list)})
    GameInfo.GovernmentTiers={Tier1={Sorting=1},Tier2={Sorting=2}}
    Game.GetReligion=k({})
    local calls,changes,done,reviews=0,0,false,0
    local native={}
    if GovernmentSource~="" then
        for code in (GovernmentSource.."\n--NEXT--\n"):gmatch("(.-)\n%-%-NEXT%-%-\n") do native[#native+1]=code end
        assert(#native==2)
    end
    local function checkUI(c,row,clear,additions)
        for _,code in ipairs(native) do
            local request,clicked=false,false
            local fake=setmetatable({}, {__index=c})
            function fake:RequestChangeGovernment(h)
                assert(h==row.Hash and not request)
                request=true
                return true
            end
            function fake:RequestPolicyChanges(a,b)
                assert(not request and #a==#clear)
                local seen={}
                for _,slot in ipairs(a) do
                    assert(not seen[slot] and b[slot]==additions[slot] and b[slot]~=nil)
                    seen[slot]=true
                end
                request=true
            end
            local popup={AddText=k(nil),AddCancelButton=k(nil),Open=k(nil),AddConfirmButton=function(_,_,fn)
                assert(fn);clicked=true;fn()
            end}
            local env={table=table,pairs=pairs,Players={[seat()]={GetCulture=k(fake)}},
                Game=Game,GameInfo=GameInfo,m_ePlayer=seat(),m_isLocalPlayerTurn=true,
                UI={PlaySound=k(nil)},g_kGovernments=list,g_kCurrentGovernment=list[1],
                PopupDialogInGame={new=k(popup)},RealizeGovernmentsPage=k(nil),RealizeTabs=k(nil),
                m_tabs={SelectTab=k(nil)},ShouldConfirmChanges=k(false),Close=k(nil),
                Controls={ConfirmPolicies={IsDisabled=k(false),SetDisabled=k(nil)}},
                m_ActivePoliciesBySlot={},m_kPolicyCatalogData={}}
            assert(load(code,"local government callback","t",env))()
            if clear then
                for slot,h in pairs(additions) do
                    local name=GameInfo.Policies[h-800].PolicyType
                    env.m_ActivePoliciesBySlot[slot+1]={GC_PolicyType=name}
                    env.m_kPolicyCatalogData[name]={PolicyHash=h}
                end
                env.OnConfirmPolicies()
            else
                env.OnGovernmentSelected(row.GovernmentType)
                assert(clicked)
            end
            assert(request)
        end
    end
    for id=0,1 do
        local p=Players[id]
        p.GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)})
        local read=p.GetCulture
        function p:GetCulture()
            local c=read(self)
            local s=own(id)
            local function gov() return s.gov or 1 end
            c.GetCurrentGovernment=gov
            c.CanChangeGovernmentAtAll=k(turn()==2)
            c.GovernmentChangeMade=function() return s.gov~=nil and not s.unsettled end
            c.GovernmentChangeConsidered=function()
                return mode()=="notice_already" or (s.reviewed==true and mode()~="notice_unconfirmed")
            end
            c.SetGovernmentChangeConsidered=function(_,value)
                assert(id==seat() and value==true and s.deck and s.gov and not s.reviewed and not s.unsettled)
                assert(mode()~="notice_already" and mode()~="notice_other")
                s.reviewed=true
                reviews=reviews+1
            end
            c.CivicCompletedThisTurn=k(turn()==2 and mode()~="uncertain")
            c.GetCostToUnlockPolicies=k(mode()=="price" and 20 or 0)
            c.PolicyChangeMade=function() return s.deck~=nil end
            c.IsGovernmentUnlocked=function(_,h)
                return h~=505 and mode()~="locked_gov"
            end
            c.GetAnarchyTurns=function(_,i)
                assert(i>=1 and i<=5)
                return (mode()=="anarchy" or i==4) and 1 or 0
            end
            c.RequestChangeGovernment=function(_,hash)
                assert(hash==502+id and not s.gov and turn()==2)
                checkUI(c,list[hash-500])
                order()
                calls=calls+1
                if mode()=="decline" then return false end
                if mode()=="lost_gov" then return true end
                s.gov=mode()=="wrong_gov" and 5 or hash-500
                s.unsettled=mode()=="delayed_gov"
                return true
            end
            c.GetNumPolicySlots=function() return gov()==1 and 2 or 4 end
            c.GetSlotType=function(_,i)
                if gov()==1 then return i+1 end
                return ({3,2,1,gov()==2 and 1 or 4})[i+1]
            end
            c.GetSlotPolicy=function(_,i)
                if gov()==1 then return i==0 and 1 or 3 end
                return s.deck and s.deck[i+1] or -1
            end
            c.GetNumPolicySlotsOpen=function() return gov()~=1 and not s.deck and 4 or 0 end
            c.IsPolicyBanned=k(false)
            c.IsPolicyObsolete=k(false)
            c.CanPolicyBeSlotted=function(_,h) return h~=804 and h~=805 end
            c.GetTurnsLeft=k(4)
            c.RequestPolicyChanges=function(_,clear,map)
                assert(s.gov and not s.deck and not s.unsettled and #clear==4)
                checkUI(c,list[s.gov],clear,map)
                local slots,used={},{}
                for i=0,3 do
                    local card=GameInfo.Policies[map[i]-800]
                    local tag=GameInfo.GovernmentSlots[c:GetSlotType(i)].GovernmentSlotType
                    assert(not used[map[i]] and (tag=="SLOT_WILDCARD" or tag==card.GovernmentSlotType))
                    used[map[i]],slots[i+1]=true,card.Index
                end
                order()
                changes=changes+1
                s.deck=slots
            end
            return c
        end
    end
    local tick=CampaignTestTick
    function CampaignTestTick()
        tick()
        if mode()=="delayed_gov" and turn()==2 and calls>changes then
            local s=own(seat())
            if s.unsettled then
                s.wait=(s.wait or 0)+1
                if s.wait>=3 then s.unsettled=false end
            end
        end
    end
    EndTurnBlockingTypes.ENDTURN_BLOCKING_CONSIDER_GOVERNMENT_CHANGE=301
    EndTurnBlockingTypes.ENDTURN_BLOCKING_FILL_CIVIC_SLOT=302
    NotificationTypes={CONSIDER_GOVERNMENT_CHANGE=303}
    NotificationManager.FindType=k(nil)
    NotificationManager.Dismiss=function() error("government review is not a dismissal") end
    NotificationManager.GetFirstEndTurnBlocking=function(id)
        if turn()==2 then
            local s=own(id)
            if not s.gov then return 301 end
            if not s.deck then return 302 end
            if mode()=="notice_other" then return 302 end
            if mode():match("^notice_") and (not s.reviewed or mode()=="notice_stuck") then return 301 end
            if mode()=="notice_delayed" then
                s.polls=(s.polls or 0)+1
                if s.polls<5 then return 301 end
            end
        end
        return 0
    end
    local pass=UI.RequestAction
    Game.GetWinningTeam=function() if done then return 15,3 end end
    UI.RequestAction=function(...)
        assert(NotificationManager.GetFirstEndTurnBlocking(seat())==0)
        if turn()==2 and seat()==1 then done=true;Events.TeamVictory(15,3) end
        pass(...)
    end
    local function run(name,reason,n)
        calls,changes,done=0,0,false
        return play(name,reason or "|terminal|1|VICTORY_TECHNOLOGY|-",n or 4)
    end
    local success=run("govern")
    assert(calls==2 and changes==2)
    assert(run("delayed_gov")==success)
    run("notice_other","|blocker",2)
    run("notice_already","|blocker",2)
    assert(reviews==0)
    run("notice_ok")
    assert(reviews==2)
    run("notice_stuck","|timeout",2)
    assert(reviews==3)
    run("notice_delayed")
    assert(reviews==5)
    run("notice_unconfirmed","|timeout",2)
    assert(reviews==6)
    for _,name in ipairs({"locked","uncertain","price","anarchy","locked_gov"}) do
        run(name,"|blocker",2)
        assert(calls==0 and changes==0)
    end
    for name,reason in pairs({decline="government_rejected",lost_gov="timeout",wrong_gov="mismatch"}) do
        run(name,"|"..reason,2)
        assert(calls==1 and changes==0)
    end
    return success
end
