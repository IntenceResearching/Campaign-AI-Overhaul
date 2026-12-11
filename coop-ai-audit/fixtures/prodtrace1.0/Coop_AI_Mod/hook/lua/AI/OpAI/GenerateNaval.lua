-- Global adapter for the stock generated NavalOpAI fleet child quota.
-- GenerateNaval's own condition remains in the builder list; this function
-- replaces only its hard-coded FleetChildren < 1 predicate with the shared
-- opt-in quota logic. All generated fleet composition and master conditions
-- stay stock.
local ScenarioFramework = import('/lua/scenarioframework.lua')
local CoopPressure
for _, mod in pairs(__active_mods or {}) do
    if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
        CoopPressure = import(mod.location .. '/lua/CoopAttackPressure.lua')
        break
    end
end

---@param aiBrain AIBrain
---@param master string
---@return boolean
function ChildShouldBuild(aiBrain, master)
    local fleetCounter = ScenarioFramework.AMPlatoonCounter(aiBrain, master .. '_FleetChildren')
    if CoopPressure and CoopPressure.NavalChildBuildAllowed then
        return CoopPressure.NavalChildBuildAllowed(aiBrain, master, fleetCounter)
    end
    return fleetCounter < 1
end
