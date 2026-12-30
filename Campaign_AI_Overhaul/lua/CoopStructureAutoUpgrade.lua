-- Canonical upgrades of owned BaseManager structures, including initial spawns.
-- Exact maintained-template name proofs; no radius/world/blueprint scans or PBM IDs.
-- [DESYNC-FIX Z0] Детерминированный поиск собственной копии мода по префиксу uid.
-- Почему: __active_mods — массив в порядке загрузки модов, а этот порядок у
-- клиентов различается. При двух копиях "первый break" мог выбрать разные
-- копии. Выбираем максимальную ЧИСЛОВУЮ версию (поле version, иначе хвост uid),
-- при равенстве — максимальный uid строкой: одинаково на всех клиентах.
-- См. REPORT.md §4.1. ВНИМАНИЕ: лексикографический max uid выбирать нельзя
-- (_9 > _50, _99 > _126 строково).
local function ResolveSelfMod(prefix, logTag)
    local active = __active_mods
    if type(active) ~= "table" then return nil end
    local best, bestVer, copies = nil, -1, 0
    local plen = string.len(prefix)
    for i = 1, table.getn(active) do
        local m = active[i]
        if type(m) == "table" and type(m.uid) == "string" then
            local low = string.lower(m.uid)
            local head = low:sub(1, plen)
            local boundary = (low:sub(plen + 1, plen + 1) == "_" or string.len(low) == plen)
            if head == prefix and boundary then
                copies = copies + 1
                local ver = tonumber(m.version) or 0
                if ver == 0 then
                    local s = string.find(low, "_%d+$")
                    if s then ver = tonumber(low:sub(s + 1)) or 0 end
                end
                if not best or ver > bestVer
                    or (ver == bestVer and low > string.lower(best.uid)) then
                    best, bestVer = m, ver
                end
            end
        end
    end
    if copies > 1 then
        WARN((logTag or "desync-fix") .. ": " .. copies .. " copies of the mod are enabled; using "
            .. tostring(best.uid) .. " v" .. tostring(bestVer) .. " - remove the old mod folder")
    end
    return best
end

local Replacement
local CAIOResolve
local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
if selfMod then
    Replacement = import(selfMod.location .. '/lua/CoopUnitReplacement.lua')
    pcall(function() CAIOResolve = import(selfMod.location .. '/lua/CAIOResolve.lua') end)
end
assert(Replacement, 'Coop replacement registry not found')

local SlotsPerStep = 4
local RetrySeconds = 60
local StartGraceSeconds = 30

local function State(manager)
    if not manager.CoopStructureAutoState then
        manager.CoopStructureAutoState = { examined = 0, orders = 0, logs = 0, members = {} }
    end
    return manager.CoopStructureAutoState
end

local function Trace(manager, event, unit, target, detail)
    local state = State(manager)
    local level = CAIOResolve and CAIOResolve.LogLevel() or 2
    local sample = event == 'counters' or event == 'counters_scan'
    -- Periodic counter samples are Full-only; bounded events stay in Compact.
    if state.logs >= 96 then return end
    if sample then
        if level ~= 3 then return end
    elseif level < 2 then
        return
    end
    state.logs = state.logs + 1
    LOG('[COOP_STRUCTURE_UPGRADE] event=' .. event .. ' t=' .. tostring(GetGameTimeSeconds())
        .. ' base=' .. tostring(manager.BaseName) .. ' unit=' .. tostring(unit and unit.EntityId)
        .. ' bp=' .. tostring(unit and unit.UnitId) .. ' target=' .. tostring(target) .. ' examined=' .. tostring(state.examined)
        .. ' orders=' .. tostring(state.orders) .. (detail and (' ' .. detail) or ''))
end

local function ManagerLive(manager)
    local brain = manager.AIBrain
    return brain and brain.BaseManagers and brain.BaseManagers[manager.BaseName] == manager
end

