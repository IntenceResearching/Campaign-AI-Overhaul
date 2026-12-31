-- Optional bonus factory engineers, produced through the existing PBM.
-- These units are deliberately separate from BaseManager EngineerQuantity,
-- CurrentEngineerCount, PermanentAssisters and NumPermanentAssisting.
local TriggerFile = import('/lua/scenariotriggers.lua')
local UpgradeTemplates = import('/lua/upgradetemplates.lua')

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

local CAIOResolve
local function ResolveModule()
    if CAIOResolve ~= nil then return CAIOResolve or nil end
    CAIOResolve = false
    local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
    if selfMod then
        local ok, module = pcall(import, selfMod.location .. '/lua/CAIOResolve.lua')
        if ok and type(module) == 'table' then CAIOResolve = module end
    end
    return CAIOResolve or nil
end

local PendingGraceSeconds = 30
local AssistantCheckTicks = 150

-- Hard ceiling on bonus engineers for ONE base.
--
-- The per-factory option limit is not a base ceiling. With I = CoopFactoryEngineerAssist
-- and N registered factories the module happily staffs N*I units: game_28251918 ran
-- Ultrahard (I = 8) on a base with 8 registered factories and reached members=64 by
-- t=367, then stayed there for the remaining 363 seconds. That is 64 units built and
-- adopted for no further benefit, on top of the mission's own 20-engineer quota.
--
-- 24 is deliberately generous: it is three times the Ultrahard per-factory limit and
-- comfortably covers a wide base, while stopping the N*I runaway allowed.
local MAX_BONUS_PER_BASE = 24

-- Canonical upgrade resolution shared with the structure policy module. The
-- stock StructureUpgradeTemplates intentionally list no support factory chains
-- (campaign z*95xx -> z*96xx); those factories declare their own
-- General.UpgradesTo and are resolved by the same canonical checks.
local StructureUpgrades
local function CanonicalUpgradeModule()
    if StructureUpgrades ~= nil then return StructureUpgrades or nil end
    StructureUpgrades = false
    local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
    if selfMod then
        local ok, module = pcall(import, selfMod.location .. '/lua/CoopStructureAutoUpgrade.lua')
        if ok and type(module) == 'table' then StructureUpgrades = module end
    end
    return StructureUpgrades or nil
end

local function OptionLimit()
    local resolve = ResolveModule()
    if resolve then resolve.Apply() end
    local value = ScenarioInfo and ScenarioInfo.Options and ScenarioInfo.Options.CoopFactoryEngineerAssist
    value = tonumber(value)
    if not value then return 0 end
    -- The visible Disabled choice has key 0. The lobby `default` field is a
    -- 1-based index into the values array; it is not the selected value key.
    value = math.floor(value)
    if value < 0 then return 0 end
    if value > 8 then return 8 end
    return value
end

local function FactoryTech(unit)
    if not unit or unit.Dead then return 0 end
    if EntityCategoryContains(categories.TECH3, unit) then return 3 end
    if EntityCategoryContains(categories.TECH2, unit) then return 2 end
    if EntityCategoryContains(categories.TECH1, unit) then return 1 end
    return 0
end

local function IsBaseFactory(unit)
    if not unit or unit.Dead then return false end
    return EntityCategoryContains(categories.FACTORY - categories.EXTERNALFACTORYUNIT, unit)
end

local function State(manager)
    local state = manager.CoopBonusFactoryEngineerState
    if not state then
        state = { helpers = {}, pending = {} }
        manager.CoopBonusFactoryEngineerState = state
    end
    state.helpers = state.helpers or {}
    state.pending = state.pending or {}
    state.loans = state.loans or {}
    state.seedReserved = state.seedReserved or {}
    state.platoons = state.platoons or {}
    state.homeMembers = state.homeMembers or {}
    state.members = state.members or {}
    state.memberSlots = state.memberSlots or {}
    state.freeSlots = state.freeSlots or {}
    state.loanStats = state.loanStats or { examined = 0, started = 0, ended = 0, guardOrders = 0 }
    state.loanStats.adopted = state.loanStats.adopted or 0
    state.loanStats.batches = state.loanStats.batches or 0
    return state
end

local function Manager(brain, baseName)
    if not brain or not brain.BaseManagers then return nil end
    return brain.BaseManagers[baseName]
end

local function Factories(manager)
    if not manager or not manager.GetAllBaseFactories then return nil end
    local ok, units = pcall(manager.GetAllBaseFactories, manager)
    if not ok or type(units) ~= 'table' then return nil end
    return units
end

