-- Base reclaim: revive AI bases that the scenario switched off or that
-- were razed, after a delay and under alliance rules.
--
-- A BaseManager is "unhealthy" when it is reclaimable: disabled by the
-- scenario (BaseActive(false)) while razed, or razed (no own factories
-- left inside the base radius) after having had factories. Intact bases
-- the scenario switched off are left alone: factories still standing
-- means the shutdown was deliberate, not destruction.
--
-- Once unhealthy, an episode runs per base:
--   wait     ENEMY_DELAY (180s) when the army is at war with the human
--            players, ALLY_DELAY (600s) when allied to them. Relations
--            are re-evaluated every poll, so mid-episode alliance flips
--            (campaign script), deaths of the last player, etc. apply.
--            For the ally case the base area must stay free of allied
--            player structures for the whole window; at expiry a claimed
--            area restarts the window instead of dispatching.
--   dispatch The base is re-enabled (BaseActive(true)). If the base has
--            no living engineers left, one bonus-pool engineer is
--            borrowed from a healthy neighbouring base of the same army
--            (CoopBonusFactoryEngineers seed reservation). Trips
--            estimated over TRANSPORT_THRESHOLD_SECONDS go by the stock
--            transport pool (SendPlatoonWithTransports sizes the
--            aircraft by the engineer's TransportClass, delivers him
--            and returns the transport to the pool); shorter trips are
--            walked. He then builds a T1 land factory; the stock
--            BaseManager then staffs and rebuilds the base itself.
--            For the ally case, an allied structure appearing anywhere
--            in the area while the transfer is in flight aborts the
--            episode: the borrowed engineer is recalled to its pool
--            and the base is switched off again.
--
-- Everything engine-side is pcall-guarded and degrades to "leave the
-- base alone". The watcher is additive: it never spawns units, it only
-- flips BaseActive and borrows existing bonus helpers through their own
-- loan-style reservation.

local ENEMY_DELAY = 180
local ALLY_DELAY = 600
local POLL_TICKS = 50
local SEED_POLL_TICKS = 20
local SEED_TRAVEL_TIMEOUT = 240
local SEED_BUILD_TIMEOUT = 600
local TRANSPORT_THRESHOLD_SECONDS = 120
local DONOR_RETRY_SECONDS = 30
local FORK_RETRY_SECONDS = 60

local FACTION_TAGS = { [0] = 'UEF', [1] = 'AEON', [2] = 'CYBRAN', [3] = 'SERAPHIM' }

-- Spiral of candidate spots for the seed factory around the base centre.
local SEED_OFFSETS = {
    { 0, 0 }, { 8, 0 }, { -8, 0 }, { 0, 8 }, { 0, -8 },
    { 16, 16 }, { -16, 16 }, { 16, -16 }, { -16, -16 },
    { 24, 0 }, { -24, 0 }, { 0, 24 }, { 0, -24 },
}

local function LogLine(army, msg)
    local log = rawget(_G, 'LOG')
    if log then log('[COOP_BASE_RECLAIM] army=' .. tostring(army) .. ' ' .. msg) end
end

local function SimNow()
    local fn = rawget(_G, 'GetGameTimeSeconds')
    local t = type(fn)
    if t == 'function' or t == 'cfunction' then
        local ok, now = pcall(fn)
        if ok and type(now) == 'number' then return now end
    end
    return 0
end

local function OptionEnabled()
    if not ScenarioInfo or type(ScenarioInfo.Options) ~= 'table' then return true end
    local value = ScenarioInfo.Options.CoopBaseReclaim
    return value == nil or value == 2
end

local modLocation
local bonusModule
local bonusTried = false

local function FindModLocation()
    if modLocation then return modLocation end
    for _, mod in pairs(rawget(_G, '__active_mods') or {}) do
        if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
            modLocation = mod.location
            break
        end
    end
    return modLocation
end

