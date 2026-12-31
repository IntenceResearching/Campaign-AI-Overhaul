-- Experimental, tightly scoped AM pressure test.
-- Uses the stock AttackManager dispatch cycle and only splits a ready child list
-- after a sampled full-cohort loss, so an extra batch does not enlarge a master.
local SAMPLE_TICKS = 1
local MAX_MEMBERS = 128
local active = {}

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

local function PressureMode()
    local resolve = ResolveModule()
    if resolve then resolve.Apply() end
    local mode = ScenarioInfo and ScenarioInfo.Options
        and ScenarioInfo.Options.CoopAttackPressure
    if mode == 2 or mode == 3 or mode == 4 then return mode end
    return 1
end

local function HumanArmySet()
    local result, found = {}, false
    for _, army in pairs(ScenarioInfo and ScenarioInfo.HumanPlayers or {}) do
        if type(army) == 'number' then
            result[army] = true
            found = true
        end
    end
    return result, found
end

local function EnabledFor(brain)
    local mode = PressureMode()
    if mode == 1 then return false end
    local indexOK, index = pcall(function() return brain:GetArmyIndex() end)
    if not indexOK or type(index) ~= 'number' then return false end
    local humans, hasHumans = HumanArmySet()
    if humans[index] then return false end
    local civilianOK, civilian = pcall(function() return ArmyIsCivilian(index) end)
    if not civilianOK or civilian == true then return false end
    if mode == 4 then return true end
    if not hasHumans then return false end

    local alliedToAll, enemyToAll = true, true
    for human in pairs(humans) do
        local allyOK, allied = pcall(function() return IsAlly(index, human) end)
        local enemyOK, enemy = pcall(function() return IsEnemy(index, human) end)
        if not allyOK or not enemyOK then return false end
        if allied ~= true then alliedToAll = false end
        if enemy ~= true then enemyToAll = false end
    end
    if mode == 2 then return alliedToAll end
    if mode == 3 then return enemyToAll end
    return false
end

-- True when attack pressure (and therefore revenge observation) is enabled
-- for this brain/army under the resolved scope. Exported for other modules.
function PressureEnabledFor(brain)
    return EnabledFor(brain)
end

local function Log(brain, event, detail)
    local resolve = ResolveModule()
    if not (resolve and resolve.FullEnabled()) then return end
    LOG(string.format('[COOP_ATTACK_PRESSURE] t=%.1f army=%s %s %s',
        GetGameTimeSeconds(), tostring(brain:GetArmyIndex()), event, detail))
end

local function BaseActive(brain, location)
    local ok, active = pcall(function()
        local manager = brain.BaseManagers and brain.BaseManagers[location]
        return manager and manager.Active
    end)
    return ok and active == true
end


-- Tech tier of a unit: 1-3 from blueprint categories (4 = experimental),
-- falling back to the tier digit in the blueprint id ("uel0303" -> 3).
-- Returns nil when neither source is readable.
function UnitTier(unit)
    local id
    local ok, value = pcall(function() return unit:GetBlueprintId() end)
    if ok then id = value end
    if id == nil then
        local ok2, value2 = pcall(function() return unit.Blueprint and unit.Blueprint.BlueprintId end)
        if ok2 then id = value2 end
    end
    if type(id) ~= 'string' then return nil end
    local bp = __blueprints and __blueprints[id]
    local cats = bp and bp.Categories
    if type(cats) == 'table' then
        if cats.EXPERIMENTAL then return 4 end
        if cats.TECH3 then return 3 end
        if cats.TECH2 then return 2 end
        if cats.TECH1 then return 1 end
    end
    local _, _, tier = string.find(id, '^%a%a%a0([1-4])')
    if tier then return tonumber(tier) end
    return nil
end

