-- Execute only the two digest-checked button functions passed by test_duel.py.
local input=io.read("*a"):gsub("\r\n","\n")
local base,mpt=input:match("^(.-)\n%-%-BUTTON%-%-\n(.*)$")
local function check(source,expectedPopup,results,enabled,selected)
    local actor,requests,opened,confirm={},0,0,nil
    local dialog={
        AddText=function(_,msg) assert(msg:find("LOC_FOUND_CITY_WILL_REMOVE_FEATURE",1,true)) end,
        AddConfirmButton=function(_,_,callback) confirm=callback end,
        AddCancelButton=function() end,Open=function() opened=opened+1 end}
    local env={g_isOkayToProcess=enabled,UI={GetHeadSelectedUnit=function() if selected then return actor end end},
        UILens={IsLayerOn=function() return false end,SetActive=function(value) assert(value=="Default") end},
        Locale={Lookup=function(text) return text end},PopupDialogInGame={new=function() return dialog end},
        UnitOperationResults={FEATURE_TYPE=17},GameInfo={Features={[0]={Name="forest"}}},
        UnitOperationTypes={FOUND_CITY=8},table={count=function(t) return next(t) and 1 or 0 end},
        UnitManager={RequestOperation=function(unit,op)
            assert(unit==actor and op==8)
            requests=requests+1
        end}}
    assert(load(source,"installed found city button","t",env))()
    env.OnUnitActionClicked_FoundCity(results)
    assert(opened==(expectedPopup and 1 or 0))
    if expectedPopup then
        assert(confirm and requests==0)
        confirm()
    end
    assert(requests==(enabled and selected and 1 or 0))
end
for _,source in ipairs({assert(base),(assert(mpt))}) do
    check(source,false,nil,true,true)
    check(source,false,{},true,true)
    check(source,source==base,{[17]=0},true,true)
    check(source,false,{[17]=0},false,true)
    check(source,false,{[17]=0},true,false)
end
print("10")
