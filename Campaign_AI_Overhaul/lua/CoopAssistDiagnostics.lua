-- Optional diagnostic observations. Never changes orders, reservations or policies.
-- Module-local state is not a save/load persistence mechanism.
local watched = {}
local nextSample = {}
local counts = {}
local lastDecision = {}
local failures = {}
local MAX_EVENTS = 1200
local MAX_WATCHED = 64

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

local function Read(obj, method, arg)
    if not obj then return 'absent' end
    local fetched, fn = pcall(function() return obj[method] end)
    if not fetched then return 'read_error' end
    if fn == nil or not Callable(fn) then return 'absent' end
    local ok, value = pcall(function()
        if arg then return fn(obj, arg) end
        return fn(obj)
    end)
    if not ok then return 'read_error' end
    if value == nil then return 'absent' end
    return value
end

local function Id(unit)
    if not unit then return 'absent' end
    local ok, value = pcall(function() return unit.EntityId end)
    if not ok then return 'read_error' end
    return tostring(value)
end

local function Emit(brain, event, message)
    local army = brain:GetArmyIndex()
    local count = counts[army] or 0
    if count >= MAX_EVENTS then return end
    counts[army] = count + 1
    LOG(string.format('[COOP_ASSIST_DIAG] t=%.1f army=%s %s %s', GetGameTimeSeconds(), tostring(army), event, message))
    if count == MAX_EVENTS - 1 then
        LOG(string.format('[COOP_ASSIST_DIAG] t=%.1f army=%s event_limit subsequent_events_not_logged=true', GetGameTimeSeconds(), tostring(army)))
    end
end

local function ReportFailure(brain, operation, err)
    -- Error reporting must not propagate into the simulation logic.
    pcall(function()
        local key = tostring(brain:GetArmyIndex()) .. ':' .. operation
        if failures[key] then return end
        failures[key] = true
        Emit(brain, 'diagnostic_error', 'operation=' .. operation .. ' error=' .. tostring(err))
    end)
end

local function Details(unit, manager)
    local permanent = manager and manager.PermanentAssisters and manager.PermanentAssisters[unit] or false
    local leaders = manager and manager.ConstructionEngineers or {}
    local n = 0
    local guarded = Read(unit, 'GetGuardedUnit')
    local guardRead = guarded
    if guarded == 'absent' or guarded == 'read_error' then guarded = nil end
    local registered = false
    for _, leader in pairs(leaders) do
        n = n + 1
        if guarded and leader == guarded then registered = true end
    end
    local guardBuilding = guardRead
    if guarded then guardBuilding = Read(guarded, 'IsUnitState', 'Building') end
    return ' entity=' .. Id(unit) .. ' bp=' .. tostring(unit and unit.UnitId)
        .. ' base=' .. tostring(unit and unit.BaseName)
        .. ' guarded=' .. Id(guarded) .. ' guarded_building=' .. tostring(guardBuilding)
        .. ' guarded_registered=' .. tostring(registered) .. ' permanent=' .. tostring(permanent)
        .. ' leaders=' .. n .. ' construction_assist=' .. tostring(manager and manager.ConstructionAssistBool)
        .. ' limit_option=' .. tostring(ScenarioInfo.Options.CoopAssistHandoffLimit)
end

local function DecisionImpl(brain, unit, manager, reason)
    local army = brain:GetArmyIndex()
    local key = tostring(army) .. ':' .. Id(unit) .. ':' .. tostring(reason)
    local now = GetGameTimeSeconds()
    if lastDecision[key] and now < lastDecision[key] then return end
    -- Bound the throttle map via the event budget: no keys after the cap.
    if (counts[army] or 0) >= MAX_EVENTS then return end
    lastDecision[key] = now + 30
    Emit(brain, 'decision', 'reason=' .. reason .. Details(unit, manager))
end

function Decision(brain, unit, manager, reason)
    if not Enabled() then return end
    local ok, err = pcall(DecisionImpl, brain, unit, manager, reason)
    if not ok then ReportFailure(brain, "decision", err) end
end