-- Dominant tier from a tier->count table; ties go to the higher tier.
function MajorityTier(counts)
    local best, bestCount = nil, 0
    for tier, n in pairs(counts or {}) do
        if type(tier) == 'number' and type(n) == 'number'
            and (n > bestCount or (n == bestCount and best ~= nil and tier > best)) then
            best, bestCount = tier, n
        end
    end
    return best
end

-- Synchronized sim RNG: engine Random() gives every peer the same
-- draw sequence; math.random is unsynchronized in FAF sim and would
-- desync co-op games (fallback only where Random is absent, tests).
local function SimRandomInt(n)
    local fn = rawget(_G, 'Random')
    local t = type(fn)
    if (t == 'function' or t == 'cfunction') and type(n) == 'number' and n >= 1 then
        return fn(1, n)
    end
    return math.random(n)
end

local function ShuffleList(list)
    for i = table.getn(list), 2, -1 do
        local j = SimRandomInt(i)
        list[i], list[j] = list[j], list[i]
    end
    return list
end

-- Revenge: the bonus batch of the same queue. Per confirmed full loss the queue
-- gets up to RevengeLimitForPreset() revenge jobs (kind 'revenge') with the last
-- known position as target and the destroyed squad's tier. There is no normal
-- replacement job: a full loss queues revenge jobs only. Formed revenge batches
-- are randomly picked from the ready child platoons, preferring whole platoons
-- of the destroyed squad's tier (see PrepareBatch), and get AttackFormation
-- plus an attack-move to the target point.
REVENGE_GLOBAL_CAP = 100
-- Revenge batches per fully lost squad. Single source of truth for the
-- preset numbers is CAIOResolve PRESETS (Easy 0, Medium 1, Hard 2,
-- Ultrahard 3): Apply() overwrites the lobby option value like every
-- other preset field, and Boost() is the one reader. This function only
-- delegates (with a raw-option fallback if the resolve module is
-- unreachable). The duplicate REVENGE_PRESET_LIMIT table that used to
-- live here is gone.
local REVENGE_CUSTOM_MAX = 10

function RevengeLimitForPreset()
    local resolve = ResolveModule()
    if resolve and resolve.Boost then return resolve.Boost() end
    local options = ScenarioInfo and ScenarioInfo.Options
    local configured = tonumber(options and options.CoopAttackPressureRevenge)
    if configured == nil then return 0 end
    if configured < 0 then configured = 0 end
    if configured > REVENGE_CUSTOM_MAX then configured = REVENGE_CUSTOM_MAX end
    return math.floor(configured)
end

function RevengeThread(target)
    return function(platoon)
        platoon:AggressiveMoveToLocation(target)
    end
end

local function RevengeQueued(armyIndex)
    ScenarioInfo.CoopRevengeQueued = ScenarioInfo.CoopRevengeQueued or {}
    return ScenarioInfo.CoopRevengeQueued[armyIndex] or 0
end

local function RevengeSent(armyIndex)
    ScenarioInfo.CoopRevengeSent = ScenarioInfo.CoopRevengeSent or {}
    return ScenarioInfo.CoopRevengeSent[armyIndex] or 0
end

-- Returns the number of revenge jobs added and a reason when none/fewer were added.
function EnqueueRevenge(brain, state, lossSerial, lastPos, tier)
    local limit = RevengeLimitForPreset()
    if limit <= 0 then return 0, 'limit_zero' end
    if not lastPos then return 0, 'no_target_point' end
    local armyIndex = brain:GetArmyIndex()
    local added = 0
    for i = 1, limit do
        if RevengeSent(armyIndex) + RevengeQueued(armyIndex) >= REVENGE_GLOBAL_CAP then
            return added, 'global_cap'
        end
        table.insert(state.jobs, {id = tostring(lossSerial) .. ':revenge' .. tostring(i),
            kind = 'revenge', target = lastPos, tier = tier})
        ScenarioInfo.CoopRevengeQueued[armyIndex] = RevengeQueued(armyIndex) + 1
        added = added + 1
    end
    return added, 'ok'
