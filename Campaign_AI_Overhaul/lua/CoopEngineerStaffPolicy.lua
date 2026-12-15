-- Optional staffing policy, limited to existing campaign BaseManager/PBM.
-- No orders, reassignment, counter writes or waits in this module.
local lastLog = {}

local function Enabled()
    return ScenarioInfo and ScenarioInfo.Options and ScenarioInfo.Options.CoopEngineerPoolFirst == 2
end

-- Rechecking arbitrary scenario conditions can itself have side effects.
-- Only support the two known stock conditions with their unmodified arguments.
local function HasStockWorkConditions(builder, baseName)
    local conditions = builder.BuildConditions
    if type(conditions) ~= 'table' or table.getn(conditions) ~= 2 then return false end
    local foundNeeds, foundActive = false, false
    for _, condition in pairs(conditions) do
        if type(condition) ~= 'table' or type(condition[1]) ~= 'string'
            or string.lower(condition[1]) ~= '/lua/editor/basemanagerbuildconditions.lua'
            or type(condition[3]) ~= 'table' or table.getn(condition[3]) ~= 1
            or condition[3][1] ~= baseName then return false end
        if condition[2] == 'BaseManagerNeedsEngineers' then foundNeeds = true
        elseif condition[2] == 'BaseActive' then foundActive = true
        else return false end
    end
    return foundNeeds and foundActive
end

-- Match only an actually enabled and available ordinary engineer work builder
-- at the PBM location. Do not infer availability from IsIdle alone.
local function AvailableWorkBuilder(brain, baseName)
    local pbm = brain.PBM
    local manager = brain.BaseManagers and brain.BaseManagers[baseName]
    if not pbm or not pbm.Platoons or not manager or not manager.Active then return nil end
    if not manager.EngineerQuantity or not manager.CurrentEngineerCount
        or manager.CurrentEngineerCount >= manager.EngineerQuantity then return nil end
    local location
    for _, entry in pairs(pbm.Locations or {}) do
        if entry.LocationType == baseName then location = entry; break end
    end
    if not location or not location.Location or not location.Radius then return nil end
    local pool = brain:GetPlatoonUniquelyNamed('ArmyPool')
    local personality = brain:GetPersonality()
    if not pool or not personality then return nil end
    local ptnSize = personality:GetPlatoonSize()
    local list = pbm.Platoons.Land or {}
    for level = 1, 3 do
        local name = 'T' .. level .. 'BaseManaqer_EngineersWork_' .. baseName
        for _, builder in pairs(list) do
            if builder.BuilderName == name and builder.LocationType == baseName
                and not builder.RequiresConstruction and builder.Priority and builder.Priority > 0
                and HasStockWorkConditions(builder, baseName)
                and brain:PBMHandleAvailable(builder) and brain:PBMCheckBuildConditions(builder) then
                local template = builder.BuildTemplate or builder.PlatoonTemplate
                -- This policy supports the existing one-squad engineer templates.
                -- Unexpected or edited templates fail open; never mutate PBM's template.
                if template and table.getn(template) == 3 and template[3]
                    and template[3][2] and template[3][2] > 0
                    and template[3][3] and template[3][3] >= template[3][2]
                    and pool:CanFormPlatoon(template, ptnSize, location.Location, location.Radius) then
                    return name
                end
            end
        end
    end
    return nil
end

-- Returns true only when we can positively identify an existing usable builder.
-- On any missing prerequisite or engine read failure, retain stock production.
function PreferExistingPool(brain, baseName)
    if not Enabled() then return false end
    local ok, name = pcall(AvailableWorkBuilder, brain, baseName)
    if not ok or not name then return false end
    if (tonumber(ScenarioInfo.Options.CAIOLogLevel or 2) >= 2) then
        pcall(function()
            local army = brain:GetArmyIndex()
            local now = GetGameTimeSeconds()
            local key = tostring(army) .. ':' .. tostring(baseName)
            if not lastLog[key] or now >= lastLog[key] then
                lastLog[key] = now + 30
                LOG(string.format('[COOP_STAFF] t=%.1f army=%s base=%s production_deferred pool_builder=%s',
                    now, tostring(army), tostring(baseName), name))
            end
        end)
    end
    return true
end