local function StaffReady(manager)
    if not manager or not manager.Active or not manager.FunctionalityStates
        or manager.FunctionalityStates.Engineers ~= true
        or manager.FunctionalityStates.BuildEngineers ~= true then return false end
    if type(manager.EngineerQuantity) ~= 'number' or manager.EngineerQuantity <= 0
        or type(manager.CurrentEngineerCount) ~= 'number'
        or type(manager.GetEngineersBuilding) ~= 'function' then return false end
    local ok, building = pcall(manager.GetEngineersBuilding, manager)
    if not ok or type(building) ~= 'number' then return false end
    -- Zero-quota and incompletely staffed bases are never given bonus engineers.
    return manager.CurrentEngineerCount + building >= manager.EngineerQuantity
end

local function HasMatchingEngineerBeingBuilt(factory, techLevel)
    if not IsBaseFactory(factory) or not factory.IsUnitState
        or not factory:IsUnitState('Building') then return false end
    local unit = factory.UnitBeingBuilt
    return unit and not unit.Dead and EntityCategoryContains(categories.ENGINEER, unit)
        and FactoryTech(unit) == techLevel
end

local function ClearStalePending(manager, techLevel)
    local state = State(manager)
    local pending = state.pending[techLevel]
    if not pending then return end
    local now = GetGameTimeSeconds()
    if now - pending.startedAt >= PendingGraceSeconds
        and not HasMatchingEngineerBeingBuilt(pending.factory, techLevel) then
        state.pending[techLevel] = nil
    end
end

-- `batch` is the number of units from the current order that already claimed
-- this factory. Without it every unit of one batch would see the same count and
-- land on the same factory, which is exactly the pile-up this order avoids.
-- Live bonus population of the base. Helpers are the accepted units; pending
-- reservations cover units already ordered but not yet delivered.
local function Population(manager)
    local state = State(manager)
    local helpers, pending = 0, 0
    for unit in pairs(state.helpers) do
        if not unit.Dead then helpers = helpers + 1 end
    end
    for tech in pairs(state.pending) do pending = pending + 1 end
    return helpers + pending
end

local function AtCapacity(manager)
    return Population(manager) >= MAX_BONUS_PER_BASE
end

local function CountAssigned(manager, factory, exceptTech, batch)
    local state = State(manager)
    local count = batch or 0
    for unit, target in pairs(state.helpers) do
        if not unit.Dead and target == factory then count = count + 1 end
    end
    for tech, pending in pairs(state.pending) do
        if tech ~= exceptTech and pending.factory == factory then count = count + 1 end
    end
    return count
end

local function CandidateFactory(manager, techLevel, limit, exceptTech, batch)
    local factories = Factories(manager)
    if not factories then return nil end
    local best, bestCount, bestId
    for _, factory in pairs(factories) do
        if IsBaseFactory(factory) and FactoryTech(factory) == techLevel
            and not (factory.IsUnitState and factory:IsUnitState('Upgrading')) then
            local count = CountAssigned(manager, factory, exceptTech, batch)
            if count < limit then
                local id = factory.EntityId or 0
                if not best or count < bestCount or (count == bestCount and id < bestId) then
                    best, bestCount, bestId = factory, count, id
                end
            end
        end
    end
    return best
end

local function FactoryBusy(factory)
    if not factory or factory.Dead or not factory.IsUnitState then return true end
    for _, state in ipairs({ 'Building', 'Upgrading', 'BeingBuilt' }) do
        local ok, busy = pcall(factory.IsUnitState, factory, state)
        if not ok or busy then return true end
    end
    if not factory.GetNumBuildOrders then return true end
    local ok, count = pcall(factory.GetNumBuildOrders, factory, categories.ALLUNITS)
    return not ok or type(count) ~= 'number' or count > 0
end

local function NextFactoryUpgrade(brain, factory)
    if not brain or not brain.GetFactionIndex then return nil end
    local ok, factionIndex = pcall(brain.GetFactionIndex, brain)
    if not ok then return nil end
    local templates = UpgradeTemplates and UpgradeTemplates.StructureUpgradeTemplates
    local factionTemplates = templates and templates[factionIndex]
    if factionTemplates and brain.FindUpgradeBP then
        local found, upgradeId = pcall(brain.FindUpgradeBP, brain, factory.UnitId, factionTemplates)
        if found and upgradeId then return upgradeId end
    end
    -- Stock chains end here for campaign support factories and any other
    -- canonical chain the templates omit. Resolve the blueprint's own
    -- UpgradesTo with the shared structure-policy checks; nothing is guessed.
    local upgrades = CanonicalUpgradeModule()
    if upgrades and upgrades.Resolve then
        local done, upgradeId = pcall(upgrades.Resolve, factory)
        if done and upgradeId then return upgradeId end
    end
    return nil