local function MemberProof(manager, unit)
    local proof = State(manager).members[unit.UnitName]
    if not proof then return false end
    local levels, templates = manager.LevelNames, manager.AIBrain.BaseTemplates
    return levels and levels[proof.key] == proof.level and proof.level.Name == proof.group
        and type(proof.level.Priority) == 'number' and proof.level.Priority > 0
        and templates and templates[manager.BaseName .. proof.group] == proof.template
        and proof.template.UnitNames == proof.names and proof.names[proof.x] == proof.row
        and proof.row[proof.z] == unit.UnitName
end

local function Registered(manager, unit)
    if not ManagerLive(manager) then return false end
    local brain = manager.AIBrain
    local names = ScenarioInfo and ScenarioInfo.UnitNames and ScenarioInfo.UnitNames[brain:GetArmyIndex()]
    if not unit or unit.Dead or unit.Army ~= brain:GetArmyIndex() or not unit.UnitName
        or not names or names[unit.UnitName] ~= unit
        or not EntityCategoryContains(categories.STRUCTURE, unit) then return false end
    -- An explicit different base is never overridden by template membership.
    return unit.BaseName == manager.BaseName or (unit.BaseName == nil and MemberProof(manager, unit))
end

local function Gate(manager)
    if CAIOResolve then CAIOResolve.Apply() end
    local options = ScenarioInfo and ScenarioInfo.Options or {}
    if options.CoopStructureAutoUpgrade ~= 2 then return 'disabled' end
    if not manager.Active then return 'inactive' end
    local f = manager.FunctionalityStates
    if not f or f.Engineers ~= true or f.BuildEngineers ~= true then return 'engineers_disabled' end
    if type(manager.EngineerQuantity) ~= 'number' or manager.EngineerQuantity <= 0 then return 'zero_quota' end
    if type(manager.CurrentEngineerCount) ~= 'number'
        or manager.CurrentEngineerCount + manager:GetEngineersBuilding() < manager.EngineerQuantity then return 'staffing' end
    return 'ready'
end

local function Busy(unit)
    if unit:GetFractionComplete() ~= 1 or (unit.IsPaused and unit:IsPaused()) then return true end
    for _, name in ipairs({ 'BeingBuilt', 'Building', 'Upgrading', 'Enhancing' }) do
        if unit:IsUnitState(name) then return true end
    end
    return unit:GetNumBuildOrders(categories.ALLUNITS) ~= 0
end

-- An identity-bound witness, NOT a tech/category guess. It is created only at
-- the exact map goal and copied only by the validated completed-replacement bridge.
-- Stock failsafe/callback callers keep their original FinalUnit table unchanged.
function MissionSatisfied(manager, unit, final)
    local proof = unit and unit.CoopStructureAutoSatisfied
    return proof and proof.current == unit and proof.manager == manager and proof.name == unit.UnitName
        and proof.army == unit.Army and proof.army == manager.AIBrain:GetArmyIndex()
        and proof.goals[final] == true and not unit.Dead
        and EntityCategoryContains(categories.STRUCTURE, unit)
        and not EntityCategoryContains(categories.FACTORY, unit) or false
end

-- Every next() transition, including empty groups/rows and mission entries,
-- consumes one slot. No fixed-size rejection of large legitimate bases.
local function FreshScan(manager)
    return { phase = 'levels', levels = manager.LevelNames or {}, templates = manager.AIBrain.BaseTemplates,
        missionSource = manager.UpgradeTable, levelSource = manager.LevelNames,
        missions = manager.UpgradeTable or {}, members = {}, goals = {}, memberCount = 0, missionCount = 0,
        reasons = {}, missionLength = table.getn(manager.UpgradeTable or {}) }
end

local function SafeNext(t, cursor)
    if cursor ~= nil and t[cursor] == nil then return nil, nil, true end
    return next(t, cursor)
end