local function ResolveBonus()
    if bonusTried then return bonusModule end
    bonusTried = true
    local loc = FindModLocation()
    if loc then
        local ok, module = pcall(import, loc .. '/lua/CoopBonusFactoryEngineers.lua')
        if ok and type(module) == 'table' and type(module.BorrowSeedHelper) == 'function' then
            bonusModule = module
        end
    end
    return bonusModule
end

local transportModule
local transportTried = false

local function ResolveTransports()
    if transportTried then return transportModule end
    transportTried = true
    local ok, module = pcall(import, '/lua/AI/Transportutilities.lua')
    if ok and type(module) == 'table' then
        local fn = module.SendPlatoonWithTransports
        local t = type(fn)
        if t == 'function' or t == 'cfunction' then transportModule = module end
    end
    return transportModule
end

-- Straight-line walk estimate (detour factor included). There is no
-- exposed engine ETA for a pedestrian route; blueprint MaxSpeed is.
local function EstimateWalkSeconds(unit, targetPos)
    if type(targetPos) ~= 'table' then return nil end
    local ok, pos = pcall(function() return unit:GetPosition() end)
    if not ok or type(pos) ~= 'table' then return nil end
    local speed = 2.0
    local okS, value = pcall(function()
        local bp = unit.Blueprint
        return bp and bp.Physics and bp.Physics.MaxSpeed
    end)
    if okS and type(value) == 'number' and value > 0 then speed = value end
    local dx, dz = pos[1] - targetPos[1], pos[3] - targetPos[3]
    return math.sqrt(dx * dx + dz * dz) / speed * 1.25
end

local function ArmyState(brain)
    if not ScenarioInfo then return nil end
    local ok, army = pcall(function() return brain:GetArmyIndex() end)
    if not ok or type(army) ~= 'number' then return nil end
    ScenarioInfo.CoopBaseReclaim = ScenarioInfo.CoopBaseReclaim or {}
    local perArmy = ScenarioInfo.CoopBaseReclaim[army]
    if not perArmy then
        perArmy = {
            episodes = {},
            seenAlive = {},
            intactLogged = {},
            noneLogged = {},
            started = false,
            noHumansLogged = false,
        }
        ScenarioInfo.CoopBaseReclaim[army] = perArmy
    end
    return perArmy, army
end

local function BrainArmy(brain)
    local ok, army = pcall(function() return brain:GetArmyIndex() end)
    if ok and type(army) == 'number' then return army end
    return nil
end

local function BrainFactionTag(brain)
    local ok, index = pcall(function() return brain:GetFactionIndex() end)
    if ok and type(index) == 'number' then return FACTION_TAGS[index] end
    return nil
end

-- Human player army indexes (ScenarioInfo.HumanPlayers maps names to ids).
local function HumanArmies()
    local humans = {}
    local players = ScenarioInfo and ScenarioInfo.HumanPlayers
    if type(players) == 'table' then
        for _, army in pairs(players) do
            if type(army) == 'number' then table.insert(humans, army) end
        end
    end
    return humans
end

-- Relation of an AI army to the human players: allied to any human wins
-- over hostile to any human (mixed FFA setups keep the ally rules).
local function RelationCase(army, humans)
    local isAlly = rawget(_G, 'IsAlly')
    local isEnemy = rawget(_G, 'IsEnemy')
    local enemyFound = false
    for _, human in ipairs(humans) do
        if human ~= army then
            local okA, allied = pcall(isAlly, army, human)
            if okA and allied == true then return 'ally' end
            local okE, hostile = pcall(isEnemy, army, human)
            if okE and hostile == true then enemyFound = true end
        end
    end
    if enemyFound then return 'enemy' end
    return 'none'
end

-- Units of a category inside the base area, or nil when the query API
-- failed (unknown). A nil/empty engine answer is an empty area.
local function UnitsInRadius(brain, category, bm)
    if type(categories) ~= 'table' or not category then return nil end
    if type(bm.Position) ~= 'table' then return nil end
    local ok, units = pcall(function()
        return brain:GetUnitsAroundPoint(category, bm.Position, bm.Radius or 0)
    end)
    if not ok then return nil end
    if type(units) ~= 'table' then return {} end
    return units