end

-- Bounded diagnostics for auto-upgrade orders, including the canonical
-- fallback path above. Gated on the shared diagnostic mode like TraceLoan.
local function TraceFactory(manager, event, unit, target)
    local resolve = ResolveModule()
    if not (resolve and resolve.EventsEnabled()) then return end
    local state = State(manager)
    state.factoryLogs = state.factoryLogs or 0
    if state.factoryLogs >= 64 then return end
    state.factoryLogs = state.factoryLogs + 1
    LOG('[COOP_FACTORY_UPGRADE] event=' .. event .. ' t=' .. tostring(GetGameTimeSeconds())
        .. ' base=' .. tostring(manager.BaseName) .. ' unit=' .. tostring(unit and unit.EntityId)
        .. ' bp=' .. tostring(unit and unit.UnitId) .. ' target=' .. tostring(target))
end

local PendingForTech

local function TryUpgradeIdleFactory(brain, manager)
    -- Enabled by the lobby default, or by legacy positive bonus presets.
    -- An explicit Disabled choice is still honored; tracking is not optional.
    local resolve = ResolveModule()
    if resolve then resolve.Apply() end
    local options = ScenarioInfo and ScenarioInfo.Options or {}
    local choice = options.CoopFactoryAutoUpgrade
    if choice ~= 2 and not (choice == nil and OptionLimit() > 0) then return false end
    local factories = Factories(manager)
    if not factories or type(manager.CoopBonusUpgradeFactory) ~= 'function' then return false end

    -- Upgrade only one factory per base at a time. If the normal AI already
    -- has an upgrade in progress, leave it alone and do not compete with it.
    for _, factory in pairs(factories) do
        if IsBaseFactory(factory) and factory.IsUnitState then
            local ok, upgrading = pcall(factory.IsUnitState, factory, 'Upgrading')
            if not ok or upgrading then return false end
        end
    end

    local state = State(manager)
    for techLevel = 1, 3 do
        if PendingForTech(manager, techLevel) then return false end
    end

    local best, bestTech, bestId, bestUpgrade
    local now = GetGameTimeSeconds()
    for _, factory in pairs(factories) do
        local techLevel = FactoryTech(factory)
        if IsBaseFactory(factory) and techLevel > 0 and techLevel < 3
            and not factory.SetToUpgrade and not FactoryBusy(factory) then
            local pending = factory.CoopBonusFactoryUpgradePending
            if pending then
                if factory.UnitId ~= pending.unitId or now - pending.startedAt >= PendingGraceSeconds then
                    factory.CoopBonusFactoryUpgradePending = nil
                end
            end
            if not factory.CoopBonusFactoryUpgradePending then
                local upgradeId = NextFactoryUpgrade(brain, factory)
                local id = factory.EntityId or 0
                if upgradeId and (not best or techLevel < bestTech
                    or (techLevel == bestTech and id < bestId)) then
                    best, bestTech, bestId, bestUpgrade = factory, techLevel, id, upgradeId
                end
            end
        end
    end

    if not best then return false end
    -- Reuse BaseManager name/base bookkeeping. Stock objective registrations
    -- migrate through the common completed-replacement registry.
    local ok, issued = pcall(manager.CoopBonusUpgradeFactory, manager, best, bestUpgrade)
    if not ok or not issued then return false end
    best.CoopBonusFactoryUpgradePending = {
        unitId = best.UnitId,
        startedAt = now,
    }
    TraceFactory(manager, 'ordered', best, bestUpgrade)
    return true
end

PendingForTech = function(manager, techLevel)
    ClearStalePending(manager, techLevel)
    return State(manager).pending[techLevel]
end

-- PBM build condition. The target factory's own tech determines the engineer
-- blueprint; PBM still chooses a compatible, available land factory to build it.
function CanBuild(brain, techLevel, baseName)
    local limit = OptionLimit()
    if type(techLevel) ~= 'number' or techLevel < 1 or techLevel > 3 then return false end
    local manager = Manager(brain, baseName)
    if not StaffReady(manager) or PendingForTech(manager, techLevel) then return false end
    -- Stop ordering once the base has its ceiling, whatever the factory count says.
    if AtCapacity(manager) then return false end

    -- Auto-upgrade has its own permission, enabled in the lobby. PBM evaluates
    -- this condition even with zero bonus engineers, so the options are independent.
    -- Existing mission-requested BaseManager upgrades are not changed here.
    if TryUpgradeIdleFactory(brain, manager) then return false end
    if limit <= 0 then return false end
    return CandidateFactory(manager, techLevel, limit, nil) ~= nil
