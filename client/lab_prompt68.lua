local function requested68(c,q)
    local row=completed68(c,q)
    if not row then return end
    local seat=trial.seat
    local blocker=EndTurnBlockingTypes.ENDTURN_BLOCKING_PRODUCTION
    if NotificationManager.GetFirstEndTurnBlocking(seat)~=blocker then return end
    local note=NotificationManager.FindEndTurnBlocking(blocker,seat)
    if not note or note:GetPlayerID()~=seat or not note:IsTargetValid()
        or note:GetTypeName()~="NOTIFICATION_CHOOSE_CITY_PRODUCTION" then return end
    local owner,id,kind=note:GetTarget()
    if owner==seat and id==c:GetID() and kind==PlayerComponentTypes.CITY then return row.Hash end
end