end

local function State(brain, name)
    local army = brain:GetArmyIndex()
    ScenarioInfo.CoopAttackPressureState = ScenarioInfo.CoopAttackPressureState or {}
    local key = tostring(army) .. ':' .. name
    local state = ScenarioInfo.CoopAttackPressureState[key]
    if not state then
        state = {jobs = {}, armed = false, lossSerial = 0, batchSerial = 0}
        ScenarioInfo.CoopAttackPressureState[key] = state
    end
    if type(state.jobs) ~= 'table' then state.jobs = {} end
    return state, key
end

local function Contains(name, token)
    return string.find(name, token, 1, true) ~= nil
end

local function MasterKind(name)
    if type(name) ~= 'string' then return nil end
    if Contains(name, 'Defense') or Contains(name, 'ReactiveAI')
        or Contains(name, 'CategoryHunter') then
        return nil
    end
    local generatedNaval = ScenarioInfo and ScenarioInfo.CoopAttackPressureNavalMasters
        and ScenarioInfo.CoopAttackPressureNavalMasters[name]
    if generatedNaval then return 'generated_naval' end
    if Contains(name, 'HeavyLandAttack') or Contains(name, 'NavalFleet')
        or Contains(name, 'BomberEscort') then
        return nil
    end
    if Contains(name, 'BasicLandAttack') then return 'single' end
    if Contains(name, 'AirAttacks') and Contains(name, '_AirAttack') then return 'single' end
    if Contains(name, 'LightAirAttack') then return 'single' end
    if Contains(name, 'NavalAttacks') then return 'single' end
    if Contains(name, 'LandAssault') then return 'land_assault' end
    return nil
end

local function BaseCountValue(name, default)
    if not ScenarioInfo or not ScenarioInfo.Options then return nil end
    local difficulty = ScenarioInfo.Options.Difficulty or 3
    local value = ScenarioInfo.OSPlatoonCounter
        and ScenarioInfo.OSPlatoonCounter[name .. '_D' .. difficulty]
    if value == nil then value = default or difficulty end
    if type(value) ~= 'number' or value <= 0 then return nil end
    return value
end

function IsTarget(name)
    return MasterKind(name) ~= nil
end

function BaseCount(name)
    local kind = MasterKind(name)
    if not kind then return nil end
    if kind == 'generated_naval' then return 1 end
    local difficulty = ScenarioInfo and ScenarioInfo.Options and ScenarioInfo.Options.Difficulty or 3
    local default = kind == 'land_assault' and difficulty + 2 or difficulty
    return BaseCountValue(name, default)
end

-- Called only by the stock GenerateNaval child-build condition. The marker is
-- runtime class evidence, so every generated NavalOpAI is handled without
-- relying on a map name, user-supplied master name, or scenario-specific list.
function NavalChildBuildAllowed(brain, name, counter)
    if type(name) ~= 'string' or type(counter) ~= 'number' or not ScenarioInfo then
        return type(counter) == 'number' and counter < 1
    end
    ScenarioInfo.CoopAttackPressureNavalMasters = ScenarioInfo.CoopAttackPressureNavalMasters or {}
    ScenarioInfo.CoopAttackPressureNavalMasters[name] = true
    return ChildBuildAllowed(brain, name, counter, 1)
end

local function PendingChildren(brain, name)
    local ok, count = pcall(function()
        local pbm = brain.PBM
        if not pbm or type(pbm.Platoons) ~= 'table' then return nil end
        local pending, seen = 0, {}
        for _, builders in pairs(pbm.Platoons) do
            for _, builder in pairs(builders) do
                if builder and not seen[builder] then
                    seen[builder] = true
                    local belongs = false
                    for _, master in pairs(builder.PlatoonData and builder.PlatoonData.AMPlatoons or {}) do
                        if master == name then belongs = true; break end
                    end
                    if belongs then
                        for _, handle in pairs(builder.PlatoonHandles or {}) do
                            if handle == 'BUILDING' then pending = pending + 1 end
                        end
                    end
                end
            end
        end
        return pending
    end)
    if not ok or count == nil then return nil end
    return count