end

-- PBM callback fired when its bonus engineer build begins. A separate
-- per-tier reservation prevents another PBM pass from exceeding a factory cap.
function BuildStarted(brain, platoonData)
    if not platoonData then return false end
    local baseName = platoonData.BaseName
    local techLevel = tonumber(platoonData.TechLevel)
    local manager = Manager(brain, baseName)
    local limit = OptionLimit()
    if limit <= 0 or not techLevel or techLevel < 1 or techLevel > 3
        or not StaffReady(manager) then return false end
    local state = State(manager)
    if PendingForTech(manager, techLevel) then return false end
    if AtCapacity(manager) then return false end
    local target = CandidateFactory(manager, techLevel, limit, nil)
    -- Reserve the tier even if the recipient changed between PBM condition
    -- evaluation and callback. The result thread will reselect or release it.
    state.pending[techLevel] = {
        factory = target,
        startedAt = GetGameTimeSeconds(),
    }
    return true
end

-- Ownership (helpers/homeMembers) is independent of a temporary guard target.
-- No accepted helper is disbanded into ArmyPool by this module.
local function SetHome(state, unit, home)
    local old = state.helpers[unit]
    if old and state.homeMembers[old] then
        state.homeMembers[old][unit] = nil
        if not next(state.homeMembers[old]) then state.homeMembers[old] = nil end
    end
    state.helpers[unit] = home
    if home then
        state.homeMembers[home] = state.homeMembers[home] or {}
        state.homeMembers[home][unit] = true
    end
end

local function LoanEnabled()
    return ScenarioInfo and ScenarioInfo.Options and ScenarioInfo.Options.CoopBonusConstructionGuard == 2
end

local function TraceLoan(manager, event, unit, leader)
    local resolve = ResolveModule()
    if not (resolve and resolve.EventsEnabled()) then return end
    local state = State(manager)
    state.loanLogs = state.loanLogs or 0
    if state.loanLogs >= 128 then return end
    state.loanLogs = state.loanLogs + 1
    LOG('[COOP_BONUS_LOAN] event=' .. event .. ' t=' .. tostring(GetGameTimeSeconds())
        .. ' base=' .. tostring(manager.BaseName)
        .. ' helper=' .. tostring(unit and unit.EntityId) .. ' leader=' .. tostring(leader and leader.EntityId)
        .. ' home=' .. tostring(unit and state.helpers[unit] and state.helpers[unit].EntityId)
        .. ' examined=' .. tostring(state.loanStats.examined)
        .. ' started=' .. tostring(state.loanStats.started) .. ' ended=' .. tostring(state.loanStats.ended)
        .. ' guard_orders=' .. tostring(state.loanStats.guardOrders))
end

local function ReleaseLoan(manager, unit, reason)
    local state = State(manager)
    local loan = state.loans[unit]
    if not loan then return end
    state.loans[unit] = nil
    local registry = manager.CoopConstructionAssistReservations
    if registry and registry[unit] and registry[unit].bonus then registry[unit] = nil end
    state.loanStats.ended = state.loanStats.ended + 1
    TraceLoan(manager, reason, unit, loan.leader)
end

local function RemoveHelper(brain, baseName, unit)
    local manager = unit.CoopBonusFactoryManager or Manager(brain, baseName)
    if manager then
        local state = State(manager)
        ReleaseLoan(manager, unit, 'removed')
        if state.seedReserved then state.seedReserved[unit] = nil end
        if state.platoons then state.platoons[unit] = nil end
        SetHome(state, unit, nil)
        local slot = state.memberSlots[unit]
        if slot then
            state.members[slot] = false
            state.memberSlots[unit] = nil
            table.insert(state.freeSlots, slot)
        end
    end
    unit.CoopBonusFactoryBaseName = nil
    unit.CoopBonusFactoryTech = nil
    unit.CoopBonusFactoryManager = nil
    unit.CoopBonusCommandTarget = nil
end

local function BonusHelperDead(unit)
    if unit then RemoveHelper(nil, unit.CoopBonusFactoryBaseName, unit) end
end

local function ValidRecipient(manager, factory, techLevel)
    return IsBaseFactory(factory) and FactoryTech(factory) >= techLevel
        and not (factory.IsUnitState and factory:IsUnitState('Upgrading'))
end

local function ReplacementHome(manager, techLevel, army)
    local best, bestCount, bestId
    for _, factory in pairs(Factories(manager) or {}) do
        if ValidRecipient(manager, factory, techLevel) and factory.Army == army then
            local count = CountAssigned(manager, factory, nil)
            local id = factory.EntityId or 0
            if count < OptionLimit() and (not best or count < bestCount or (count == bestCount and id < bestId)) then
                best, bestCount, bestId = factory, count, id
            end
        end
    end
    return best