local function GoalRoom(manager, unit, scan)
    if scan.malformed then return false, 'mission_malformed' end
    local proof = scan.goals[unit.UnitName]
    if not proof then return true end
    if proof.conflict then return false, 'mission_conflict' end
    if scan.missions[proof.key] ~= proof.entry or proof.entry.UnitName ~= unit.UnitName
        or proof.entry.FinalUnit ~= proof.final then return false, 'mission_changed' end
    if unit.UnitId == proof.final or MissionSatisfied(manager, unit, proof.final) then return true, nil, proof.final end
    return false, 'mission_pending'
end

-- Final merged runtime blueprint; alternatives without a canonical path are not guessed.
function Resolve(unit)
    local bp = unit.Blueprint
    local general = bp and bp.General
    local id = general and general.UpgradesTo
    if type(id) ~= 'string' or id == '' or id == 'none' or id == unit.UnitId then return nil, 'no_canonical' end
    local target = __blueprints and __blueprints[id]
    local g = target and target.General
    if not g or not target.CategoriesHash or not target.CategoriesHash.STRUCTURE then return nil, 'target_missing' end
    local base = general.UpgradesFromBase
    if g.UpgradesFrom ~= unit.UnitId and g.UpgradesFromBase ~= unit.UnitId
        and not (type(base) == 'string' and base ~= '' and base ~= 'none' and g.UpgradesFromBase == base) then
        return nil, 'reverse_metadata'
    end
    if unit.CoopStructureAutoHistory and unit.CoopStructureAutoHistory[id] then return nil, 'cycle' end
    if not unit:CanBuild(id) then return nil, 'cannot_build' end
    return id
end

local function Tech(unit)
    if EntityCategoryContains(categories.TECH1, unit) then return 1 end
    if EntityCategoryContains(categories.TECH2, unit) then return 2 end
    if EntityCategoryContains(categories.TECH3, unit) then return 3 end
    return 4
end

local function Candidate(manager, unit, scan)
    if not Registered(manager, unit) then return false, 'unregistered' end
    if EntityCategoryContains(categories.FACTORY, unit) then return false, 'factory' end
    if Busy(unit) then return false, 'busy' end
    -- SetToUpgrade can remain latched after a successful mission upgrade. Only
    -- ignore that stale flag when its exact goal is demonstrably satisfied.
    local allowed, reason, final = GoalRoom(manager, unit, scan)
    if not allowed then return false, reason end
    if unit.SetToUpgrade and not final then return false, 'reserved' end
    if (unit.CoopStructureAutoRetryAt or 0) > GetGameTimeSeconds() then return false, 'retry' end
    return true, nil, final
end

local function Observe(manager, unit)
    Replacement.Register(unit, State(manager), function(old, new)
        local names = ScenarioInfo.UnitNames[manager.AIBrain:GetArmyIndex()]
        if not names or names[old.UnitName] ~= old then return end
        new.UnitName, new.BaseName = old.UnitName, manager.BaseName
        new.CoopStructureAutoHistory = old.CoopStructureAutoHistory or {}
        new.CoopStructureAutoHistory[new.UnitId] = true
        local proof = old.CoopStructureAutoSatisfied
        if proof and proof.current == old and proof.manager == manager and proof.name == old.UnitName
            and proof.army == old.Army then
            new.CoopStructureAutoSatisfied = { current = new, manager = manager, name = new.UnitName,
                army = new.Army, goals = proof.goals }
        end
        names[old.UnitName] = new
        Trace(manager, 'completed', new, new.UnitId)
    end, function(old) return Registered(manager, old) end)
end

local function Summarize(manager, scan)
    local state, now = State(manager), GetGameTimeSeconds()
    if now < (state.nextSummaryAt or 0) then return end
    state.nextSummaryAt = now + 30
    -- Fixed vocabulary/order: bounded output, no per-unit logging or table sorting.
    local r = scan.reasons
    local detail = 'members=' .. scan.memberCount .. ' missions=' .. scan.missionCount
        .. ' upgrading=' .. tostring((scan.upgrading or 0) > 0)
    for _, key in ipairs({ 'unregistered', 'factory', 'busy', 'mission_malformed', 'mission_conflict',
        'mission_changed', 'mission_pending', 'reserved', 'retry', 'no_canonical', 'target_missing',
        'reverse_metadata', 'cycle', 'cannot_build', 'eligible' }) do
        detail = detail .. ' ' .. key .. '=' .. tostring(r[key] or 0)
    end
    Trace(manager, 'scan', nil, nil, detail)
