-- Canonical blueprint upgrades of named, owned BaseManager structures.
-- No PBM builders, blueprint-ID lists, army/world scans or guessed branches.
local Replacement
for _, mod in pairs(__active_mods or {}) do
    if mod.uid == 'coop_ai_mod_v21' then
        Replacement = import(mod.location .. '/lua/CoopUnitReplacement.lua')
        break
    end
end
assert(Replacement, 'Coop replacement registry not found')

local SlotsPerStep = 4
local MissionEntriesLimit = 64
local RetrySeconds = 60
local StartGraceSeconds = 30

local function State(manager)
    if not manager.CoopStructureAutoState then
        manager.CoopStructureAutoState = { examined = 0, orders = 0, logs = 0 }
    end
    return manager.CoopStructureAutoState
end

local function Trace(manager, event, unit, target)
    local state = State(manager)
    local options = ScenarioInfo and ScenarioInfo.Options or {}
    local mode = options.CoopDiagnosticMode
    if type(mode) ~= 'number' or mode < 2 or mode > 6 or state.logs >= 64 then return end
    state.logs = state.logs + 1
    LOG('[COOP_STRUCTURE_UPGRADE] event=' .. event .. ' base=' .. tostring(manager.BaseName)
        .. ' unit=' .. tostring(unit and unit.EntityId) .. ' target=' .. tostring(target)
        .. ' examined=' .. tostring(state.examined) .. ' orders=' .. tostring(state.orders))
end

local function Registered(manager, unit)
    local brain = manager.AIBrain
    if not brain or not brain.BaseManagers or brain.BaseManagers[manager.BaseName] ~= manager then return false end
    local names = ScenarioInfo and ScenarioInfo.UnitNames and ScenarioInfo.UnitNames[brain:GetArmyIndex()]
    return unit and not unit.Dead and unit.Army == brain:GetArmyIndex()
        and unit.BaseName == manager.BaseName and unit.UnitName and names and names[unit.UnitName] == unit
        and EntityCategoryContains(categories.STRUCTURE, unit)
end

local function Operating(manager)
    local options = ScenarioInfo and ScenarioInfo.Options or {}
    local f = manager.FunctionalityStates
    return options.CoopStructureAutoUpgrade == 2 and manager.Active and f
        and f.Engineers == true and f.BuildEngineers == true
        and type(manager.EngineerQuantity) == 'number' and manager.EngineerQuantity > 0
        and type(manager.CurrentEngineerCount) == 'number'
        and manager.CurrentEngineerCount + manager:GetEngineersBuilding() >= manager.EngineerQuantity
end

local function Busy(unit)
    if unit:GetFractionComplete() ~= 1 or (unit.IsPaused and unit:IsPaused()) then return true end
    for _, name in ipairs({ 'BeingBuilt', 'Building', 'Upgrading', 'Enhancing' }) do
        if unit:IsUnitState(name) then return true end
    end
    -- Includes queued missiles/other work, not just engineer production.
    return unit:GetNumBuildOrders(categories.ALLUNITS) ~= 0
end

local function MissionReserved(manager, unit)
    -- Never extend a map's explicit FinalUnit request, or compete with its
    -- failsafe callback chain. Large/custom tables fail closed, not unbounded.
    local examined = 0
    for _, entry in pairs(manager.UpgradeTable or {}) do
        examined = examined + 1
        if examined > MissionEntriesLimit then return true end
        if type(entry) ~= 'table' or entry.UnitName == unit.UnitName then return true end
    end
    return false
end

-- Uses the final merged runtime blueprint, so a mod can replace UpgradesTo.
-- Ambiguous alternatives and script-only enhancements are deliberately not guessed.
function Resolve(unit)
    local bp = unit.Blueprint
    local general = bp and bp.General
    local id = general and general.UpgradesTo
    if type(id) ~= 'string' or id == '' or id == 'none' or id == unit.UnitId then return nil end
    local target = __blueprints and __blueprints[id]
    local g = target and target.General
    if not g or not target.CategoriesHash or not target.CategoriesHash.STRUCTURE then return nil end
    local base = general.UpgradesFromBase
    if g.UpgradesFrom ~= unit.UnitId and g.UpgradesFromBase ~= unit.UnitId
        and not (type(base) == 'string' and base ~= '' and base ~= 'none' and g.UpgradesFromBase == base) then
        return nil
    end
    if unit.CoopStructureAutoHistory and unit.CoopStructureAutoHistory[id] then return nil end
    if not unit:CanBuild(id) then return nil end
    return id
