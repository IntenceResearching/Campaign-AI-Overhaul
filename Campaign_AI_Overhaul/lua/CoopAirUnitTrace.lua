-- Opt-in, bounded trace of individual air units that a PBM order is supposed to
-- produce. Diagnostic reads only: no orders, no state changes, no production
-- policy. Written for the "idle bombers" question, where the game log could show
-- orders and counters but never the fate of a specific aircraft.
--
-- Module-local state is intentionally not persistent across save/load: the trace
-- is meant to describe one continuous run, and stale unit references across a
-- load would report units from the previous simulation.
local unitIndex = {}
local armyIndex = {}
local nextBeat = {}
local ordersSeen = {}
local MAX_ORDERS = 40
local MAX_SAMPLES = 40
local BEAT_INTERVAL = 10

-- CAIO:DEBUG Trace mode: 1 Disabled, 2 Sampling, 3 Full. Traces are
-- silent when the log level itself is Disabled.
local function TraceMode()
    if not (ScenarioInfo and ScenarioInfo.Options) then return 1 end
    local level = tonumber(ScenarioInfo.Options.CAIOLogLevel) or 2
    if level <= 1 then return 1 end
    return tonumber(ScenarioInfo.Options.CAIOTraceMode) or 1
end

local function Enabled()
    return TraceMode() >= 3
end

local function Log(brain, event, detail)
    LOG(string.format('[COOP_AIR_TRACE] t=%.1f army=%s %s %s',
        GetGameTimeSeconds(), tostring(brain:GetArmyIndex()), event, detail))
end

-- Every read is optional, and the reason a value is missing is part of the
-- evidence: no such method, a method that returned nothing, and a method that
-- raised are three different findings, so they are reported separately.
-- Only invoke values that are actually callable. A field that exists
-- but is not callable (data field, table without __call) raises on
-- call, and on some engine builds every raised error prints a full
-- thread dump even inside pcall.
local function Callable(value)
    local t = type(value)
    if t == 'function' then return true end
    if t == 'userdata' or t == 'table' then
        local mt = getmetatable(value)
        return mt ~= nil and mt.__call ~= nil
    end
    return false
end

local function Read(object, method, argument)
    if object == nil then return 'no_object' end
    local callable = nil
    local ok = pcall(function() callable = object[method] end)
    if not ok then return 'read_error' end
    if callable == nil then return 'no_method' end
    if not Callable(callable) then return 'no_method' end
    local called, value = pcall(function()
        if argument == nil then return callable(object) end
        return callable(object, argument)
    end)
    if not called then return 'read_error' end
    if value == nil then return 'unavailable' end
    if type(value) == 'table' then return table.getn(value) end
    return tostring(value)
end

-- Handles are objects, not collections: report them as a reference, never as a
-- length, or a platoon handle would read as "0".
local function Ref(object, method)
    if object == nil then return 'no_object' end
    -- Pre-check the callable like Read does: calling a missing method
    -- inside pcall still raises, and some engine builds log a full
    -- thread dump for every raised error (the air-trace dump flood and
    -- freeze in game 28344412: buildings have no GetPlatoon method).
    local ok, callable = pcall(function() return object[method] end)
    if not ok then return 'read_error' end
    if callable == nil then return 'no_method' end
    if not Callable(callable) then return 'no_method' end
    local called, value = pcall(function() return callable(object) end)
    if not called then return 'read_error' end
    if value == nil then return 'unavailable' end
    return tostring(value)
end

local function Position(object)
    if object == nil then return 'no_object' end
    local ok, callable = pcall(function() return object.GetPosition end)
    if not ok then return 'read_error' end
    if callable == nil then return 'no_method' end
    if not Callable(callable) then return 'no_method' end
    local called, value = pcall(function() return callable(object) end)
    if not called then return 'read_error' end
    if value == nil then return 'unavailable' end
    if type(value) ~= 'table' and type(value) ~= 'userdata' then return 'unavailable' end
    return string.format('%.0f,%.0f,%.0f', value[1] or 0, value[2] or 0, value[3] or 0)
end

local function Blueprint(unit)
    local ok, value = pcall(function() return unit.UnitId end)
    if not ok then return 'read_error' end
    return value and tostring(value) or 'unavailable'
end

local function UnitLine(unit)
    if unit == nil then return 'no_object' end
    -- Destroyed units raise inside engine getters (GetEntityId,
    -- IsIdleState, GetCommandQueue), and each raise dumps a full
    -- thread on some engine builds: a dead tracked aircraft is one
    -- fact, reported without touching the other getters.
    local okDead, isDead = pcall(function() return unit.Dead end)
    if okDead and isDead then return 'dead=true' end
    return 'entity=' .. Read(unit, 'GetEntityId')
        .. ' bp=' .. Blueprint(unit)
        .. ' dead=' .. Read(unit, 'IsDead')
        .. ' idle=' .. Read(unit, 'IsIdleState')
        .. ' queue=' .. Read(unit, 'GetCommandQueue')
        .. ' platoon=' .. Ref(unit, 'GetPlatoon')
        .. ' pos=' .. Position(unit)
end

local function UnitArmy(unit)
    local ok, value = pcall(function() return unit.Army end)
    if not ok or value == nil then return nil end
    return value
end

