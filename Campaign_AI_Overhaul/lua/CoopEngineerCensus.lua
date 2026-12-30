-- Bounded, read-only rotating engineer census. No orders, waits, RNG or unit writes.
-- Module-local scheduling is diagnostic only and is not persisted across saves.
local nextSample = {}
local cursor = {}
local sampleNo = {}
local failures = {}
local INTERVAL = 30
local MAX_UNITS = 32
local MAX_FALLBACK_PLATOONS = 128
local MAX_FALLBACK_UNITS = 1024

-- CAIO:DEBUG Trace mode: 1 Disabled, 2 Sampling, 3 Full. Traces are
-- silent when the log level itself is Disabled.
local function TraceMode()
    if not (ScenarioInfo and ScenarioInfo.Options) then return 1 end
    local level = tonumber(ScenarioInfo.Options.CAIOLogLevel) or 2
    if level <= 1 then return 1 end
    return tonumber(ScenarioInfo.Options.CAIOTraceMode) or 1
end

function Enabled()
    return TraceMode() >= 2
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

local function Read(obj, method, argument)
    if not obj then return nil, 'absent' end
    local fetched, fn = pcall(function() return obj[method] end)
    if not fetched then return nil, 'read_error' end
    if fn == nil or not Callable(fn) then return nil, 'absent' end
    local ok, result = pcall(function()
        if argument ~= nil then return fn(obj, argument) end
        return fn(obj)
    end)
    if not ok then return nil, 'read_error' end
    if result == nil then return nil, 'absent' end
    return result, nil
end

local function Value(value, missing)
    if missing then return missing end
    if value == nil then return 'absent' end
    return tostring(value)
end

local function Method(obj, method, argument)
    local result, problem = Read(obj, method, argument)
    return Value(result, problem)
end

local function NumericId(unit)
    if not unit then return nil end
    local fetched, rawId = pcall(function() return unit.EntityId end)
    if not fetched then return nil end
    local id = tonumber(rawId)
    if id then return id end
    local value = Read(unit, 'GetEntityId')
    return tonumber(value)
end

local function Id(unit)
    if not unit then return 'absent' end
    return Value(NumericId(unit))
end

local function Position(unit)
    local pos, err = Read(unit, 'GetPosition')
    if err then return nil, err end
    if type(pos) ~= 'table' or type(pos[1]) ~= 'number' or type(pos[2]) ~= 'number' or type(pos[3]) ~= 'number' then
        return nil, 'invalid'
    end
    return pos, nil
end

local function Distance(pos, manager)
    local base = manager and manager.Position
    if not pos or type(base) ~= 'table' or type(base[1]) ~= 'number' or type(base[3]) ~= 'number' then return nil end
    local x, z = pos[1] - base[1], pos[3] - base[3]
    return math.sqrt(x * x + z * z)
end

local function Nearest(brain, pos)
    local best, bestDist, bestName
    for name, manager in pairs(brain.BaseManagers or {}) do
        local distance = Distance(pos, manager)
        if distance and (not bestDist or distance < bestDist or (distance == bestDist and tostring(name) < tostring(bestName))) then
            best, bestDist, bestName = manager, distance, name
        end
    end
    return best, bestDist, bestName
end

local function IsLeader(manager, unit)
    if not manager or not manager.ConstructionEngineers then return 'absent' end
    for _, leader in pairs(manager.ConstructionEngineers) do
        if leader == unit then return 'true' end
    end
    return 'false'
end

local function Queue(unit)
    local queue, err = Read(unit, 'GetCommandQueue')
    if err then return err, err end
    if type(queue) ~= 'table' then return 'invalid', 'invalid' end
    local count = table.getn(queue)
    local first = queue[1]
    if type(first) ~= 'table' then return count, 'absent' end
    -- Engine versions may expose different names; do not infer semantics.
    return count, Value(first.commandType or first.CommandType or first.type)
end