end

local function FactoriesInRadius(brain, bm, army)
    local units = UnitsInRadius(brain, categories.FACTORY, bm)
    if units == nil then return nil end
    local count = 0
    for _, unit in ipairs(units) do
        if not unit.Dead then
            local ok, unitArmy = pcall(function() return unit:GetArmy() end)
            if ok and unitArmy == army then count = count + 1 end
        end
    end
    return count
end

local function AllyStructuresPresent(brain, bm, humans)
    local byArmy = {}
    for _, human in ipairs(humans) do byArmy[human] = true end
    local units = UnitsInRadius(brain, categories.STRUCTURE, bm)
    if units == nil then return true end -- unknown: block the ally dispatch
    for _, unit in ipairs(units) do
        if not unit.Dead then
            local ok, unitArmy = pcall(function() return unit:GetArmy() end)
            if ok and byArmy[unitArmy] then return true end
        end
    end
    return false
end

local function BmEngineersAlive(bm)
    local ok, count = pcall(function() return bm:GetCurrentEngineerCount() end)
    if ok and type(count) == 'number' then return count > 0 end
    if type(bm.CurrentEngineerCount) == 'number' then
        return bm.CurrentEngineerCount > 0
    end
    return false
end

local function ReleaseSeedUnit(brain, ep)
    local unit = ep.seedUnit
    if unit then
        local bonus = ResolveBonus()
        if bonus then
            pcall(function() bonus.ReleaseSeedHelper(brain, unit) end)
        end
        ep.seedUnit = nil
        ep.seedPlatoon = nil
    end
end

local function RecallSeedUnit(brain, ep)
    local unit = ep.seedUnit
    if unit then
        pcall(function() rawget(_G, 'IssueToUnitClearCommands')(unit) end)
    end
    ReleaseSeedUnit(brain, ep)
end

local function SeedFailed(brain, ep, reason)
    RecallSeedUnit(brain, ep)
    ep.seedState = 'failed'
    LogLine(ep.army, 'seed_failed base=' .. ep.baseName .. ' reason=' .. reason)
    return true
end