end

local function Finish(manager, scan)
    local state, now = State(manager), GetGameTimeSeconds()
    Summarize(manager, scan)
    local unit = scan.best
    -- Only observed non-factory upgrades latch the pass (see the scanning block
    -- below). Factory upgrades belong to the stock factory scheduler, so they
    -- must never starve non-factory orders: that starved game_28250996.
    if (scan.upgrading or 0) > 0 or not unit then return end
    local allowed, _, final = Candidate(manager, unit, scan)
    if not allowed then return end
    local target = Resolve(unit)
    if not target or target ~= scan.target then return end
    -- Claim only after exact owned-name and maintained-membership proof.
    -- This also makes simultaneous other-base scans defer to this base.
    unit.BaseName = manager.BaseName
    Observe(manager, unit)
    local proof = unit.CoopStructureAutoSatisfied
    local goals = {}
    if proof and proof.current == unit and proof.manager == manager and proof.army == unit.Army
        and proof.name == unit.UnitName then goals = proof.goals end
    if final and unit.UnitId == final then goals[final] = true end
    unit.CoopStructureAutoSatisfied = { current = unit, manager = manager, name = unit.UnitName,
        army = unit.Army, goals = goals }
    unit.CoopStructureAutoHistory = unit.CoopStructureAutoHistory or {}
    unit.CoopStructureAutoHistory[unit.UnitId] = true
    unit.CoopStructureAutoRetryAt = now + RetrySeconds
    state.pending = { unit = unit, at = now }
    state.nextOrderAt = now + StartGraceSeconds
    state.orders = state.orders + 1
    IssueUpgrade({ unit }, target)
    Trace(manager, 'ordered', unit, target)
end