end

-- The stock child condition remains unchanged until a supported AM path is
-- armed. It then sizes production to queued batches and includes in-flight PBM
-- handles. A zero/invalid baseline never receives an experimental quota.
function ChildBuildAllowed(brain, name, counter, base)
    if not IsTarget(name) or not EnabledFor(brain) then
        return type(base) == 'number' and counter < base
    end
    if type(base) ~= 'number' or base <= 0 then return false end
    local state = State(brain, name)
    local jobs = table.getn(state.jobs)
    if not state.armed and jobs == 0 then return counter < base end
    local now = GetGameTimeSeconds()
    local shouldLog = not state.lastQuotaLog or now >= state.lastQuotaLog
    if shouldLog then state.lastQuotaLog = now + 30 end
    local pending = PendingChildren(brain, name)
    if pending == nil then
        if shouldLog then Log(brain, 'child_build_deferred', 'master=' .. name .. ' reason=pending_handles_unreadable') end
        return false
    end
    local batches = jobs > 0 and jobs or 1
    local target = base * batches
    local allowed = counter + pending < target
    if shouldLog then
        Log(brain, 'child_quota', 'master=' .. name .. ' registered=' .. counter
            .. ' pending=' .. pending .. ' target=' .. target .. ' queued_batches=' .. jobs
            .. ' allowed=' .. tostring(allowed))
    end
    return allowed
end

-- Returns the original list unchanged before the experiment is armed.
-- Afterwards it takes exactly one baseline-sized queued batch (or stock-sized
-- remainder); incomplete lists are deferred rather than combined oversized.
function PrepareBatch(brain, name, children, base)
    if not IsTarget(name) or not EnabledFor(brain) then return children, nil, false end
    if type(base) ~= 'number' or base <= 0 then return children, nil, false end
    local state, key = State(brain, name)
    if not state.armed then return children, nil, false end
    if base ~= math.floor(base) or type(children) ~= 'table' then
        Log(brain, 'batch_deferred', 'master=' .. name .. ' reason=invalid_base_or_list')
        return {}, nil, true
    end
    local job = state.jobs[1]
    local candidates, seen = {}, {}
    for i = 1, table.getn(children) do
        local child = children[i]
        if child and not seen[child] then
            local readOK, units = pcall(function() return child:GetPlatoonUnits() end)
            local alive, valid, childUnits = false, readOK and type(units) == 'table', 0
            local tierCounts = {}
            if valid then
                for _, unit in pairs(units) do
                    local deadOK, isDead = pcall(function() return unit.Dead end)
                    if not deadOK then
                        valid = false
                        break
                    elseif isDead ~= true then
                        alive = true
                        childUnits = childUnits + 1
                        local tier = UnitTier(unit)
                        if tier then tierCounts[tier] = (tierCounts[tier] or 0) + 1 end
                    end
                end
            end
            if valid and alive then
                seen[child] = true
                table.insert(candidates, {child = child, units = childUnits, tier = MajorityTier(tierCounts)})
            end
        end
    end
    if table.getn(candidates) < base then
        Log(brain, 'batch_deferred', 'master=' .. name .. ' available=' .. table.getn(children)
            .. ' live_unique=' .. table.getn(candidates) .. ' required=' .. base .. ' reason=incomplete_roster')
        return {}, nil, true
    end
    -- Revenge batches are picked at random from the ready child platoons,
    -- preferring whole platoons of the destroyed squad's tier (units inside a
    -- child platoon are never split or mixed). Other tiers only fill the batch
    -- when same-tier platoons are short (tier_fallback=true in the log). Stock
    -- batches keep the original list order.
    local pool = candidates
    local tierFallback = false
    if job and job.kind == 'revenge' then
        ShuffleList(candidates)
        local same, other = {}, {}
        for i = 1, table.getn(candidates) do
            local cand = candidates[i]
            if job.tier == nil or cand.tier == nil or cand.tier == job.tier then
                table.insert(same, cand)
            else
                table.insert(other, cand)
            end
        end
        pool = same
        if table.getn(pool) < base then
            tierFallback = true
            pool = {}
            for i = 1, table.getn(same) do table.insert(pool, same[i]) end
            for i = 1, table.getn(other) do table.insert(pool, other[i]) end
        end
    end
    local batch, selectedUnits = {}, 0
    for i = 1, base do
        table.insert(batch, pool[i].child)
        selectedUnits = selectedUnits + pool[i].units
    end
    state.batchSerial = state.batchSerial + 1
    local token = {
        key = key,
        serial = state.batchSerial,
        kind = job and job.kind or 'stock',
        jobId = job and job.id or nil,
        target = job and job.target or nil,
        tier = job and job.tier or nil,
        selectedUnits = selectedUnits,
    }
    Log(brain, 'batch_selected', 'master=' .. name .. ' kind=' .. token.kind
        .. ' selected=' .. base .. ' selected_units=' .. selectedUnits
        .. ' available=' .. table.getn(children) .. ' queued_batches=' .. table.getn(state.jobs)
        .. ' tier=' .. tostring(token.tier) .. ' tier_fallback=' .. tostring(tierFallback))
    return batch, token, true
