-- Compact-safe production trace for the "factories look idle" question.
--
-- Every previous diagnostic in this repo is Full-only (CAIOLogLevel = 3). The
-- logs actually sent back are Compact (2), so the questions that matter - was a
-- platoon ordered, did it form, why did the bonus worker never start - could not
-- be answered from them at all. This module deliberately logs at Compact, on
-- purpose, with a hard line budget so a Compact player's log stays readable.
--
-- Diagnostic reads only: no orders, no RNG, no waits, no unit writes, no counters,
-- no production policy. Everything here reads state that other code already
-- produced. If a read is unavailable it is reported as such, never guessed.

local nextSample = {}
local samples = {}
local MAX_SAMPLES = 40
local BEAT_SECONDS = 20
-- Per BASE, not per army. game_28251846 showed why: army 5 hit an army-wide cap
-- of 320 at t=387 while the game ran to t=773, and 195 of those lines were
-- base=MAIN state=absent from five AI armies that have no BaseManager at all.
-- Budgeting per base means a real base cannot be starved by empty ones, and
-- 1200 lines is roughly ten minutes of play instead of six.
local MAX_LINES_PER_BASE = 1200
-- A base with no BaseManager produces nothing worth reading: no quota, no
-- builders, no bonus state. Say so once per base and stop, instead of spending
-- the budget on the same empty line every beat.
local EMPTY_LINE_LIMIT = 2

-- CAIO:DEBUG Trace mode: 1 Disabled, 2 Sampling, 3 Full. This module
-- is in the Sampling set and deliberately logs at Compact.
local function TraceMode()
    if not (ScenarioInfo and ScenarioInfo.Options) then return 1 end
    local level = tonumber(ScenarioInfo.Options.CAIOLogLevel) or 2
    if level <= 1 then return 1 end
    return tonumber(ScenarioInfo.Options.CAIOTraceMode) or 1
end

local function Enabled()
    return TraceMode() >= 2
end

local function Level()
    return tonumber(ScenarioInfo and ScenarioInfo.Options and ScenarioInfo.Options.CAIOLogLevel) or 2
end

-- One budget entry per base name, created on first use.
local function Budget(brain, baseName)
    local key = tostring(brain:GetArmyIndex()) .. '/' .. tostring(baseName or '?')
    samples[key] = samples[key] or { lines = 0 }
    return samples[key]
end

-- Returns nil when that base's budget is exhausted, so callers can stop early
-- instead of walking a whole base for nothing.
local function Log(brain, baseName, event, detail)
    if not Enabled() then return false end
    local state = Budget(brain, baseName)
    if state.lines >= MAX_LINES_PER_BASE then return false end
    state.lines = state.lines + 1
    LOG(string.format('[COOP_PRODT] t=%.1f army=%s base=%s %s %s',
        GetGameTimeSeconds(), tostring(brain:GetArmyIndex()), tostring(baseName or '?'),
        event, detail))
    return true
end

-- A missing manager is reported a couple of times and then dropped. Five AI
-- armies that never build a base were producing one identical line per beat for
-- the whole game.
local function LogEmptyBase(brain, baseName, reason)
    local state = Budget(brain, baseName)
    if (state.empty or 0) >= EMPTY_LINE_LIMIT then return false end
    state.empty = (state.empty or 0) + 1
    return Log(brain, baseName, 'base', 'missing=' .. reason)
end

-- Same three-way distinction as the rest of the audit modules: absent method,
-- nil return and raised error are different findings.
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

local function Read(object, method, argument)
    if object == nil then return 'no_object' end
    local callable = nil
    local looked = pcall(function() callable = object[method] end)
    if not looked then return 'read_error' end
    if callable == nil then return 'no_method' end
    if not Callable(callable) then return 'no_method' end
    local called, value = pcall(function()
        if argument == nil then return callable(object) end
        return callable(object, argument)
    end)
    if not called then return 'read_error' end
    if value == nil then return 'absent' end
    if type(value) == 'table' then return table.getn(value) end
    return tostring(value)
end

local function Count(t)
    if type(t) ~= 'table' then return 'absent' end
    local n = 0
    for _, value in pairs(t) do
        if value then n = n + 1 end
    end
    return n
end

local function Bool(value)
    if value == nil then return 'absent' end
    return tostring(value)
end

-- The engineer production builders only exist for bases the PBM actually knows
-- about, so iterate the PBM locations rather than a world scan.
local function Locations(brain)
    return brain.PBM and brain.PBM.Locations or {}
end

