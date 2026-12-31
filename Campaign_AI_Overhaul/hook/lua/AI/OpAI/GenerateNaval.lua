-- Global adapter for the stock generated NavalOpAI fleet child quota.
-- GenerateNaval's own condition remains in the builder list; this function
-- is the stock FleetChildren < 1 predicate, unchanged. All generated fleet
-- composition and master conditions stay stock.

local ScenarioFramework = import('/lua/scenarioframework.lua')

---@param aiBrain AIBrain
---@param master string
---@return boolean
function ChildShouldBuild(aiBrain, master)
    local fleetCounter = ScenarioFramework.AMPlatoonCounter(aiBrain, master .. '_FleetChildren')
    return fleetCounter < 1
end