-- One seed-thread step. Returns true when the thread should finish.
-- Global so tests can drive the state machine without coroutines.
function SeedStep(brain, perArmy, ep)
    local bm = brain.BaseManagers and brain.BaseManagers[ep.baseName]
    if not bm then
        ep.seedState = 'failed'
        return true
    end
    local now = SimNow()
    local st = ep.seedState

    if st == 'starting' or st == 'waiting_donor' then
        if ep.abort then
            ep.seedState = 'aborted'
            return true
        end
        if st == 'waiting_donor' and ep.lastDonorTry and now - ep.lastDonorTry < DONOR_RETRY_SECONDS then
            return false
        end
        ep.lastDonorTry = now
        local bonus = ResolveBonus()
        if not bonus then
            ep.seedState = 'failed'
            LogLine(ep.army, 'seed_failed base=' .. ep.baseName .. ' reason=no_bonus_module')
            return true
        end
        local okB, unit, platoon = pcall(function()
            return bonus.BorrowSeedHelper(brain, ep.baseName, bm.Position)
        end)
        if not okB or not unit then
            ep.seedState = 'waiting_donor'
            return false
        end
        ep.seedUnit = unit
        ep.seedPlatoon = platoon
        pcall(function() rawget(_G, 'IssueToUnitClearCommands')(unit) end)
        -- Long trips go by transport when the stock pool can provide
        -- one (it sizes by TransportClass and returns to pool/base);
        -- SendPlatoonWithTransports blocks until load+deliver or
        -- failure, which is fine inside the seed thread coroutine.
        local eta = EstimateWalkSeconds(unit, bm.Position)
        if eta and eta > TRANSPORT_THRESHOLD_SECONDS and platoon then
            local tu = ResolveTransports()
            if tu then
                LogLine(ep.army, 'seed_transport_try base=' .. ep.baseName
                    .. ' eta=' .. tostring(math.floor(eta + 0.5)))
                local okT, used = pcall(function()
                    return tu.SendPlatoonWithTransports(brain, platoon, bm.Position, 3, false)
                end)
                if okT and used == true and not unit.Dead then
                    ep.viaTransport = true
                    ep.travelStart = now
                    ep.seedState = 'travel'
                    LogLine(ep.army, 'seed_transport_delivered base=' .. ep.baseName)
                    return false
                end
                LogLine(ep.army, 'seed_transport_fallback base=' .. ep.baseName)
            end
        end
        pcall(function() rawget(_G, 'IssueMove')({ unit }, bm.Position) end)
        ep.travelStart = now
        ep.seedState = 'travel'
        LogLine(ep.army, 'seed_travel base=' .. ep.baseName)
        return false
    end

    if st == 'travel' then
        local unit = ep.seedUnit
        if not unit or unit.Dead then
            ep.seedUnit = nil
            ep.seedState = 'failed'
            LogLine(ep.army, 'seed_failed base=' .. ep.baseName .. ' reason=unit_lost')
            return true
        end
        if ep.abort then
            RecallSeedUnit(brain, ep)
            ep.seedState = 'aborted'
            return true
        end
        if now - (ep.travelStart or now) > SEED_TRAVEL_TIMEOUT then
            return SeedFailed(brain, ep, 'travel_timeout')
        end
        local ok, pos = pcall(function() return unit:GetPosition() end)
        if ok and type(pos) == 'table' and type(bm.Position) == 'table' then
            local dx, dz = pos[1] - bm.Position[1], pos[3] - bm.Position[3]
            local d2 = dx * dx + dz * dz
            if d2 <= 64 then
                ep.seedState = 'build'
                ep.buildTry = 0
            elseif ep.viaTransport and not ep.walkIssued and d2 <= 2500 then
                -- Dropped in the area but not at the centre: walk the rest.
                ep.walkIssued = true
                pcall(function() rawget(_G, 'IssueMove')({ unit }, bm.Position) end)
            end
        end
        return false
    end

    if st == 'build' then
        local unit = ep.seedUnit
        if not unit or unit.Dead then
            ep.seedUnit = nil
            ep.seedState = 'failed'
            LogLine(ep.army, 'seed_failed base=' .. ep.baseName .. ' reason=unit_lost')
            return true
        end
        if ep.abort then
            RecallSeedUnit(brain, ep)
            ep.seedState = 'aborted'
            return true
        end
        local tag = BrainFactionTag(brain)
        if not tag then return SeedFailed(brain, ep, 'no_faction') end
        local okCat, cat = pcall(function()
            return ParseEntityCategory('FACTORY * LAND * TECH1 * ' .. tag)
        end)
        if not okCat or not cat then return SeedFailed(brain, ep, 'no_category') end
        ep.buildTry = (ep.buildTry or 0) + 1
        local off = SEED_OFFSETS[ep.buildTry]
        if not off then return SeedFailed(brain, ep, 'no_spot') end
        local spot = { bm.Position[1] + off[1], 0, bm.Position[3] + off[2] }
        local okC, can = pcall(function() return brain:CanBuildStructureAt(cat, spot) end)
        if okC and can == true then
            pcall(function() rawget(_G, 'IssueToUnitStop')(unit) end)
            pcall(function() rawget(_G, 'IssueToUnitClearCommands')(unit) end)
            local okB, built = pcall(function() return brain:BuildStructure(unit, cat, spot, false) end)
            if okB and built then
                ep.builtUnit = built
                ep.buildStart = now
                ep.seedState = 'waiting_build'
                LogLine(ep.army, 'seed_building base=' .. ep.baseName)
                return false
            end
        end
        return false
    end

    if st == 'waiting_build' then
        if ep.abort then
            RecallSeedUnit(brain, ep)
            ep.seedState = 'aborted'
            return true
        end
        if not ep.seedUnit or ep.seedUnit.Dead then
            ep.seedUnit = nil
            ep.seedState = 'failed'
            LogLine(ep.army, 'seed_failed base=' .. ep.baseName .. ' reason=unit_lost')
            return true
        end
        local built = ep.builtUnit
        if built and not built.Dead then
            local okH, hp = pcall(function() return built:GetHealth() end)
            local okM, mx = pcall(function() return built:GetMaxHealth() end)
            if okH and okM and type(hp) == 'number' and type(mx) == 'number'
                and mx > 0 and hp >= mx then
                ReleaseSeedUnit(brain, ep)
                ep.seedState = 'done'
                LogLine(ep.army, 'seed_factory_done base=' .. ep.baseName)
                return true
            end
        end
        if now - (ep.buildStart or now) > SEED_BUILD_TIMEOUT then
            return SeedFailed(brain, ep, 'build_timeout')
        end
        return false
    end

    return true