local function Builders(brain, platoonType)
    local list = brain.PBM and brain.PBM.Platoons and brain.PBM.Platoons[platoonType]
    if type(list) ~= 'table' then return nil end
    return list
end

-- One line per engineer-production builder: does it still have a free handle, and
-- is it still eligible. "handles all taken" and "conditions false" are the two
-- ways a builder goes quiet, and they need completely different fixes.
local function TraceEngineerBuilders(brain, baseName)
    local shown = 0
    for _, platoonType in ipairs({ 'Land', 'Air', 'Sea' }) do
        local list = Builders(brain, platoonType)
        if list then
            for _, builder in pairs(list) do
                local name = tostring(builder.BuilderName)
                -- Engineer production and bonus builders are the interesting ones;
                -- logging every attack builder would drown the log.
                if string.find(name, 'Engineer', 1, true) or string.find(name, 'EngineersWork', 1, true) then
                    if builder.LocationType == nil or builder.LocationType == baseName then
                        local building, occupied, free = 0, 0, 0
                        for _, handle in pairs(builder.PlatoonHandles or {}) do
                            if handle == 'BUILDING' then building = building + 1
                            elseif handle then occupied = occupied + 1
                            else free = free + 1 end
                        end
                        local ok, conditions = pcall(function()
                            return brain:PBMCheckBuildConditions(builder)
                        end)
                        shown = shown + 1
                        if not Log(brain, baseName, 'builder', 'name=' .. name
                            .. ' type=' .. platoonType
                            .. ' prio=' .. tostring(builder.Priority)
                            .. ' construction=' .. Bool(builder.RequiresConstruction)
                            .. ' building=' .. building .. ' occupied=' .. occupied .. ' free=' .. free
                            .. ' conditions=' .. (ok and Bool(conditions) or 'read_error')) then
                            return shown
                        end
                        -- Three builders per type is enough to see the pattern; the
                        -- counters below cover the rest.
                        if shown >= 12 then return shown end
                    end
                end
            end
        end
    end
    return shown
end

-- The counters that decide whether an engineer builder may fire at all. These are
-- the numbers a Compact reader was previously missing entirely.
local function TraceBase(brain, baseName, manager)
    if not manager then
        LogEmptyBase(brain, baseName, 'manager')
        return
    end
    local f = manager.FunctionalityStates or {}
    local building = Read(manager, 'GetEngineersBuilding')
    Log(brain, baseName, 'base',
        'active=' .. Bool(manager.Active)
        .. ' engineers_on=' .. Bool(f.Engineers) .. ' build_engineers_on=' .. Bool(f.BuildEngineers)
        .. ' target=' .. tostring(manager.EngineerQuantity)
        .. ' current=' .. tostring(manager.CurrentEngineerCount)
        .. ' building=' .. tostring(building)
        .. ' construction_engineers=' .. Count(manager.ConstructionEngineers)
        .. ' construction_max=' .. tostring(manager.MaximumConstructionEngineers)
        .. ' permanent=' .. tostring(manager.NumPermanentAssisting) .. '/' .. tostring(manager.PermanentAssistCount)
        .. ' assist=' .. Bool(manager.ConstructionAssistBool))
end

-- Factory picture per base, read from the PBM's own grouping. This is the only
-- place that says "the base has N factories, 1 primary, M assisting", which is
-- what makes "the other factories are idle" checkable instead of anecdotal.
local function TraceFactories(brain, baseName, location)
    local primaries = location.PrimaryFactories or {}
    local parts = {}
    for _, platoonType in ipairs({ 'Air', 'Land', 'Sea', 'Gate' }) do
        local primary = primaries[platoonType]
        local entry = platoonType .. '='
        if primary and not primary.Dead then
            entry = entry .. 'primary:' .. tostring(primary.UnitId)
                .. ':queued=' .. Read(primary, 'GetNumBuildOrders', categories.ALLUNITS)
                .. ':guards=' .. Read(primary, 'GetGuards')
        else
            entry = entry .. 'none'
        end
        table.insert(parts, entry)
    end
    local all = nil
    local ok, value = pcall(function() return brain:PBMGetAllFactories(baseName) end)
    if ok and type(value) == 'table' then all = table.getn(value) end
    Log(brain, baseName, 'factories', 'registered=' .. tostring(all)
        .. ' ' .. table.concat(parts, ' '))
end

