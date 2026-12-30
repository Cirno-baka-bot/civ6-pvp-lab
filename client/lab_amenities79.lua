-- Private city panel. Called only from the filtered hotseat observation.
return function(city,seat,turn)
    assert(Game.GetLocalPlayer()==seat and city:GetOwner()==seat and Game.GetCurrentGameTurn()==turn,
           "wrong city view")
    local g=city:GetGrowth()
    local row={"Amenity79",turn,seat,city:GetID(),g:GetAmenities(),g:GetAmenitiesNeeded(),
        g:GetAmenitiesFromLuxuries(),g:GetAmenitiesFromEntertainment(),g:GetAmenitiesFromCivics(),
        g:GetAmenitiesFromGreatPeople(),g:GetAmenitiesFromCityStates(),g:GetAmenitiesFromReligion(),
        g:GetAmenitiesFromNationalParks(),g:GetAmenitiesFromStartingEra(),g:GetAmenitiesFromImprovements(),
        g:GetAmenitiesLostFromWarWeariness(),g:GetAmenitiesLostFromBankruptcy(),g:GetAmenitiesFromGovernors(),
        g:GetAmenitiesFromDistricts(),g:GetAmenitiesFromNaturalWonders(),g:GetAmenitiesFromTraits(),
        g:GetHappinessGrowthModifier(),g:GetHousingGrowthModifier(),g:GetOccupationGrowthModifier(),
        g:GetOtherGrowthModifier(),g:GetOverallGrowthModifier()}
    for i=2,26 do assert(type(row[i])=="number","missing panel field "..i) end
    assert(Game.GetLocalPlayer()==seat and Game.GetCurrentGameTurn()==turn,"changed view")
    return table.concat(row,"|")
end