local function UnitLine(brain, unit, pool, sample, source)
    local pos, posErr = Position(unit)
    local nearest, distance, nearestName = Nearest(brain, pos)
    local manager = brain.BaseManagers and brain.BaseManagers[unit.BaseName]
    local ownDistance = Distance(pos, manager)
    local platoon = unit.PlatoonHandle
    local poolStatus = 'unknown'
    if pool and platoon then poolStatus = tostring(pool == platoon) end
    local guard, guardErr = Read(unit, 'GetGuardedUnit')
    local guardId = guardErr or Id(guard)
    local qCount, qFirst = Queue(unit)
    local position = posErr or string.format('%.1f,%.1f,%.1f', pos[1], pos[2], pos[3])
    local permanent = 'absent'
    if manager and manager.PermanentAssisters then permanent = tostring(manager.PermanentAssisters[unit] == true) end
    local nearInside = 'unknown'
    if nearest and distance and type(nearest.Radius) == 'number' then nearInside = tostring(distance <= nearest.Radius) end
    local baseInside = 'unknown'
    if manager and ownDistance and type(manager.Radius) == 'number' then baseInside = tostring(ownDistance <= manager.Radius) end
    return 'sample=' .. sample .. ' source=' .. source .. ' entity=' .. Id(unit) .. ' object=' .. tostring(unit)
        .. ' bp=' .. Value(unit.UnitId) .. ' owner=' .. Method(unit, 'GetArmy')
        .. ' base=' .. Value(unit.BaseName) .. ' pos=' .. position
        .. ' nearest_base=' .. Value(nearestName) .. ' nearest_distance=' .. (distance and string.format('%.1f', distance) or 'absent')
        .. ' nearest_radius=' .. Value(nearest and nearest.Radius) .. ' nearest_inside=' .. nearInside
        .. ' assigned_distance=' .. (ownDistance and string.format('%.1f', ownDistance) or 'absent')
        .. ' assigned_radius=' .. Value(manager and manager.Radius) .. ' assigned_inside=' .. baseInside
        .. ' platoon=' .. Value(platoon) .. ' army_pool=' .. poolStatus
        .. ' idle=' .. Method(unit, 'IsIdleState') .. ' building=' .. Method(unit, 'IsUnitState', 'Building')
        .. ' repairing=' .. Method(unit, 'IsUnitState', 'Repairing') .. ' guarded=' .. guardId
        .. ' queue_count=' .. tostring(qCount) .. ' queue_first_type=' .. tostring(qFirst)
        .. ' permanent_registry=' .. permanent .. ' construction_leader=' .. IsLeader(manager, unit)
        .. ' base_engineers=' .. Value(manager and manager.CurrentEngineerCount)
        .. ' base_target=' .. Value(manager and manager.EngineerQuantity)
        .. ' base_building=' .. Value(manager and manager.EngineersBuilding)
end