end

-- Commit queue state only after the stock CombinePlatoons call succeeds.
function BatchFormed(brain, token, platoon)
    if not token or not token.key then return end
    local state = ScenarioInfo.CoopAttackPressureState
        and ScenarioInfo.CoopAttackPressureState[token.key]
    if not state or token.serial ~= state.batchSerial then return end
    if token.kind == 'revenge' then
        local job = state.jobs[1]
        if not job or job.id ~= token.jobId or job.kind ~= token.kind then return end
        table.remove(state.jobs, 1)
        if token.kind == 'revenge' then
            local armyIndex = brain:GetArmyIndex()
            ScenarioInfo.CoopRevengeQueued[armyIndex] = math.max(0, RevengeQueued(armyIndex) - 1)
            ScenarioInfo.CoopRevengeSent[armyIndex] = RevengeSent(armyIndex) + 1
        end
    elseif token.kind ~= 'stock' then
        return
    end
    local actualUnits = 'read_error'
    local readOK, units = pcall(function() return platoon:GetPlatoonUnits() end)
    if readOK and type(units) == 'table' then
        actualUnits = 0
        for _, unit in pairs(units) do
            local deadOK, isDead = pcall(function() return unit.Dead end)
            if not deadOK then
                actualUnits = 'read_error'
                break
            elseif isDead ~= true then
                actualUnits = actualUnits + 1
            end
        end
    end
    Log(brain, 'batch_formed', 'kind=' .. token.kind .. ' expected_units=' .. token.selectedUnits
        .. ' actual_units=' .. actualUnits .. ' queued_batches_remaining=' .. table.getn(state.jobs))
end

local function CreditFullLoss(brain, name, platoon, count, sample, lastPos, tier)
    local state = State(brain, name)
    state.armed = true
    state.lossSerial = state.lossSerial + 1
    -- Revenge jobs only: no normal replacement batch is queued any more.
    local added, reason = EnqueueRevenge(brain, state, state.lossSerial, lastPos, tier)
    Log(brain, 'sampled_full_cohort_loss', 'master=' .. name .. ' platoon=' .. tostring(platoon)
        .. ' tracked=' .. count .. ' samples=' .. sample .. ' no_observed_roster_change=true'
        .. ' queued_batches=' .. table.getn(state.jobs) .. ' loss_serial=' .. state.lossSerial
        .. ' revenge_added=' .. added .. ' revenge_reason=' .. reason
        .. ' tier=' .. tostring(tier))
