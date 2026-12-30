-- Diagnostic reads only. No unit orders, RNG, waits, or gameplay policy changes.
local nextLog = {}

-- Keep diagnostic dumps on one bounded line (repr can otherwise flood the log).
function Describe(value)
    local text = repr(value)
    text = string.gsub(text, '[\r\n]+', ' ')
    if string.len(text) > 1024 then text = string.sub(text, 1, 1024) .. ' [truncated]' end
    return text
end

-- CAIO:DEBUG Trace mode: 1 Disabled, 2 Sampling, 3 Full. Traces are
-- silent when the log level itself is Disabled.
local function TraceMode()
    if not (ScenarioInfo and ScenarioInfo.Options) then return 1 end
    local level = tonumber(ScenarioInfo.Options.CAIOLogLevel) or 2
    if level <= 1 then return 1 end
    return tonumber(ScenarioInfo.Options.CAIOTraceMode) or 1
end

function Enabled()
    return TraceMode() >= 3
end

-- Sim methods may be callable userdata/tables, not just Lua functions.
-- Protect both lookup and invocation; absence differs from an invocation error.
-- Only invoke values that are actually callable: a field that exists
-- but is not callable raises on call, and some engine builds dump a
-- full thread per raise even inside pcall (see CoopAirUnitTrace).
local function Callable(value)
    local t = type(value)
    if t == 'function' then return true end
    if t == 'userdata' or t == 'table' then
        local mt = getmetatable(value)
        return mt ~= nil and mt.__call ~= nil
    end
    return false
end

local function Read(object, method)
    if not object then return 'unavailable' end
    local fetched, callable = pcall(function() return object[method] end)
    if not fetched then return 'read_error' end
    if callable == nil or not Callable(callable) then return 'unavailable' end
    local ok, value = pcall(function() return callable(object) end)
    if not ok then return 'read_error' end
    if value == nil then return 'unavailable' end
    if type(value) == 'table' then return table.getn(value) end
    return tostring(value)
end

local function ReadArmyMetric(fn, army)
    if fn == nil then return 'unavailable' end
    local ok, value = pcall(fn, army)
    if not ok then return 'read_error' end
    if value == nil then return 'unavailable' end
    return tostring(value)
end

local function CountEntries(t)
    if not t then return 'unavailable' end
    local n = 0
    for _, value in pairs(t) do
        if value then n = n + 1 end
    end
    return n
end

function Event(brain, key, message, interval)
    if not Enabled() then return end
    local now = GetGameTimeSeconds()
    local id = tostring(brain:GetArmyIndex()) .. ':' .. key
    if nextLog[id] and now < nextLog[id] then return end
    nextLog[id] = now + (interval or 0)
    LOG(string.format('[COOP_AI_DIAG] t=%.1f army=%s %s %s', now,
        tostring(brain:GetArmyIndex()), key, message))
end

function UnitEvent(brain, key, unit, message)
    if not Enabled() then return end
    if key == 'sacu_task' then
        if unit.CoopDiagLastTask == message then return end
        unit.CoopDiagLastTask = message
    end
    Event(brain, key, 'entity=' .. Read(unit, 'GetEntityId') .. ' bp=' .. tostring(unit.UnitId)
        .. ' base=' .. tostring(unit.BaseName) .. ' ' .. message)
end

-- Optional, bounded trace of original engineer attack units. Kept separate
-- from ordinary diagnostics: never issue orders or modify unit state.
local engineerTraceStarts = {}
local function TraceValue(object, method, argument)
    local fetched, callable = pcall(function() return object[method] end)
    if not fetched then return 'read_error' end
    if callable == nil or not Callable(callable) then return 'unavailable' end
    local ok, value = pcall(function()
        if argument == nil then return callable(object) end
        return callable(object, argument)
    end)
    if not ok then return 'read_error' end
    if value == nil then return 'unavailable' end
    local described, text = pcall(Describe, value)
    if not described then return 'repr_error' end
    return text
end

local function EngineerAttackTraceThread(brain, name, platoon, units, traceNo)
    for sample = 1, 25 do
        if not Enabled() then return end
        for index, unit in ipairs(units) do
            local message = 'trace=' .. traceNo .. ' sample=' .. sample .. ' master=' .. name
                .. ' initial_platoon=' .. tostring(platoon) .. ' slot=' .. index
                .. ' entity=' .. tostring(unit.EntityId) .. ' bp=' .. tostring(unit.UnitId)
                .. ' dead=' .. tostring(unit.Dead) .. ' owner_platoon=' .. tostring(unit.PlatoonHandle)
            if not unit.Dead then
                message = message .. ' pos=' .. TraceValue(unit, 'GetPosition')
                    .. ' attached=' .. TraceValue(unit, 'IsUnitState', 'Attached')
                    .. ' idle=' .. TraceValue(unit, 'IsIdleState')
                    .. ' queue=' .. TraceValue(unit, 'GetCommandQueue')
            end
            Event(brain, 'engineer_attack_trace', message)
        end
        if sample < 25 then WaitTicks(50) end
    end
end