end

local function Operating(manager)
    return manager and manager.Active and OptionLimit() > 0 and manager.FunctionalityStates
        and manager.FunctionalityStates.Engineers == true
end

local function ValidProject(manager, leader, project, army)
    return leader and not leader.Dead and leader.Army == army
        and manager:IsConstructionUnit(leader) and leader:IsUnitState('Building')
        and project and not project.Dead and leader.UnitBeingBuilt == project
        and EntityCategoryContains(categories.STRUCTURE, project) and project:GetFractionComplete() < 1
end

-- Admission only: count existing guards plus the shared generic-assist pending
-- registry. Fail closed for unusually large registries rather than scan forever.
-- A helper may keep working on a dead leader's project only while that project
-- still stands on the helper's army and is unfinished. Otherwise it goes home.
local function InheritableProject(project, army)
    return (project and not project.Dead and project.Army == army
        and project.GetFractionComplete and project:GetFractionComplete() < 1) or false
end

-- At most two total observed guards/pending entries are admitted by bonus loans.
local function ProjectRoom(manager, leader)
    local guards = leader:GetGuards() or {}
    local count = table.getn(guards)
    if count >= 2 then return false end
    local now = GetGameTimeSeconds()
    local inspected = 0
    for unit, entry in pairs(manager.CoopConstructionAssistReservations or {}) do
        inspected = inspected + 1
        if inspected > 16 then return false end
        if not unit.Dead and entry.leader == leader and now < entry.untilTime then
            local observed = false
            for _, guard in ipairs(guards) do if guard == unit then observed = true end end
            if not observed then count = count + 1 end
        end
    end
    return count < 2
end

local function AvailableAtHome(state, home)
    local available, inspected = 0, 0
    for unit in pairs(state.homeMembers[home] or {}) do
        inspected = inspected + 1
        if inspected > 8 then return 0 end -- configured per-factory maximum
        if not unit.Dead and not state.loans[unit] and not (state.seedReserved and state.seedReserved[unit]) and unit.Army == home.Army
            and unit:GetGuardedUnit() == home then available = available + 1 end
    end
    return available
end

local function Borrowable(manager, state, unit)
    local home = state.helpers[unit]
    return unit and not unit.Dead and not state.loans[unit] and not (state.seedReserved and state.seedReserved[unit])
        and home and unit.Army == home.Army and unit.CoopBonusFactoryManager == manager
        and unit:GetAIBrain() == state.brain
        and ValidRecipient(manager, home, unit.CoopBonusFactoryTech)
        and unit:GetGuardedUnit() == home and AvailableAtHome(state, home) >= 2
end

-- One step per base per second, no world/category scan, no path API, no sort.
-- A pass examines at most four member slots per step. A new pass selects one
-- registered construction leader round-robin; active loans are never reshuffled.
function ConstructionStep(manager)
    local state = State(manager)
    if not LoanEnabled() or not Operating(manager) then state.selection = nil; return 0 end
    local selection = state.selection
    if selection and selection.leader.Dead then state.selection = nil; selection = nil end
    if not selection then
        local leaders = manager.ConstructionEngineers or {}
        state.leaderCursor = (state.leaderCursor or 0) + 1
        if state.leaderCursor > table.getn(leaders) then state.leaderCursor = 1 end
        local leader = leaders[state.leaderCursor]
        local project = leader and leader.UnitBeingBuilt
        if not leader or not state.brain or leader.Army ~= state.brain:GetArmyIndex()
            or not ValidProject(manager, leader, project, leader.Army)
            or not ProjectRoom(manager, leader) then return 0 end
        selection = { leader = leader, project = project, cursor = 1, count = table.getn(state.members) }
        state.selection = selection
    end
    local examined = 0
    while examined < 4 and selection.cursor <= selection.count do
        local unit = state.members[selection.cursor]
        selection.cursor = selection.cursor + 1
        examined = examined + 1
        if unit and Borrowable(manager, state, unit) and unit.Army == selection.leader.Army then
            local p, q = unit:GetPosition(), selection.leader:GetPosition()
            -- NOTE: '^' is XOR in the FAF LuaPlus engine (E-42), not power.
            -- Use explicit multiplication for squared distance.
            local dx = p[1] - q[1]
            local dz = p[3] - q[3]
            local distance = dx * dx + dz * dz
            if not selection.best or distance < selection.distance
                or (distance == selection.distance
                    and (tonumber(unit.EntityId) or 0) < (tonumber(selection.best.EntityId) or 0)) then
                selection.best, selection.distance = unit, distance
            end
        end
    end
    state.loanStats.examined = state.loanStats.examined + examined
    if selection.cursor > selection.count then
        state.selection = nil
        local unit, leader = selection.best, selection.leader
        if unit and Borrowable(manager, state, unit)
            and ValidProject(manager, leader, selection.project, unit.Army) and ProjectRoom(manager, leader) then
            state.loans[unit] = { leader = leader, project = selection.project }
            manager.CoopConstructionAssistReservations = manager.CoopConstructionAssistReservations or {}
            manager.CoopConstructionAssistReservations[unit] = {
                leader = leader, untilTime = GetGameTimeSeconds() + 30, bonus = true,
            }
            state.loanStats.started = state.loanStats.started + 1
            TraceLoan(manager, 'reserved', unit, leader)
        end
    end
    return examined