end

local SeedThread

local function TryForkSeed(brain, ep, now)
    ep.lastForkTry = now
    local ok = pcall(function() brain:ForkThread(SeedThread, ep.army, ep.baseName) end)
    ep.seedForked = ok == true
    return ok
end

local function StartDispatch(brain, perArmy, army, baseName, bm, ep, now)
    ep.state = 'dispatch'
    ep.dispatchTime = now
    ep.seedForked = false
    if bm.Active == false then
        pcall(function() bm:BaseActive(true) end)
    end
    if BmEngineersAlive(bm) then
        ep.seedState = 'engineers'
        LogLine(army, 'dispatch_engineers base=' .. baseName .. ' case=' .. tostring(ep.case))
        return
    end
    ep.seedState = 'starting'
    LogLine(army, 'dispatch_seed base=' .. baseName .. ' case=' .. tostring(ep.case))
    TryForkSeed(brain, ep, now)
end

local function TickBase(brain, perArmy, army, baseName, bm, humans)
    if not bm or bm.Initialized ~= true then return end
    local factories = FactoriesInRadius(brain, bm, army)
    if factories == nil then return end
    if factories > 0 then perArmy.seenAlive[baseName] = true end
    local disabled = (bm.Active == false)
    local razed = perArmy.seenAlive[baseName] == true and factories == 0
    local ep = perArmy.episodes[baseName]

    if not disabled and not razed then
        if ep then
            LogLine(army, 'recovered base=' .. baseName .. ' state=' .. tostring(ep.state))
            perArmy.episodes[baseName] = nil
        end
        return
    end

    if disabled and factories > 0 then
        -- Intact base the scenario switched off: deliberate, leave it.
        if not ep and not perArmy.intactLogged[baseName] then
            perArmy.intactLogged[baseName] = true
            LogLine(army, 'skip_intact base=' .. baseName)
        end
        return
    end

    local now = SimNow()
    if not ep then
        local case = RelationCase(army, humans)
        if case == 'none' then
            if not perArmy.noneLogged[baseName] then
                perArmy.noneLogged[baseName] = true
                LogLine(army, 'skip_neutral base=' .. baseName)
            end
            return
        end
        ep = {
            baseName = baseName,
            army = army,
            t0 = now,
            case = case,
            state = 'wait',
            seedState = 'none',
            abort = false,
        }
        perArmy.episodes[baseName] = ep
        LogLine(army, 'episode_start base=' .. baseName .. ' case=' .. case
            .. ' disabled=' .. tostring(disabled) .. ' razed=' .. tostring(razed))
        return
    end

    if ep.state == 'wait' then
        local case = RelationCase(army, humans)
        if case == 'none' then return end
        ep.case = case
        local delay = (case == 'ally') and ALLY_DELAY or ENEMY_DELAY
        if now - ep.t0 < delay then return end
        if case == 'ally' and AllyStructuresPresent(brain, bm, humans) then
            ep.t0 = now
            LogLine(army, 'wait_ally_claim base=' .. baseName)
            return
        end
        StartDispatch(brain, perArmy, army, baseName, bm, ep, now)
        return
    end

    if ep.state == 'dispatch' then
        local case = RelationCase(army, humans)
        if case ~= 'none' then ep.case = case end
        if ep.case == 'ally' and AllyStructuresPresent(brain, bm, humans) then
            if not ep.abort then
                ep.abort = true
                LogLine(army, 'abort_ally base=' .. baseName .. ' seed=' .. tostring(ep.seedState))
                if ep.seedState == 'engineers' then
                    if bm.Active then pcall(function() bm:BaseActive(false) end) end
                    perArmy.episodes[baseName] = nil
                    return
                end
            end
        end
        if ep.seedState == 'aborted' then
            if ep.case == 'ally' and bm.Active then
                pcall(function() bm:BaseActive(false) end)
            end
            perArmy.episodes[baseName] = nil
            LogLine(army, 'aborted base=' .. baseName)
            return
        end
        if ep.seedState == 'failed' then
            perArmy.episodes[baseName] = nil
            LogLine(army, 'dispatch_failed base=' .. baseName)
            return
        end
        if ep.seedState == 'done' then
            if factories > 0 then
                if bm.Active == false then pcall(function() bm:BaseActive(true) end) end
                perArmy.episodes[baseName] = nil
                LogLine(army, 'restored base=' .. baseName .. ' via=factory')
            else
                perArmy.episodes[baseName] = nil
                LogLine(army, 'done_but_razed base=' .. baseName)
            end
            return
        end
        if factories > 0 then
            if bm.Active == false then pcall(function() bm:BaseActive(true) end) end
            perArmy.episodes[baseName] = nil
            LogLine(army, 'restored base=' .. baseName .. ' via=' .. tostring(ep.seedState))
            return
        end
        if ep.seedState == 'engineers' and not BmEngineersAlive(bm) then
            ep.seedState = 'starting'
            ep.seedForked = false
            LogLine(army, 'dispatch_seed_late base=' .. baseName)
            TryForkSeed(brain, ep, now)
            return
        end
        if ep.seedState == 'starting' and not ep.seedForked
            and now - (ep.lastForkTry or 0) >= FORK_RETRY_SECONDS then
            TryForkSeed(brain, ep, now)
        end
    end
