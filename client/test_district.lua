-- Inject a plot menu after two cities exist. No real map or yield simulation.
return function(run,own,order,unit,k,members,mode)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local rows=GameInfo.Districts
    for i,name in ipairs({"DISTRICT_CAMPUS","DISTRICT_COMMERCIAL_HUB","DISTRICT_TEST_INTERNAL"}) do
        local row={Index=i,Hash=50+i,DistrictType=name,RequiresPlacement=true,
                   RequiresPopulation=true,OnePerCity=true,InternalOnly=i==3}
        rows[i],rows[row.Hash],rows[name]=row,row,row
    end
    CityOperationTypes.PARAM_DISTRICT_TYPE=11
    CityOperationTypes.PARAM_X,CityOperationTypes.PARAM_Y=12,13
    CityOperationResults={PLOTS=1,SUCCESS_CONDITIONS=2,BLOCKED_PLOTS=3}
    GameInfo.Yields={YIELD_FOOD={Index=0},YIELD_FAITH={Index=5}}
    local function placed(id,cid)
        local s=own(id)
        return s.placed and s.placed[cid]
    end
    for id=0,1 do
        local vis=PlayersVisibility[id]
        local visible=vis.IsVisible
        vis.IsVisible=function(self,x,y)
            if y==6 then return false end
            return visible(self,x,y)
        end
        local p=Players[id]
        local cities=p.GetCities
        function p:GetCities()
            local list=cities(self)
            for _,c in list:Members() do
                local cid=c:GetID()
                local q=c:GetBuildQueue()
                if not q.HasBeenPlaced then
                    local can,turns=q.CanProduce,q.GetTurnsLeft
                    q.CanProduce=function(self,h,listed,results)
                        if type(h)=="number" and h>=51 then
                            assert((h==51 or h==52) and (listed or results==true))
                            return turn()>=5 and not placed(id,cid)
                        end
                        return can(self,h,listed,results)
                    end
                    q.HasBeenPlaced=function(_,hash)
                        return placed(id,cid)~=nil and hash==51
                    end
                    q.GetTurnsLeft=function(self,h)
                        if h=="DISTRICT_CAMPUS" then return 4 end
                        if h=="DISTRICT_COMMERCIAL_HUB" then return 7 end
                        return turns(self,h)
                    end
                    q.GetDistrictProgress=k(0)
                    q.GetDistrictCost=function(_,i)
                        assert(i==1 or i==2)
                        if placed(id,cid) then return placed(id,cid).cost end
                        return own(id).placed and 51 or 30
                    end
                end
                c.GetDistricts=function()
                    local d=placed(id,cid)
                    local out=members(d and {d} or {})
                    out.HasDistrict=function(_,idx) return d~=nil and idx==1 end
                    return out
                end
            end
            return list
        end
    end
    local plots={}
    local previous=Map.GetPlotByIndex
    Map.GetPlotByIndex=function(n) return plots[n] or previous(n) end
    Cities={GetPlotPurchaseCity=function(plot) return plot.city end}
    local function plotId(city,y)
        return 500+seat()*1000+city:GetID()*10+y
    end
    local function tile(city,y)
        local owner,cid=seat(),city:GetID()
        local id=plotId(city,y)
        local function get()
            assert(seat()==owner and y~=6 and y~=9,"wrong seat, hidden or blocked plot")
            return placed(owner,cid)
        end
        plots[id]={city=city,GetX=k(city:GetX()),GetY=k(y),GetIndex=k(id),
            GetOwner=function() get();return y==7 and -1 or owner end,
            GetDistrictType=function()
                local d=get()
                if d and d:GetY()==y then return 1 end
                return -1
            end,
            GetWorkerCount=k(y==3 and 1 or 0),GetFeatureType=k(y==4 and 2 or -1),
            GetImprovementType=k(y==5 and 1 or -1),GetResourceType=k(-1),
            CanHaveDistrict=function(_,idx,player,localCity)
                assert(player==owner and localCity==cid and (idx==1 or idx==2))
                return y~=10
            end,
            GetAdjacencyYield=function(_,player,localCity,idx,yield)
                assert(player==owner and localCity==cid and (y==1 or y==2))
                if idx==1 and yield==3 then return y==1 and 4 or 3 end
                if idx==2 and yield==2 then return y==1 and 5 or 0 end
                return 0
            end}
        return id
    end
    CityManager.GetOperationTargets=function(city,op,args)
        assert(op==4 and (args[11]==51 or args[11]==52))
        local s=own(seat())
        if city:GetID()==7 and args[11]==51 then s.scans=(s.scans or 0)+1 end
        local sites={}
        for _,y in ipairs({1,2,3,4,5,6,7,8,10}) do
            if not (mode()=="stale" and s.scans>1 and y==2) then
                sites[#sites+1]=tile(city,y)
            end
        end
        return {sites,nil,{tile(city,9)}}
    end
    CityManager.CanStartOperation=function(c,op,args,all)
        assert(op==4 and args[6]==8 and args[12]==c:GetX() and all==true)
        local y=args[13]
        assert(y==1 or y==2 or y==8)
        if mode()=="no_sites" then return false,{} end
        if y==8 then return true,{[2]={"remove"}} end
        return true,{}
    end
    local request=CityManager.RequestOperation
    CityManager.RequestOperation=function(c,op,args)
        if not args[11] then return request(c,op,args) end
        local s=order()
        assert(op==4 and args[11]==51 and args[12]==c:GetX() and args[13]==2 and args[6]==8)
        assert(not args[5] and not args[9] and mode()~="no_sites")
        local cid=c:GetID()
        local field=cid==7 and "localBuild" or "build"
        assert(s[field]==0 and (cid==7 or s.placed[7]))
        s[field]=mode()=="wrong_head" and 52 or 51
        if mode()=="lost_tile" then return end
        local cost=s.placed and 51 or 30
        s.placed=s.placed or {}
        s.placed[cid]={GetType=k(1),GetX=k(c:GetX()),GetY=k(mode()=="wrong_tile_d" and 1 or 2),cost=cost}
        if cid~=7 and mode()=="drift" then s.placed[7].cost=51 end
        if cid~=7 and mode()=="shift" then s.placed[7].GetY=k(1) end
    end
    local result=run("placement","|complete",20)
    assert(result:find("|sent|district|7,DISTRICT_CAMPUS,4,2|",1,true))
    assert(result:find("|effect|placed,572,30",1,true))
    assert(result:find("|effect|placed,612,51",1,true))
    run("wrong_head","|mismatch",8)
    run("wrong_tile_d","|mismatch",8)
    run("lost_tile","|timeout",8)
    run("stale","|district_changed",8)
    run("drift","|district_replaced",8)
    run("shift","|district_replaced",8)
    assert(not run("no_sites","|complete",20):find("|sent|district|",1,true))
    return result
end