end

local function ConstructionWorker(brain, baseName, manager)
    -- Deterministic phase offset avoids starting every base on the same tick.
    local phase = brain:GetArmyIndex()
    for i = 1, string.len(baseName) do phase = math.mod(phase * 33 + string.byte(baseName, i), 10) end
    WaitTicks(1 + phase)
    TraceLoan(manager, 'worker_started')
    local errors = 0
    while Manager(brain, baseName) == manager and LoanEnabled() and Operating(manager)
        and next(State(manager).memberSlots) do
        local ok, message = pcall(ConstructionStep, manager)
        if not ok then
            State(manager).selection = nil
            if errors < 4 then WARN('[COOP_BONUS_LOAN] event=worker_error reason=' .. tostring(message)) end
            errors = errors + 1
        end
        WaitTicks(10)
    end
    State(manager).worker = nil
    State(manager).selection = nil
end

local function StartWorker(brain, baseName, manager)
    local state = State(manager)
    if LoanEnabled() and not state.worker then
        state.worker = brain:ForkThread(ConstructionWorker, baseName, manager)
    end
end

-- The helper's existing thread is the ONLY issuer of guard/stop commands.
-- The base worker only reserves loans; it cannot fight the helper's commands.
function MaintainAssistant(brain, platoon, unit, baseName, techLevel)
    local manager = unit.CoopBonusFactoryManager
    if unit.Dead or unit:GetAIBrain() ~= brain or not brain:PlatoonExists(platoon) then
        RemoveHelper(brain, baseName, unit)
        return false
    end
    if not manager then return false end
    local state = State(manager)
    if state.seedReserved and state.seedReserved[unit] then
        return true -- reserved by CoopBaseReclaim: the reclaim thread owns its orders
    end
    if Manager(brain, baseName) ~= manager or not Operating(manager) then
        ReleaseLoan(manager, unit, 'suspended')
        if not unit.CoopBonusHeld then
            platoon:Stop(); unit.CoopBonusCommandTarget = nil; unit.CoopBonusHeld = true
        end
        return true -- retain private membership, never hand off to normal staff
    end
    unit.CoopBonusHeld = nil
    StartWorker(brain, baseName, manager)
    local home = state.helpers[unit]
    if not ValidRecipient(manager, home, techLevel) or home.Army ~= unit.Army then
        ReleaseLoan(manager, unit, 'home_changed')
        local replacement = ReplacementHome(manager, techLevel, unit.Army)
        if replacement then SetHome(state, unit, replacement); home = replacement
        else
            if not unit.CoopBonusWaiting then
                platoon:Stop(); unit.CoopBonusCommandTarget = nil; unit.CoopBonusWaiting = true
            end
            return true -- no eligible factory: stay private and retry later
        end
    end
    unit.CoopBonusWaiting = nil
    local loan = state.loans[unit]
    if loan then
        if LoanEnabled() and loan.leader and not loan.leader.Dead then
            if not ValidProject(manager, loan.leader, loan.project, unit.Army) then
                ReleaseLoan(manager, unit, 'project_ended'); loan = nil
            end
        elseif LoanEnabled() and InheritableProject(loan.project, unit.Army) then
            -- The leader died while its project still stands: continue that order.
            loan.inherited = true
        else
            ReleaseLoan(manager, unit, (loan.leader and loan.leader.Dead) and 'leader_dead' or 'project_ended')
            loan = nil
        end
    end
    if loan and AvailableAtHome(state, home) == 0 then
        ReleaseLoan(manager, unit, 'factory_minimum')
        loan = nil
    end
    local target = loan and (loan.inherited and loan.project or loan.leader) or home
    if loan then
        -- Keep an in-flight reservation alive until GetGuards observes it.
        manager.CoopConstructionAssistReservations = manager.CoopConstructionAssistReservations or {}
        manager.CoopConstructionAssistReservations[unit] = {
            leader = target, untilTime = GetGameTimeSeconds() + 30, bonus = true,
        }
    end
    local guarded = unit:GetGuardedUnit()
    if guarded == target then
        unit.CoopBonusCommandTarget = target
    elseif unit.CoopBonusCommandTarget ~= target or guarded
        or (unit.IsIdleState and unit:IsIdleState()) then
        platoon:Stop()
        IssueGuard({unit}, target)
        unit.CoopBonusCommandTarget = target
        state.loanStats.guardOrders = state.loanStats.guardOrders + 1
        TraceLoan(manager, loan and 'guard_project' or 'guard_home', unit, target)
    end
    -- A nil GetGuardedUnit while travelling is NOT a reason to reset an
    -- unchanged guard order every maintenance interval. Retry only if idle.
    return true