end

function TickBrain(brain)
    if not OptionEnabled() then return end
    local perArmy, army = ArmyState(brain)
    if not perArmy then return end
    if type(brain.BaseManagers) ~= 'table' then return end
    local humans = HumanArmies()
    if table.getn(humans) == 0 then
        if not perArmy.noHumansLogged then
            perArmy.noHumansLogged = true
            LogLine(army, 'watcher_idle reason=no_humans')
        end
        return
    end
    for baseName, bm in pairs(brain.BaseManagers) do
        pcall(function() TickBase(brain, perArmy, army, baseName, bm, humans) end)
    end
end

SeedThread = function(brain, army, baseName)
    local perArmy = ArmyState(brain)
    local ep = perArmy and perArmy.episodes[baseName]
    if not ep then return end
    while true do
        if SeedStep(brain, perArmy, ep) then return end
        WaitTicks(SEED_POLL_TICKS)
    end
end

local function ReclaimThread(brain)
    while true do
        pcall(function() TickBrain(brain) end)
        WaitTicks(POLL_TICKS)
    end
end

-- Forked once per AI brain from the campaign-ai OnCreateAI hook.
function StartBrain(brain)
    if not brain or not brain.ForkThread then return end
    local perArmy = ArmyState(brain)
    if not perArmy or perArmy.started then return end
    perArmy.started = true
    pcall(function() brain:ForkThread(ReclaimThread) end)
end

return {
    TickBrain = TickBrain,
    SeedStep = SeedStep,
    StartBrain = StartBrain,
}
