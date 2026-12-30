-- Conditional menus for two test seats. No claims about reachable turn numbers.
return function(play,own,order,unit,k,members,mode)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local techs,civics,units=GameInfo.Technologies,GameInfo.Civics,GameInfo.Units
    local function rows(list)
        return function()
            local i=0
            return function() i=i+1;return list[i] end
        end
    end
    local greece="CIVILIZATION_GREECE"
    local trait="TRAIT_CIVILIZATION_UNIT_GREEK_HOPLITE"
    PlayerConfigurations={}
    for id=0,1 do
        PlayerConfigurations[id]={GetLeaderTypeName=function()
            assert(seat()==id)
            return id==0 and "LEADER_PERICLES" or "LEADER_TRAJAN"
        end,GetCivilizationTypeName=function()
            assert(seat()==id)
            return id==0 and greece or "CIVILIZATION_ROME"
        end}
    end
    for _,key in ipairs({"BuildingReplaces","DistrictReplaces","ExcludedDistricts","LeaderTraits",
                          "Governments","Improvements","Projects","Resources","DiplomaticActions"}) do
        GameInfo[key]=rows({})
    end
    GameInfo.UnitReplaces=rows({{CivUniqueUnitType="UNIT_GREEK_HOPLITE",ReplacesUnitType="UNIT_SPEARMAN"}})
    GameInfo.CivilizationTraits=rows({{CivilizationType=greece,TraitType=trait}})
    GameInfo.Policies=rows({{PolicyType="POLICY_URBAN_PLANNING",PrereqCivic="CIVIC_CODE_OF_LAWS"},
                            {PolicyType="POLICY_ILKUM",PrereqCivic="CIVIC_CRAFTSMANSHIP"}})
    local function add(i,name,combat,ranged,tech,special)
        local row={Index=i,Hash=10+i,UnitType=name,Combat=combat,RangedCombat=ranged,
            Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_LAND_COMBAT",PrereqTech=tech,TraitType=special}
        units[i],units[10+i],units[name]=row,row,row
    end
    units[2].Combat=20
    add(3,"UNIT_ARCHER",15,25,"TECH_ARCHERY")
    add(4,"UNIT_SLINGER",5,15,nil)
    add(5,"UNIT_GREEK_HOPLITE",25,0,"TECH_BRONZE_WORKING",trait)
    add(6,"UNIT_SPEARMAN",25,0,"TECH_BRONZE_WORKING")
    add(7,"UNIT_SWORDSMAN",36,0,"TECH_IRON_WORKING")
    units[7].StrategicResource="RESOURCE_IRON"
    GameInfo.Resources=setmetatable({RESOURCE_IRON={Index=2}},{__call=rows({})})
    local oldConfig=GameConfiguration.GetValue
    GameConfiguration.GetValue=function(key)
        if key=="MPT_NO_IDLE_RESEARCH" then return true end
        return oldConfig(key)
    end
    -- Portable fixture only. The archive probe supplies the installed UI functions.
    GetFilteredUnlockableItems=function(id)
        assert(id==seat())
        local list={}
        for row in units() do
            if not (row.Index==5 and id==1 or row.Index==6 and id==0) then
                list[#list+1]={row,row.UnitType}
            end
        end
        for row in GameInfo.Policies() do list[#list+1]={row,row.PolicyType} end
        return list
    end
    local oldInclude=include
    include=function(name)
        oldInclude(name)
        if name=="TechAndCivicUnlockables" then
            local filter=GetFilteredUnlockableItems
            GetFilteredUnlockableItems=function(id)
                assert(id==seat())
                local list,found=filter(id),{}
                for _,v in ipairs(list) do found[v[2]]=true end
                assert((found.UNIT_GREEK_HOPLITE==true)==(id==0))
                assert((found.UNIT_SPEARMAN==true)==(id==1))
                return list
            end
        end
    end
    local function index(name) return techs[name].Index end
    local costs={TECH_ARCHERY=50,TECH_MINING=25,TECH_ANIMAL_HUSBANDRY=25,TECH_BRONZE_WORKING=80,
                 TECH_IRON_WORKING=120,TECH_POTTERY=25}
    local parents={TECH_ARCHERY="TECH_ANIMAL_HUSBANDRY",TECH_BRONZE_WORKING="TECH_MINING",
                   TECH_IRON_WORKING="TECH_BRONZE_WORKING"}
    for id=0,1 do
        local p=Players[id]
        local read,cities,culture=p.GetTechs,p.GetCities,p.GetCulture
        function p:GetTechs()
            local s,t=own(id),read(self)
            if not s.known then
                s.known={}
                if id==1 then s.known[index("TECH_MINING")]=true end
            end
            if s.stage~=turn() then
                s.stage=turn()
                if turn()==2 or turn()==3 then
                    s.known[s.tech]=true
                    s.tech=-1
                    for _,c in cities(self):Members() do
                        if c:GetID()==11+id then s.build=0 end
                    end
                elseif turn()==4 then
                    s.known[s.tech]=true
                    s.tech=index("TECH_POTTERY")
                elseif turn()==6 then
                    s.known[index("TECH_POTTERY")]=true
                end
            end
            t.HasTech=function(_,i) return s.known[i]==true end
            t.CanResearch=function(_,i)
                local pre=parents[techs[i].TechnologyType]
                return not t:HasTech(i) and (not pre or t:HasTech(index(pre)))
            end
            t.GetResearchCost=function(_,i) return costs[techs[i].TechnologyType] or 200 end
            t.GetResearchProgress=function(_,i)
                if i==index("TECH_BRONZE_WORKING") and id==1 then return 78 end
                if i==index("TECH_ARCHERY") and mode()=="bad_cost" then return 51 end
                return 0
            end
            return t
        end
        function p:GetCulture()
            local c=culture(self)
            c.CanProgress=function(_,i) return i==civics.CIVIC_CODE_OF_LAWS.Index end
            c.GetCultureCost=function(_,i) return i==civics.CIVIC_CODE_OF_LAWS.Index and 20 or 40 end
            return c
        end
        function p:GetResources()
            return {GetResourceAmount=function(_,key) assert(key==2);return 0 end}
        end
        function p:GetCities()
            local list=cities(self)
            for _,city in list:Members() do
                if city:GetID()==id+11 or (turn()>=5 and city:GetID()==17) then
                    local q=city:GetBuildQueue()
                    local second=city:GetID()==17
                    if second then
                        q.GetCurrentProductionTypeHash=function() return own(id).secondBuild or 0 end
                        q.GetSize=function() return q:GetCurrentProductionTypeHash()==0 and 0 or 1 end
                    end
                    q.GetUnitResourceCost=k(20)
                    q.CanProduce=function(_,args)
                        local h=args.UnitType
                        if h==11 then return id==1 and turn()==5 end
                        if h==17 then return true end -- menu incorrectly offers a unit with insufficient iron
                        if h==13 then return self:GetTechs():HasTech(index("TECH_ARCHERY")) end
                        return h==12 or h==14
                    end
                    q.GetTurnsLeft=function(_,hash)
                        if hash==11 then return second and 3 or 8 end
                        if hash==13 then return (second or turn()==3) and 5 or 2 end
                        return second and 4 or 3
                    end
                end
            end
            return list
        end
    end
    CityManager.RequestOperation=function(city,op,args)
        local s=order()
        assert(op==4 and args[6]==8 and city:GetOwner()==seat())
        local h=args[5]
        if city:GetID()==17 then
            assert(turn()==5 and seat()==1 and h==11 and s.build==13 and not s.secondBuild)
            s.secondBuild=h
            return
        end
        assert(s.build==0)
        if turn()==1 then assert(h==14) end
        if turn()==3 and seat()==0 then assert(h==13) end
        assert(h~=17)
        s.build=h
    end
    if arg[7] then return dofile(arg[7])(play,own,order,unit,k,members,mode,rows) end
    play("bad_cost","|api",0)
    local war=play("late","|terminal|0|VICTORY_CONQUEST|-",6)
    assert(war:find("|sent|declare|",1,true) and war:find("|3|0|sent|build|11,UNIT_ARCHER",1,true))
    local full=play("hidden","|complete",20)
    assert(full:find("|1|0|sent|tech|TECH_ANIMAL_HUSBANDRY|TECH_ARCHERY",1,true))
    assert(full:find("|1|1|sent|tech|TECH_BRONZE_WORKING|TECH_BRONZE_WORKING",1,true))
    assert(full:find("|2|0|sent|tech|TECH_ARCHERY|TECH_ARCHERY",1,true))
    assert(full:find("|4|0|research|TECH_POTTERY|CIVIC_CODE_OF_LAWS|on",1,true))
    assert(not full:find("|4|0|sent|tech|",1,true))
    assert(full:find("|5|1|sent|build|17,UNIT_SETTLER",1,true))
    return full
end