-- Bonus assistant picture: how many are registered, how many are actually on a
-- construction project. "57 guarding their home factory, 0 on a project" is the
-- exact shape of the idle-factory report.
local function TraceBonus(brain, baseName, manager)
    local state = manager and manager.CoopBonusFactoryEngineerState
    if type(state) ~= 'table' then
        LogEmptyBase(brain, baseName, 'bonus_state')
        return
    end
    local loans, planned = 0, 0
    for unit, loan in pairs(state.loans or {}) do
        if unit and not unit.Dead and loan then loans = loans + 1 end
    end
    for tech in pairs(state.pending or {}) do planned = planned + 1 end
    local stats = state.loanStats or {}
    Log(brain, baseName, 'bonus',
        'members=' .. Count(state.members) .. ' helpers=' .. Count(state.helpers)
        .. ' loans=' .. loans .. ' pending_tiers=' .. planned
        .. ' worker=' .. Bool(state.worker ~= nil)
        .. ' examined=' .. tostring(stats.examined) .. ' started=' .. tostring(stats.started)
        .. ' ended=' .. tostring(stats.ended) .. ' guard_orders=' .. tostring(stats.guardOrders)
        .. ' adopted=' .. tostring(stats.adopted or 0) .. ' batches=' .. tostring(stats.batches or 0))
end

-- Called when PBM actually orders something. At Compact only engineer orders are
-- reported, because those are the ones the "one at a time" question is about, and
-- because the Full-only order: channel cannot be relied on in a Compact log.
-- The row prints bp:min:max, i.e. the real batch the AI asked for.
function OnOrder(brain, builderName, platoonType, template, location)
    if not Enabled() then return end
    local name = tostring(builderName)
    if not (string.find(name, 'Engineer', 1, true) or string.find(name, 'EngineersWork', 1, true)) then
        return
    end
    local rows = {}
    local count = table.getn(template or {})
    local squad = 3
    while squad <= count do
        local row = template[squad]
        if type(row) == 'table' then
            table.insert(rows, tostring(row[1]) .. ':' .. tostring(row[2]) .. ':' .. tostring(row[3]))
        end
        squad = squad + 1
    end
    Log(brain, tostring(location), 'order', 'builder=' .. name .. ' type=' .. tostring(platoonType)
        .. ' location=' .. tostring(location) .. ' squads=' .. count - 2
        .. ' rows=' .. table.concat(rows, '|'))
end

-- Called once per PBM pass. Rate limited per army so a busy base cannot flood the
-- log, and bounded per army so a long game cannot either.
function Snapshot(brain)
    if not Enabled() then return end
    local army = brain:GetArmyIndex()
    local now = GetGameTimeSeconds()
    if nextSample[army] and now < nextSample[army] then return end
    nextSample[army] = now + BEAT_SECONDS
    Budget(brain)
    Log(brain, 'snapshot', 'snapshot', 'level=' .. Level() .. ' bases=' .. Count(brain.BaseManagers))
    -- PBM.Locations is an ARRAY of location specs (PBMAddBuildLocation appends),
    -- so the base name is spec.LocationType, never the array index. Reading the
    -- index produced "base=1 missing=manager" for every army in game_28251274.
    for _, location in pairs(Locations(brain)) do
        local baseName = type(location) == 'table' and location.LocationType or nil
        if baseName == nil then
            Log(brain, 'snapshot', 'base', 'missing=location_type')
        else
            local manager = brain.BaseManagers and brain.BaseManagers[baseName]
            if manager then
                TraceBase(brain, baseName, manager)
                TraceFactories(brain, baseName, location)
                TraceBonus(brain, baseName, manager)
                TraceEngineerBuilders(brain, baseName)
            else
                -- No manager means no quota, no builders and no bonus state: the
                -- remaining three lines would be identical every beat. Report it
                -- (bounded) instead of spending this base's budget on nothing.
                LogEmptyBase(brain, baseName, 'manager')
            end
        end
    end
end

-- Called from the engineer attach point. Records which builder produced an
-- engineer and whether the base's own quota was already covered - the two facts
-- that separate "quota reached, so production stopped on purpose" from "quota not
-- reached, but no builder fired".
function OnEngineerBuilt(brain, unit, builderName)
    if not Enabled() then return end
    if not unit then return end
    Log(brain, tostring(unit.BaseName), 'engineer', 'builder=' .. tostring(builderName)
        .. ' entity=' .. Read(unit, 'GetEntityId')
        .. ' bp=' .. tostring(unit.UnitId)
        .. ' base=' .. tostring(unit.BaseName)
        .. ' tech=' .. tostring(unit.CoopBonusFactoryTech))
end

-- Exposed for tests only.
function State()
    local lines = 0
    for _, state in pairs(samples) do lines = lines + (state.lines or 0) end
    return { lines = lines, armies = Count(samples) }
end