end

local function Observe(brain, platoon, name, key, location)
    local members = {}
    local count = 0
    local sample = 0
    local sawAlive = false
    local reason
    local lastPos
    while EnabledFor(brain) do
        sample = sample + 1
        if not location or not BaseActive(brain, location) then reason = 'base_inactive_or_phase_closed'; break end
        local existsOK, exists = pcall(function() return brain:PlatoonExists(platoon) end)
        if not existsOK or exists == nil then reason = 'exists_read_error'; break end
        local current = {}
        if exists then
            local readOK, units = pcall(function() return platoon:GetPlatoonUnits() end)
            if not readOK or type(units) ~= 'table' then reason = 'members_read_error'; break end
            for _, unit in pairs(units) do
                if not members[unit] then
                    if sample > 1 then reason = 'member_joined'; break end
                    count = count + 1
                    if count > MAX_MEMBERS then reason = 'member_limit'; break end
                    members[unit] = {dead = false, tier = UnitTier(unit)}
                end
                current[unit] = true
            end
            if reason then break end
        end
        if count == 0 then reason = 'empty_initial_roster'; break end

        local dead = 0
        for unit, data in pairs(members) do
            local deadOK, isDead = pcall(function() return unit.Dead end)
            if not deadOK then reason = 'dead_state_read_error'; break end
            if not current[unit] and isDead ~= true then
                reason = isDead == nil and 'dead_state_unknown' or 'member_left_alive'
                break
            end
            data.dead = isDead == true
            if data.dead then dead = dead + 1 else
                local posOK, pos = pcall(function() return unit:GetPosition() end)
                if posOK and type(pos) == 'table' then lastPos = pos end
            end
        end
        if reason then break end
        if dead == count then
            if sawAlive then
                local tierCounts = {}
                for _, data in pairs(members) do
                    if data.tier then tierCounts[data.tier] = (tierCounts[data.tier] or 0) + 1 end
                end
                CreditFullLoss(brain, name, platoon, count, sample, lastPos, MajorityTier(tierCounts))
                return
            end
            reason = 'never_observed_alive'
            break
        end
        sawAlive = true
        if not exists then reason = 'platoon_absent_with_survivors'; break end
        WaitTicks(SAMPLE_TICKS)
    end
    if not reason then reason = 'option_disabled' end
    Log(brain, 'cohort_unconfirmed', 'master=' .. name .. ' platoon=' .. tostring(platoon)
        .. ' reason=' .. reason .. ' sample=' .. sample)
end

local function ObserveSafe(brain, platoon, name, key, location)
    Observe(brain, platoon, name, key, location)
    active[key] = nil
end

function Start(brain, platoon, name)
    if not IsTarget(name) or not EnabledFor(brain) then return false end
    local dataOK, location = pcall(function() return platoon.PlatoonData and platoon.PlatoonData.LocationType end)
    local base = BaseCount(name)
    if not dataOK or type(location) ~= 'string' or not base or not BaseActive(brain, location) then
        Log(brain, 'observer_skipped', 'master=' .. name .. ' location=' .. tostring(location)
            .. ' reason=target_base_inactive_or_zero_quota')
        return false
    end
    local _, key = State(brain, name)
    if active[key] then
        Log(brain, 'trace_skipped', 'master=' .. name .. ' reason=observer_already_active')
        return false
    end
    active[key] = true
    Log(brain, 'cohort_watch_start', 'master=' .. name .. ' platoon=' .. tostring(platoon)
        .. ' sampling_ticks=' .. SAMPLE_TICKS .. ' max_members=' .. MAX_MEMBERS)
    ForkThread(ObserveSafe, brain, platoon, name, key, location)
    return true
end

function SupportedMasterKind(name)
    return MasterKind(name)
end