end

local function Tech(unit)
    if EntityCategoryContains(categories.TECH1, unit) then return 1 end
    if EntityCategoryContains(categories.TECH2, unit) then return 2 end
    if EntityCategoryContains(categories.TECH3, unit) then return 3 end
    return 4 -- Modded higher tiers are not excluded by a stock tech ceiling.
end

local function Candidate(manager, unit)
    return Registered(manager, unit) and not EntityCategoryContains(categories.FACTORY, unit)
        and not unit.SetToUpgrade and not Busy(unit) and not MissionReserved(manager, unit)
        and (unit.CoopStructureAutoRetryAt or 0) <= GetGameTimeSeconds()
end

local function Observe(manager, unit)
    local state = State(manager)
    Replacement.Register(unit, state, function(old, new)
        -- Common registry supplies same-army, complete, exact-pair validation.
        -- Compare-and-swap: do not overwrite another map unit sharing a name.
        local names = ScenarioInfo.UnitNames[manager.AIBrain:GetArmyIndex()]
        if not names or names[old.UnitName] ~= old then return end
        new.UnitName, new.BaseName = old.UnitName, old.BaseName
        new.CoopStructureAutoHistory = old.CoopStructureAutoHistory or {}
        new.CoopStructureAutoHistory[new.UnitId] = true
        names[old.UnitName] = new
        Trace(manager, 'completed', new, new.UnitId)
    end, function(old)
        -- An already issued upgrade must keep its name even after pause/disable.
        return Registered(manager, old)
    end)
end

-- Four named registry entries per call, not a snapshot allocation/world search.
-- A pass finds the lowest-tech/EntityId idle candidate; revalidate before ordering.
function Step(manager)
    local state = State(manager)
    if not Operating(manager) then state.pass = nil; return 0 end
    local now = GetGameTimeSeconds()
    local pending = state.pending
    if pending then
        if Registered(manager, pending.unit) then
            if pending.unit:IsUnitState('Upgrading') or now - pending.at < StartGraceSeconds then return 0 end
        end
        state.pending = nil
    end
    if now < (state.nextOrderAt or 0) then return 0 end
    local names = ScenarioInfo.UnitNames and ScenarioInfo.UnitNames[manager.AIBrain:GetArmyIndex()]
    if type(names) ~= 'table' then state.pass = nil; return 0 end
    local pass = state.pass
    if not pass or pass.names ~= names or (pass.cursor and names[pass.cursor] == nil) then
        pass = { names = names }; state.pass = pass
    end
    local examined = 0
    while examined < SlotsPerStep do
        local key, unit = next(names, pass.cursor)
        pass.cursor = key
        if not key then
            state.pass = nil
            local best = pass.best
            if not pass.upgrading and best and Candidate(manager, best) then
                local target = Resolve(best)
                if target and target == pass.target then
                    Observe(manager, best)
                    best.CoopStructureAutoHistory = best.CoopStructureAutoHistory or {}
                    best.CoopStructureAutoHistory[best.UnitId] = true
                    best.CoopStructureAutoRetryAt = now + RetrySeconds
                    state.pending = { unit = best, at = now }
                    state.nextOrderAt = now + StartGraceSeconds
                    state.orders = state.orders + 1
                    IssueUpgrade({ best }, target)
                    Trace(manager, 'ordered', best, target)
                end
            end
            break
        end
        examined = examined + 1
        state.examined = state.examined + 1
        if Registered(manager, unit) and unit:IsUnitState('Upgrading') then pass.upgrading = true end
        if Candidate(manager, unit) then
            local target = Resolve(unit)
            local tech = Tech(unit)
            if target and (not pass.best or tech < pass.tech
                or (tech == pass.tech and unit.EntityId < pass.best.EntityId)) then
                pass.best, pass.tech, pass.target = unit, tech, target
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
    local errors = 0
    while brain.BaseManagers and brain.BaseManagers[name] == manager do
        local ok, reason = pcall(Step, manager)
        if not ok then
            State(manager).pass = nil
            if errors < 4 then WARN('[COOP_STRUCTURE_UPGRADE] event=worker_error reason=' .. tostring(reason)) end
            errors = errors + 1
        end
        WaitTicks(10)
    end
end

return { Resolve = Resolve, Step = Step, Worker = Worker }