local function Track(brain, unit, builderName, source)
    if unit == nil then return nil end
    local existing = unitIndex[unit]
    if existing then return existing end
    local army = brain:GetArmyIndex()
    -- The ArmyPool should only hold this brain's army, but a stray ally unit in
    -- the pool is exactly the kind of thing this trace is meant to expose, and it
    -- must not be attributed to this army's builders.
    if UnitArmy(unit) ~= nil and UnitArmy(unit) ~= army then
        Log(brain, 'foreign', 'builder=' .. tostring(builderName) .. ' pool_army=' .. tostring(UnitArmy(unit))
            .. ' ' .. UnitLine(unit))
        return nil
    end
    local entry = {
        unit = unit,
        army = army,
        builder = builderName,
        source = source,
        born = GetGameTimeSeconds(),
        samples = 0,
    }
    unitIndex[unit] = entry
    armyIndex[army] = armyIndex[army] or {}
    table.insert(armyIndex[army], entry)
    Log(brain, 'tracked', 'builder=' .. tostring(builderName) .. ' source=' .. tostring(source)
        .. ' ' .. UnitLine(unit))
    return entry
end

-- Called when PBM orders an air platoon. Records the full expected template and
-- registers the current ArmyPool membership as the candidate set, so later beats
-- can report where each aircraft actually ended up.
function OnOrder(brain, builderName, platoonType, template, location, pool)
    if not Enabled() then return end
    if platoonType ~= 'Air' then return end
    local army = brain:GetArmyIndex()
    ordersSeen[army] = (ordersSeen[army] or 0) + 1
    if ordersSeen[army] > MAX_ORDERS then return end
    local expected = {}
    local rows = table.getn(template or {})
    -- Rows below 3 are the plan header; squad rows start at 3.
    local squad = 3
    while squad <= rows do
        local row = template[squad]
        if type(row) == 'table' then
            table.insert(expected, tostring(row[1]) .. ':' .. tostring(row[2]) .. ':' .. tostring(row[3]))
        end
        squad = squad + 1
    end
    Log(brain, 'order', 'builder=' .. tostring(builderName) .. ' location=' .. tostring(location)
        .. ' rows=' .. rows .. ' template=' .. table.concat(expected, '|'))
    -- Seed the index with the aircraft already in the pool: those are the units
    -- this and later orders can consume.
    if pool then
        local ok, units = pcall(function() return pool:GetPlatoonUnits() end)
        if ok and units then
            for _, unit in pairs(units) do
                if not unit.Dead then Track(brain, unit, builderName, 'pool_at_order') end
            end
        end
    end
end

-- Called right after FormPlatoon succeeded: these are the units the AI will
-- actually send, which is the set the question is about.
function OnFormed(brain, builderName, platoon)
    if not Enabled() then return end
    if platoon == nil then return end
    local ok, units = pcall(function() return platoon:GetPlatoonUnits() end)
    if not ok or not units then return end
    local count = 0
    for _, unit in pairs(units) do
        if not unit.Dead then
            Track(brain, unit, builderName, 'formed')
            count = count + 1
        end
    end
    Log(brain, 'formed', 'builder=' .. tostring(builderName) .. ' units=' .. count)
end

local function CountTracked(army)
    local list = armyIndex[army]
    if not list then return 0, 0 end
    local living, dead = 0, 0
    for _, entry in pairs(list) do
        local ok, isDead = pcall(function() return entry.unit.Dead end)
        if ok and isDead then dead = dead + 1 else living = living + 1 end
    end
    return living, dead
end

-- Periodic sample of every tracked aircraft plus the pool size, so a unit that
-- never moves again is visibly different from one that is merely idle.
function Beat(brain)
    if not Enabled() then return end
    local army = brain:GetArmyIndex()
    if not ordersSeen[army] then return end
    local now = GetGameTimeSeconds()
    if nextBeat[army] and now < nextBeat[army] then return end
    nextBeat[army] = now + BEAT_INTERVAL
    local pool = brain:GetPlatoonUniquelyNamed('ArmyPool')
    local poolSize = Read(pool, 'GetPlatoonUnits')
    local living, dead = CountTracked(army)
    Log(brain, 'beat', 'orders=' .. tostring(ordersSeen[army]) .. ' pool=' .. tostring(poolSize)
        .. ' tracked=' .. living .. ' lost=' .. dead)
    for _, entry in pairs(armyIndex[army] or {}) do
        if entry.samples < MAX_SAMPLES then
            entry.samples = entry.samples + 1
            -- Final sample for a dead unit (UnitLine reports dead=true);
            -- stop here instead of re-sampling a destroyed object.
            local okDead, isDead = pcall(function() return entry.unit.Dead end)
            if okDead and isDead then entry.samples = MAX_SAMPLES end
            Log(brain, 'unit', 'builder=' .. tostring(entry.builder) .. ' source=' .. entry.source
                .. ' age=' .. string.format('%.0f', now - entry.born) .. ' ' .. UnitLine(entry.unit))
        end
    end
end

-- Exposed for tests: the counters the trace keeps.
function State()
    local tracked = 0
    for _ in pairs(unitIndex) do tracked = tracked + 1 end
    local orders = 0
    for _, value in pairs(ordersSeen) do orders = orders + value end
    return { tracked = tracked, orders = orders }
end