local function SnapshotImpl(brain)
    local army = brain:GetArmyIndex()
    local now = GetGameTimeSeconds()
    if nextSample[army] and now < nextSample[army] then return end
    nextSample[army] = now + INTERVAL
    local category = categories.ENGINEER + categories.SUBCOMMANDER
    local units, queryError
    -- GetListOfUnits needs a second (idle) argument in FAF; invoke it explicitly.
    local queryOk, queryResult = pcall(function() return brain:GetListOfUnits(category, false) end)
    if queryOk and type(queryResult) == 'table' then units, queryError = queryResult, nil
    elseif queryOk then units, queryError = {}, 'invalid_result'
    else units, queryError = {}, 'read_error' end
    local live, seen = {}, {}
    local rawSeen, rawDead, rawNoId, rawError = 0, 0, 0, 0
    local fallbackSeen, fallbackAdded, fallbackRejected = 0, 0, 0
    local platoonsSeen, registrySeen, fallbackTruncated, fallbackErrors = 0, 0, false, 0
    local function Add(unit, source, checkCategory)
        if not unit then return 'invalid' end
        if unit.Dead then return 'dead' end
        local id = NumericId(unit)
        if not id then return 'no_id' end
        if checkCategory then
            local owner, ownerError = Read(unit, 'GetArmy')
            if ownerError or tonumber(owner) ~= army then return 'owner' end
            if not EntityCategoryContains(category, unit) then return 'category' end
        end
        if seen[id] then return 'duplicate' end
        seen[id] = true
        table.insert(live, {unit=unit, id=id, source=source})
        return 'added'
    end
    for _, unit in pairs(units) do
        rawSeen = rawSeen + 1
        local ok, result = pcall(Add, unit, 'query', false)
        if not ok then rawError = rawError + 1
        elseif result == 'dead' then rawDead = rawDead + 1
        elseif result == 'no_id' then rawNoId = rawNoId + 1 end
    end
    local pool, poolErr = Read(brain, 'GetPlatoonUniquelyNamed', 'ArmyPool')
    local fallback = table.getn(live) == 0 or rawNoId > 0 or rawError > 0 or queryError ~= nil
    local platoonRead = 'not_needed'
    if fallback then
        local function ScanPlatoon(platoon, source)
            if not platoon then return end
            if platoonsSeen >= MAX_FALLBACK_PLATOONS then fallbackTruncated = true; return end
            platoonsSeen = platoonsSeen + 1
            local members, memberError = Read(platoon, 'GetPlatoonUnits')
            if memberError or type(members) ~= 'table' then fallbackErrors = fallbackErrors + 1; return end
            for _, unit in pairs(members) do
                if fallbackSeen >= MAX_FALLBACK_UNITS then fallbackTruncated = true; break end
                fallbackSeen = fallbackSeen + 1
                local ok, result = pcall(Add, unit, source, true)
                if ok and result == 'added' then fallbackAdded = fallbackAdded + 1
                elseif not ok then fallbackErrors = fallbackErrors + 1
                elseif result ~= 'duplicate' then fallbackRejected = fallbackRejected + 1 end
            end
        end
        -- Registries are another bounded source when the native query returns no usable units.
        local function ScanRegistered(unit)
            if fallbackSeen >= MAX_FALLBACK_UNITS then fallbackTruncated = true; return end
            fallbackSeen = fallbackSeen + 1
            registrySeen = registrySeen + 1
            local ok, result = pcall(Add, unit, 'registry', true)
            if ok and result == 'added' then fallbackAdded = fallbackAdded + 1
            elseif not ok then fallbackErrors = fallbackErrors + 1
            elseif result ~= 'duplicate' then fallbackRejected = fallbackRejected + 1 end
        end
        for _, manager in pairs(brain.BaseManagers or {}) do
            for _, unit in pairs(manager.ConstructionEngineers or {}) do
                if fallbackSeen >= MAX_FALLBACK_UNITS then fallbackTruncated = true; break end
                ScanRegistered(unit)
            end
            for unit, present in pairs(manager.PermanentAssisters or {}) do
                if fallbackSeen >= MAX_FALLBACK_UNITS then fallbackTruncated = true; break end
                if present then ScanRegistered(unit) end
            end
            if fallbackSeen >= MAX_FALLBACK_UNITS then fallbackTruncated = true; break end
        end
        -- Pool first: not every implementation includes it in GetPlatoonsList.
        ScanPlatoon(pool, 'pool')
        local platoons, err = Read(brain, 'GetPlatoonsList')
        platoonRead = err or (type(platoons) == 'table' and 'ok' or 'invalid_result')
        if type(platoons) == 'table' then
            for _, platoon in pairs(platoons) do
                if platoonsSeen >= MAX_FALLBACK_PLATOONS or fallbackSeen >= MAX_FALLBACK_UNITS then
                    fallbackTruncated = true
                    break
                end
                if platoon ~= pool then ScanPlatoon(platoon, 'platoon') end
            end
        end
    end
    table.sort(live, function(a, b) return a.id < b.id end)
    local total = table.getn(live)
    local count = math.min(total, MAX_UNITS)
    sampleNo[army] = (sampleNo[army] or 0) + 1
    local sample = sampleNo[army]
    local start = cursor[army] or 1
    if start > total then start = 1 end
    LOG(string.format('[COOP_ENGINEER_CENSUS] t=%.1f army=%s snapshot sample=%s total=%s emitted=%s start=%s pool_read=%s',
        now, tostring(army), tostring(sample), tostring(total), tostring(count), tostring(start), poolErr or 'ok')
        .. ' query=' .. tostring(queryError or 'ok') .. ' raw=' .. rawSeen .. ' raw_dead=' .. rawDead
        .. ' raw_no_id=' .. rawNoId .. ' raw_error=' .. rawError .. ' fallback=' .. tostring(fallback)
        .. ' platoon_read=' .. platoonRead .. ' platoons_scanned=' .. platoonsSeen
        .. ' registry_seen=' .. registrySeen .. ' fallback_seen=' .. fallbackSeen .. ' fallback_added=' .. fallbackAdded
        .. ' fallback_rejected=' .. fallbackRejected .. ' fallback_errors=' .. fallbackErrors
        .. ' fallback_truncated=' .. tostring(fallbackTruncated))
    local index = start
    for i = 1, count do
        local entry = live[index]
        local unit = entry.unit
        local ok, line = pcall(UnitLine, brain, unit, pool, sample, entry.source)
        if ok then
            LOG(string.format('[COOP_ENGINEER_CENSUS] t=%.1f army=%s unit %s', now, tostring(army), line))
        else
            LOG(string.format('[COOP_ENGINEER_CENSUS] t=%.1f army=%s unit_error sample=%s entity=%s error=%s',
                now, tostring(army), tostring(sample), tostring(entry.id), tostring(line)))
        end
        index = index + 1
        if index > total then index = 1 end
    end
    cursor[army] = index
end

function Snapshot(brain)
    if not Enabled() then return end
    local ok, err = pcall(SnapshotImpl, brain)
    if not ok then
        pcall(function()
            local army = brain:GetArmyIndex()
            if failures[army] then return end
            failures[army] = true
            LOG(string.format('[COOP_ENGINEER_CENSUS] t=%.1f army=%s diagnostic_error error=%s',
                GetGameTimeSeconds(), tostring(army), tostring(err)))
        end)
    end
end
