-- Offline export template. Input is a dense list of already legal, visible
-- ordinary land melee unit pairs for one player. No map enumeration or orders.
local weights = { --[[WEIGHTS]] }

local function squash(x)
    return 2 / (1 + math.exp(-2*x)) - 1
end

local function score(p, outgoing, incoming)
    local a, b = p.hp / 100, p.enemy / 100
    local x, y = p.taken / 50, p.dealt / 50
    local u, v = a - x/2, b - y/2
    local row = {
        a, b, x, y, a*a, b*b, a*b, a*x, b*y, a*y, b*x, x*y,
        p.taken >= p.hp and 1 or 0, p.dealt >= p.enemy and 1 or 0,
        squash(10*u), squash(10*v), math.abs(u), math.abs(v),
        1 / outgoing, 1 / incoming
    }
    local total = 0
    for i, value in ipairs(row) do
        total = total + weights[i] * value
    end
    return total
end

local function valid(value, low)
    return type(value) == "number" and value >= low and value <= 100 and value % 1 == 0
end

local function recommend(candidates)
    if #weights ~= 20 or UI.IsGameCoreBusy() then return nil end
    local player = Game.GetLocalPlayer()
    if player == nil or player < 0 then return nil end
    local vision = PlayersVisibility[player]
    if not vision then return nil end
    local rows, outgoing, incoming, used = {}, {}, {}, {}
    local keys = CombatResultParameters
    for _, pair in ipairs(candidates) do
        local a, b = pair.source, pair.target
        if a:GetOwner() == player and vision:IsUnitVisible(b)
           and vision:IsVisible(b:GetX(), b:GetY()) and b:GetOwner() ~= player
           and a:GetAttacksRemaining() > 0 and a:GetMaxDamage() == 100 and b:GetMaxDamage() == 100
           and not a:IsEmbarked() and not b:IsEmbarked() and a:GetCombat() > 0 and b:GetCombat() > 0 then
            local i = a:GetID()
            local j = tostring(b:GetOwner()) .. "/" .. tostring(b:GetID())
            used[i] = used[i] or {}
            if used[i][j] then return nil end
            used[i][j] = true
            local result = CombatManager.SimulateAttackVersus(a:GetComponentID(), b:GetComponentID(), nil)
            if not result or not keys or not CombatTypes.MELEE
               or result[keys.COMBAT_TYPE] ~= CombatTypes.MELEE then return nil end
            local own, other = result[keys.ATTACKER], result[keys.DEFENDER]
            if not own or not other then return nil end
            local hp, enemy = 100 - a:GetDamage(), 100 - b:GetDamage()
            local taken, dealt = own[keys.DAMAGE_TO], other[keys.DAMAGE_TO]
            if not (valid(hp, 1) and valid(enemy, 1) and valid(taken, 0) and valid(dealt, 0)) then
                return nil
            end
            rows[#rows+1] = {pair=pair, i=i, j=j, hp=hp, enemy=enemy, taken=taken, dealt=dealt}
            outgoing[i] = (outgoing[i] or 0) + 1
            incoming[j] = (incoming[j] or 0) + 1
        end
    end
    local best, peak = nil, -math.huge
    for _, p in ipairs(rows) do
        local value = score(p, outgoing[p.i], incoming[p.j])
        if value > peak then
            best, peak = p.pair, value
        end
    end
    return best
end

return recommend
