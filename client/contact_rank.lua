-- The only model inputs are rows already visible to the acting player.
local function rankContact(menu)
    local best,high=nil,nil
    for _,r in ipairs(menu) do
        if r.kill>=r.loss then
            local ally,other=nil,nil
            for _,s in ipairs(menu) do
                if s.enemy==r.enemy and s.actor~=r.actor then ally=s end
                if s.actor==r.actor and s.enemy~=r.enemy then other=s end
            end
            local x={math.floor(r.kill*1000/4294967296),math.floor(r.loss*1000/4294967296),
                r.health*10,r.hp*10,r.delta*100,ally and 1000 or 0,ally and ally.health*10 or 0,
                other and 1000 or 0,other and other.hp*10 or 0,
                other and math.floor(other.kill*1000/4294967296) or 0}
            local score=0
            for i,n in ipairs(x) do score=score+n*contactWeights[i] end
            if not best or score>high then best,high=r,score end
        end
    end
    return best,high
end
return rankContact