function Step(manager)
    local state = State(manager)
    if not ManagerLive(manager) then state.scan = nil; return 0 end
    local gate = Gate(manager)
    if state.gate ~= gate then Trace(manager, 'gate', nil, nil, 'reason=' .. gate); state.gate = gate end
    if gate ~= 'ready' then state.scan = nil; return 0 end
    local now = GetGameTimeSeconds()
    if state.pending then
        local unit = state.pending.unit
        if Registered(manager, unit) and (unit:IsUnitState('Upgrading') or now - state.pending.at < StartGraceSeconds) then return 0 end
        state.pending = nil
    end
    if now < (state.nextOrderAt or 0) then return 0 end
    local names = ScenarioInfo.UnitNames and ScenarioInfo.UnitNames[manager.AIBrain:GetArmyIndex()]
    if type(names) ~= 'table' then
        if not state.registryMissing then Trace(manager, 'registry_missing'); state.registryMissing = true end
        return 0
    end
    state.registryMissing = nil
    local scan = state.scan
    if not scan or scan.names ~= names or scan.levelSource ~= manager.LevelNames
        or scan.templates ~= manager.AIBrain.BaseTemplates or scan.missionSource ~= manager.UpgradeTable
        or scan.missionLength ~= table.getn(manager.UpgradeTable or {}) then
        scan = FreshScan(manager); scan.names = names; state.scan = scan
    end
    local examined = 0
    while examined < SlotsPerStep do
        examined = examined + 1; state.examined = state.examined + 1
        if scan.phase == 'levels' then
            local key, level, invalid = SafeNext(scan.levels, scan.levelKey)
            if invalid then state.scan = nil; break end
            scan.levelKey = key
            if key == nil then
                state.members = scan.members; scan.phase = 'missions'
            elseif type(level) == 'table' and type(level.Name) == 'string'
                and type(level.Priority) == 'number' and level.Priority > 0 then
                local template = scan.templates and scan.templates[manager.BaseName .. level.Name]
                if template and type(template.UnitNames) == 'table' then
                    scan.level, scan.group, scan.template, scan.memberNames = level, level.Name, template, template.UnitNames
                    scan.x, scan.phase = nil, 'rows'
                end
            end
        elseif scan.phase == 'rows' then
            local x, row, invalid = SafeNext(scan.memberNames, scan.x)
            if invalid then state.scan = nil; break end
            scan.x = x
            if x == nil then scan.phase = 'levels'
            elseif type(row) == 'table' then scan.row, scan.z, scan.phase = row, nil, 'members' end
        elseif scan.phase == 'members' then
            local z, name, invalid = SafeNext(scan.row, scan.z)
            if invalid then state.scan = nil; break end
            scan.z = z
            if z == nil then scan.phase = 'rows'
            elseif type(name) == 'string' then
                if not scan.members[name] then scan.memberCount = scan.memberCount + 1 end
                scan.members[name] = { key = scan.levelKey, level = scan.level, group = scan.group,
                    template = scan.template, names = scan.memberNames, x = scan.x, row = scan.row, z = z }
            end
        elseif scan.phase == 'missions' or scan.phase == 'verify' then
            local key, entry, invalid = SafeNext(scan.missions, scan.missionKey)
            if invalid then state.scan = nil; break end
            scan.missionKey = key
            if key == nil then
                if scan.phase == 'verify' then state.scan = nil; Finish(manager, scan); break end
                scan.phase = 'units'
            else
                scan.missionCount = scan.missionCount + 1
                if type(entry) ~= 'table' or type(entry.UnitName) ~= 'string' or type(entry.FinalUnit) ~= 'string' then
                    scan.malformed = true
                elseif scan.goals[entry.UnitName] then scan.goals[entry.UnitName].conflict = true
                else scan.goals[entry.UnitName] = { key = key, entry = entry, final = entry.FinalUnit } end
            end
        else
            local key, unit, invalid = SafeNext(names, scan.cursor)
            if invalid then state.scan = nil; break end
            scan.cursor = key
            if key == nil then
                -- Re-read mission policy after the (possibly long) unit pass.
                -- Same-length slot rewrites before preflight cannot go unnoticed.
                scan.phase, scan.goals, scan.missionKey = 'verify', {}, nil
                scan.missionCount, scan.malformed = 0, nil
                break
            end
            -- Only a non-factory structure in flight blocks this pass: factory
            -- upgrades belong to the stock factory scheduler and must never
            -- starve non-factory orders (game_28250996).
            if Registered(manager, unit) and unit:IsUnitState('Upgrading')
                and not EntityCategoryContains(categories.FACTORY, unit) then
                scan.upgrading = (scan.upgrading or 0) + 1
            end
            local allowed, reason = Candidate(manager, unit, scan)
            local target
            if allowed then target, reason = Resolve(unit) end
            reason = reason or 'eligible'
            scan.reasons[reason] = (scan.reasons[reason] or 0) + 1
            if target then
                local tech = Tech(unit)
                if not scan.best or tech < scan.tech or (tech == scan.tech and (tonumber(unit.EntityId) or 0) < (tonumber(scan.best.EntityId) or 0)) then
                    scan.best, scan.tech, scan.target = unit, tech, target
                end
            end
        end
    end
    return examined
end

function Worker(manager)
    local brain, name = manager.AIBrain, manager.BaseName
    local phase = brain:GetArmyIndex()
    for i = 1, string.len(name) do phase = math.mod(phase * 33 + string.byte(name, i), 10) end
    WaitTicks(1 + phase)
    Trace(manager, 'worker_started')
    local errors = 0
    while brain.BaseManagers and brain.BaseManagers[name] == manager do
        local ok, reason = pcall(Step, manager)
        if not ok then
            State(manager).scan = nil
            if errors < 4 then WARN('[COOP_STRUCTURE_UPGRADE] event=worker_error reason=' .. tostring(reason)) end
            errors = errors + 1
        end
        WaitTicks(10)
    end
end

return { Resolve = Resolve, Step = Step, Worker = Worker, MissionSatisfied = MissionSatisfied }