function StartEngineerAttackTrace(brain, platoon, name, aiThread)
    if not Enabled() then return end
    if type(name) ~= 'string' or not string.find(name, 'EngineerAttack', 1, true)
        or not aiThread or aiThread[2] ~= 'LandAssaultWithTransports' then return end
    local army = brain:GetArmyIndex()
    if (engineerTraceStarts[army] or 0) >= 3 then return end
    local units = {}
    for _, unit in pairs(platoon:GetPlatoonUnits() or {}) do
        if not unit.Dead and EntityCategoryContains(categories.ENGINEER, unit) then
            table.insert(units, unit)
            if table.getn(units) >= 4 then break end
        end
    end
    if table.getn(units) == 0 then return end
    engineerTraceStarts[army] = (engineerTraceStarts[army] or 0) + 1
    ForkThread(EngineerAttackTraceThread, brain, name, platoon, units, engineerTraceStarts[army])
end

function Snapshot(brain)
    if not Enabled() then return end
    local now = GetGameTimeSeconds()
    if brain.CoopDiagNextSnapshot and now < brain.CoopDiagNextSnapshot then return end
    brain.CoopDiagNextSnapshot = now + 30
    Event(brain, 'snapshot', 'revision=assistdiag1.0 retirement=disabled repeat=optional_read_only army_cost='
        .. ReadArmyMetric(GetArmyUnitCostTotal, brain:GetArmyIndex()) .. ' army_cap='
        .. ReadArmyMetric(GetArmyUnitCap, brain:GetArmyIndex()))
    for name, manager in pairs(brain.BaseManagers or {}) do
        Event(brain, 'base:' .. name, string.format('sacu_target=%s current=%s building=%s engineers=%s engineer_building=%s',
            tostring(manager.SupportACUQuantity), tostring(manager.CurrentSupportACUCount),
            tostring(manager.SupportACUsBuilding), tostring(manager.CurrentEngineerCount), tostring(manager.EngineersBuilding))
            .. ' engineer_target=' .. tostring(manager.EngineerQuantity)
            .. ' construction_current=' .. CountEntries(manager.ConstructionEngineers)
            .. ' construction_max=' .. tostring(manager.MaximumConstructionEngineers)
            .. ' construction_assist=' .. tostring(manager.ConstructionAssistBool)
            .. ' permanent_current=' .. tostring(manager.NumPermanentAssisting)
            .. ' permanent_target=' .. tostring(manager.PermanentAssistCount)
            .. ' permanent_registry=' .. CountEntries(manager.PermanentAssisters))
    end
    for _, unit in pairs(brain:GetListOfUnits(categories.GATE + categories.SUBCOMMANDER, false) or {}) do
        if not unit.Dead then
            UnitEvent(brain, 'engineering_unit', unit, 'repeat=' .. Read(unit, 'IsRepeatQueue')
                .. ' queue_count=' .. Read(unit, 'GetCommandQueue') .. ' idle=' .. Read(unit, 'IsIdleState'))
        end
    end
    for kind, builders in pairs(brain.PBM and brain.PBM.Platoons or {}) do
        if kind == 'Air' or kind == 'Gate' then
            for _, builder in pairs(builders) do
                local building, occupied, free = 0, 0, 0
                for _, handle in pairs(builder.PlatoonHandles or {}) do
                    if handle == 'BUILDING' then building = building + 1
                    elseif handle then occupied = occupied + 1
                    else free = free + 1 end
                end
                Event(brain, 'handles:' .. tostring(builder.BuilderName),
                    'type=' .. kind .. ' building=' .. building .. ' occupied=' .. occupied .. ' free=' .. free)
            end
        end
    end
    for name, count in pairs(brain.AttackData and brain.AttackData.PlatoonCount or {}) do
        Event(brain, 'am_counter:' .. tostring(name), 'count=' .. tostring(count))
    end
    local armyPool = brain:GetPlatoonUniquelyNamed('ArmyPool')
    for _, platoon in pairs(brain:GetPlatoonsList() or {}) do
        local units = platoon:GetPlatoonUnits() or {}
        local air, sacu = 0, 0
        for _, unit in pairs(units) do
            if not unit.Dead then
                if EntityCategoryContains(categories.AIR * categories.MOBILE - categories.TRANSPORTATION, unit) then air = air + 1 end
                if EntityCategoryContains(categories.SUBCOMMANDER, unit) then sacu = sacu + 1 end
            end
        end
        if air > 0 or sacu > 0 then
            local data = platoon.PlatoonData or {}
            Event(brain, 'platoon', 'id=' .. tostring(platoon) .. ' builder=' .. tostring(platoon.BuilderName)
                .. ' army_pool=' .. tostring(platoon == armyPool)
                .. ' master=' .. tostring(data.PlatoonName) .. ' plan=' .. tostring(platoon.PlanName)
                .. ' attack_force=' .. Read(platoon, 'IsPartOfAttackForce')
                .. ' am_membership=' .. Describe(data.AMPlatoons)
                .. ' air=' .. air .. ' sacu=' .. sacu .. ' units=' .. table.getn(units))
        end
    end
end