local function SlotImpl(unit, manager, leader, reason, count, limit)
    local brain = unit.Brain or unit:GetAIBrain()
    local army = brain:GetArmyIndex()
    local key = tostring(army) .. ':slot:' .. Id(unit) .. ':' .. Id(leader) .. ':' .. reason
    local now = GetGameTimeSeconds()
    if lastDecision[key] and now < lastDecision[key] then return end
    if (counts[army] or 0) >= MAX_EVENTS then return end
    lastDecision[key] = now + 30
    Emit(brain, 'slot', 'reason=' .. reason .. Details(unit, manager) .. ' leader=' .. Id(leader)
        .. ' guards_plus_pending=' .. tostring(count) .. ' limit=' .. tostring(limit))
end

function Slot(unit, manager, leader, reason, count, limit)
    if not Enabled() then return end
    pcall(SlotImpl, unit, manager, leader, reason, count, limit)
end

local function OrderImpl(brain, unit, manager, target, kind, path)
    local army = brain:GetArmyIndex()
    local guards = Read(target, 'GetGuards')
    local guardCount = type(guards) == 'table' and table.getn(guards) or tostring(guards)
    local rawReservations = 0
    for _, entry in pairs(manager and manager.CoopConstructionAssistReservations or {}) do
        if entry.leader == target then rawReservations = rawReservations + 1 end
    end
    Emit(brain, 'order', 'kind=' .. kind .. ' path=' .. path .. Details(unit, manager)
        .. ' target=' .. Id(target) .. ' target_bp=' .. tostring(target and target.UnitId)
        .. ' target_guards=' .. tostring(guardCount) .. ' raw_reservations=' .. rawReservations)
    local list = watched[army]
    if not list then list = {}; watched[army] = list end
    local count = 0
    for _, _ in pairs(list) do count = count + 1 end
    if not list[unit] and count >= MAX_WATCHED then
        Emit(brain, 'watch_skipped', 'entity=' .. Id(unit) .. ' reason=capacity')
        return
    end
    list[unit] = {target=target, kind=kind, path=path, untilTime=GetGameTimeSeconds()+120}
end

function Order(brain, unit, manager, target, kind, path)
    if not Enabled() then return end
    local ok, err = pcall(OrderImpl, brain, unit, manager, target, kind, path)
    if not ok then ReportFailure(brain, "order", err) end
end

local function SnapshotImpl(brain)
    local army = brain:GetArmyIndex()
    local now = GetGameTimeSeconds()
    if nextSample[army] and now < nextSample[army] then return end
    nextSample[army] = now + 10
    local list = watched[army]
    if not list then return end
    for unit, entry in pairs(list) do
        local target = entry.target
        local guarded = Read(unit, 'GetGuardedUnit')
        local guardedId = (guarded == 'absent' or guarded == 'read_error') and guarded or Id(guarded)
        local progress = Read(target, 'GetFractionComplete')
        local targetBuilding = Read(target, 'IsUnitState', 'Building')
        local currentBuild = target and target.UnitBeingBuilt
        Emit(brain, 'observe', 'entity=' .. Id(unit) .. ' path=' .. entry.path
            .. ' kind=' .. entry.kind .. ' target=' .. Id(target) .. ' guarded=' .. tostring(guardedId)
            .. ' engineer_dead=' .. tostring(unit.Dead) .. ' target_dead=' .. tostring(target and target.Dead)
            .. ' idle=' .. tostring(Read(unit, 'IsIdleState')) .. ' building=' .. tostring(Read(unit, 'IsUnitState', 'Building'))
            .. ' repairing=' .. tostring(Read(unit, 'IsUnitState', 'Repairing'))
            .. ' target_building=' .. tostring(targetBuilding) .. ' target_progress=' .. tostring(progress)
            .. ' target_unit_being_built=' .. Id(currentBuild)
            .. ' built_progress=' .. tostring(Read(currentBuild, 'GetFractionComplete')) .. ' watched_seconds_left=' .. math.max(0, entry.untilTime-now))
        if unit.Dead or (target and target.Dead) or now >= entry.untilTime then
            Emit(brain, 'watch_end', 'entity=' .. Id(unit) .. ' target=' .. Id(target)
                .. ' reason=' .. (unit.Dead and 'engineer_dead' or (target and target.Dead and 'target_dead' or 'timeout'))
                .. ' outcome=unknown')
            list[unit] = nil
        end
    end
end

function Snapshot(brain)
    if not Enabled() then return end
    local ok, err = pcall(SnapshotImpl, brain)
    if not ok then ReportFailure(brain, "snapshot", err) end
end