end

local function AssistantThread(platoon)
    local brain = platoon:GetBrain()
    local unit = platoon:GetPlatoonUnits()[1]
    local data = platoon.PlatoonData or {}
    local baseName, techLevel = data.CoopBonusFactoryBaseName, tonumber(data.CoopBonusFactoryTech)
    if not unit or not techLevel then return end
    WaitTicks(1 + math.mod(tonumber(unit.EntityId) or 0, AssistantCheckTicks))
    local errors = 0
    while true do
        local ok, running = pcall(MaintainAssistant, brain, platoon, unit, baseName, techLevel)
        if ok and not running then return end
        if not ok then
            if errors < 4 then WARN('[COOP_BONUS_LOAN] event=helper_error reason=' .. tostring(running)) end
            errors = errors + 1
        end
        WaitTicks(AssistantCheckTicks)
    end
end

-- The constructed unit is separated from PBM's production platoon and never
-- enters the normal BaseManager engineer counters or permanent-assist registry.
-- PBM hands the whole requested batch to this thread once the group forms, so a
-- batch of N arrives as N units in one platoon. Every unit is adopted on its own
-- (own home, own member slot, own assistant thread) exactly as the historical
-- single-unit order was; the platoon itself is never kept as a brigade.
-- Returns the number of adopted units.
function AdoptPlatoon(platoon)
    local brain = platoon:GetBrain()
    local data = platoon.PlatoonData or {}
    local baseName = data.BaseName
    local techLevel = tonumber(data.TechLevel)
    local manager = Manager(brain, baseName)
    local units = platoon:GetPlatoonUnits() or {}
    if not manager or not techLevel then
        brain:DisbandPlatoon(platoon)
        return 0
    end

    local state = State(manager)
    local pending = state.pending[techLevel]
    -- One order produced this batch: consume its reservation once, not per unit.
    state.pending[techLevel] = nil

    local adopted = 0
    local kept = {}
    -- Per-factory tally for THIS batch only. Passing it into the count makes each
    -- unit in the batch see the ones already placed, so the batch spreads out
    -- instead of every unit choosing the same least-loaded factory.
    local claimed = {}
    for _, unit in ipairs(units) do
        if unit and not unit.Dead and EntityCategoryContains(categories.ENGINEER, unit)
            and FactoryTech(unit) == techLevel and OptionLimit() > 0 and StaffReady(manager)
            and not AtCapacity(manager) then
            local target
            if pending and ValidRecipient(manager, pending.factory, techLevel)
                and CountAssigned(manager, pending.factory, nil, claimed[pending.factory]) < OptionLimit() then
                target = pending.factory
            end
            if not target then
                local best, bestCount
                for _, factory in pairs(Factories(manager) or {}) do
                    if IsBaseFactory(factory) and FactoryTech(factory) == techLevel
                        and not (factory.IsUnitState and factory:IsUnitState('Upgrading')) then
                        local count = CountAssigned(manager, factory, nil, claimed[factory])
                        local id = factory.EntityId or 0
                        if count < OptionLimit() and (not best or count < bestCount
                            or (count == bestCount and id < (best.EntityId or 0))) then
                            best, bestCount = factory, count
                        end
                    end
                end
                target = best
            end
            if target then
                claimed[target] = (claimed[target] or 0) + 1
                SetHome(state, unit, target)
                local slot = table.remove(state.freeSlots) or (table.getn(state.members) + 1)
                state.members[slot] = unit
                state.memberSlots[unit] = slot
                unit.CoopBonusFactoryBaseName = baseName
                unit.CoopBonusFactoryTech = techLevel
                unit.CoopBonusFactoryManager = manager
                TriggerFile.CreateUnitDestroyedTrigger(BonusHelperDead, unit)
                table.insert(kept, unit)
                adopted = adopted + 1
            end
        end
    end

    platoon:Stop()
    if adopted == 0 then
        brain:DisbandPlatoon(platoon)
        return 0
    end
    state.loanStats.adopted = state.loanStats.adopted + adopted
    state.loanStats.batches = state.loanStats.batches + 1

    state.brain = brain
    -- Every adopted engineer gets its own private one-unit platoon and thread, so
    -- it can be reassigned independently. A batch of one is the old behaviour.
    for _, unit in ipairs(kept) do
        local assistant = brain:MakePlatoon('', '')
        brain:AssignUnitsToPlatoon(assistant, {unit}, 'Support', 'None')
        assistant:SetPlatoonData({
            CoopBonusFactoryBaseName = baseName,
            CoopBonusFactoryTech = techLevel,
        })
        assistant:ForkAIThread(AssistantThread)
        state.platoons[unit] = assistant
    end
    return adopted
