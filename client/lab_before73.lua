-- Keep the original attack checks. A route is a candidate until this call returns.
return function(u,move)
    if trial.seat~=0 or not move or not move.advance or move.kind~="move"
        or GameInfo.Units[u:GetUnitType()].UnitType~="UNIT_INFANTRY" then return move end
    if not gate() or u:GetOwner()~=trial.seat or not u:IsReadyToMove() then return nil,"stale" end
    if u:GetMovesRemaining()<=0 or u:GetAttacksRemaining()<=0 then return move end
    local hit,why=fight.choose(trial.seat,trial.turn,u)
    if why then return nil,why end
    if not hit then return move end
    if not gate() or hit.kind~="melee" or hit.kill<hit.loss then return nil,"unsafe" end
    print(table.concat({"Before73",trial.turn,trial.seat,u:GetID(),u:GetX(),u:GetY(),
        move.x,move.y,hit.x,hit.y,hit.target,hit.kill,hit.loss},"|"))
    return hit
end