end

-- Base-reclaim seed borrowing (CoopBaseReclaim): reserve one bonus helper
-- for relocation to a dead base. While reserved, MaintainAssistant issues
-- no orders and ConstructionStep cannot loan the unit out; the reclaim
-- thread owns it until ReleaseSeedHelper.
function BorrowSeedHelper(brain, excludeBaseName, nearPos)
    if not brain or type(brain.BaseManagers) ~= 'table' then return nil end
    -- Iteration over the unit-keyed helper tables has no guaranteed
    -- order across peers (object-key hash order can differ per
    -- client), so the choice must be order-independent: nearest wins,
    -- exact ties go to the lower EntityId (part of synced sim state),
    -- and position-less helpers are only a fallback, again by EntityId.
    local function EntityKey(unit)
        local ok, id = pcall(function() return tonumber(unit.EntityId) end)
        if ok and type(id) == 'number' then return id end
        return 0
    end
    local best, bestD, bestId = nil, nil, nil
    local fallback, fallbackId = nil, nil
    for baseName, manager in pairs(brain.BaseManagers) do
        if baseName ~= excludeBaseName and manager and Operating(manager) then
            local state = State(manager)
            for unit in pairs(state.helpers) do
                local home = state.helpers[unit]
                if unit and not unit.Dead and not state.loans[unit]
                    and not (state.seedReserved and state.seedReserved[unit])
                    and home and unit.Army == home.Army
                    and unit.CoopBonusFactoryManager == manager
                    and unit:GetAIBrain() == state.brain then
                    local id = EntityKey(unit)
                    local ok, pos = pcall(function() return unit:GetPosition() end)
                    if ok and type(pos) == 'table' and type(nearPos) == 'table' then
                        local dx, dz = pos[1] - nearPos[1], pos[3] - nearPos[3]
                        local d = dx * dx + dz * dz
                        if not bestD or d < bestD or (d == bestD and id < bestId) then
                            best, bestD, bestId = unit, d, id
                        end
                    elseif ok and (not fallback or id < fallbackId) then
                        fallback, fallbackId = unit, id
                    end
                end
            end
        end
    end
    if not best then best = fallback end
    local bestPlatoon = nil
    if best then
        local manager = best.CoopBonusFactoryManager
        if manager then
            local state = State(manager)
            state.seedReserved[best] = { targetBase = excludeBaseName }
            bestPlatoon = state.platoons[best]
        end
    end
    return best, bestPlatoon
end

function ReleaseSeedHelper(brain, unit)
    if not brain or not unit or type(brain.BaseManagers) ~= 'table' then return false end
    for _, manager in pairs(brain.BaseManagers) do
        local state = manager.CoopBonusFactoryEngineerState
        if state and state.seedReserved and state.seedReserved[unit] then
            state.seedReserved[unit] = nil
            return true
        end
    end
    return false
end

function CountForFactory(manager, factory)
    return CountAssigned(manager, factory, nil)
end

return {
    ConstructionStep = ConstructionStep,
    MaintainAssistant = MaintainAssistant,
    GetLimit = OptionLimit,
    FactoryTech = FactoryTech,
    CanBuild = CanBuild,
    BuildStarted = BuildStarted,
    AdoptPlatoon = AdoptPlatoon,
    CountForFactory = CountForFactory,
    BorrowSeedHelper = BorrowSeedHelper,
    ReleaseSeedHelper = ReleaseSeedHelper,
    -- [DESYNC-FIX Z5] test visibility only: T7/T11 pin the deterministic
    -- fail-closed semantics of these two; the logic itself must not change.
    ProjectRoom = ProjectRoom,
    AvailableAtHome = AvailableAtHome,
}
