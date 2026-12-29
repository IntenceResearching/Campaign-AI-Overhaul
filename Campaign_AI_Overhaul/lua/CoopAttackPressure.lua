-- Experimental, tightly scoped AM pressure test.
-- Uses the stock AttackManager dispatch cycle and only splits a ready child list
-- after a sampled full-cohort loss, so an extra batch does not enlarge a master.
local SAMPLE_TICKS = 1
local MAX_MEMBERS = 128
local active = {}

local CAIOResolve
local function ResolveModule()
    if CAIOResolve ~= nil then return CAIOResolve or nil end
    CAIOResolve = false
    for _, mod in pairs(__active_mods or {}) do
        if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
            local ok, module = pcall(import, mod.location .. '/lua/CAIOResolve.lua')
            if ok and type(module) == 'table' then CAIOResolve = module end
            break
        end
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


-- Revenge: the bonus batch of the same queue. Per confirmed full loss the queue
-- gets up to RevengeLimitForPreset() revenge jobs (kind 'revenge') with the last
-- known position as target. Formed revenge batches get AttackFormation and an
-- attack-move to that point; normal batches keep the stock AM plan.
REVENGE_GLOBAL_CAP = 100
local REVENGE_PRESET_LIMIT = { [4] = 2, [5] = 3 }

function RevengeLimitForPreset()
    local preset = tonumber(ScenarioInfo and ScenarioInfo.Options and ScenarioInfo.Options.CAIODifficulty)
    return REVENGE_PRESET_LIMIT[preset] or 0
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
function EnqueueRevenge(brain, state, lossSerial, lastPos)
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
            kind = 'revenge', target = lastPos})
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
    local batch, seen = {}, {}
    local selectedUnits = 0
    for i = 1, table.getn(children) do
        local child = children[i]
        if child and not seen[child] then
            local readOK, units = pcall(function() return child:GetPlatoonUnits() end)
            local alive, valid, childUnits = false, readOK and type(units) == 'table', 0
            if valid then
                for _, unit in pairs(units) do
                    local deadOK, isDead = pcall(function() return unit.Dead end)
                    if not deadOK then
                        valid = false
                        break
                    elseif isDead ~= true then
                        alive = true
                        childUnits = childUnits + 1
                    end
                end
            end
            if valid and alive then
                seen[child] = true
                table.insert(batch, child)
                selectedUnits = selectedUnits + childUnits
                if table.getn(batch) >= base then break end
            end
        end
    end
    if table.getn(batch) < base then
        Log(brain, 'batch_deferred', 'master=' .. name .. ' available=' .. table.getn(children)
            .. ' live_unique=' .. table.getn(batch) .. ' required=' .. base .. ' reason=incomplete_roster')
        return {}, nil, true
    end
    state.batchSerial = state.batchSerial + 1
    local job = state.jobs[1]
    local token = {
        key = key,
        serial = state.batchSerial,
        kind = job and job.kind or 'stock',
        jobId = job and job.id or nil,
        target = job and job.target or nil,
        selectedUnits = selectedUnits,
    }
    Log(brain, 'batch_selected', 'master=' .. name .. ' kind=' .. token.kind
        .. ' selected=' .. base .. ' selected_units=' .. selectedUnits
        .. ' available=' .. table.getn(children) .. ' queued_batches=' .. table.getn(state.jobs))
    return batch, token, true
end

-- Commit queue state only after the stock CombinePlatoons call succeeds.
function BatchFormed(brain, token, platoon)
    if not token or not token.key then return end
    local state = ScenarioInfo.CoopAttackPressureState
        and ScenarioInfo.CoopAttackPressureState[token.key]
    if not state or token.serial ~= state.batchSerial then return end
    if token.kind == 'normal' or token.kind == 'bonus' or token.kind == 'revenge' then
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

local function CreditFullLoss(brain, name, platoon, count, sample, lastPos)
    local state = State(brain, name)
    state.armed = true
    state.lossSerial = state.lossSerial + 1
    local normalId = tostring(state.lossSerial) .. ':normal'
    table.insert(state.jobs, {id = normalId, kind = 'normal'})
    local added, reason = EnqueueRevenge(brain, state, state.lossSerial, lastPos)
    Log(brain, 'sampled_full_cohort_loss', 'master=' .. name .. ' platoon=' .. tostring(platoon)
        .. ' tracked=' .. count .. ' samples=' .. sample .. ' no_observed_roster_change=true'
        .. ' queued_batches=' .. table.getn(state.jobs) .. ' loss_serial=' .. state.lossSerial
        .. ' revenge_added=' .. added .. ' revenge_reason=' .. reason)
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
                    members[unit] = {dead = false}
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
                CreditFullLoss(brain, name, platoon, count, sample, lastPos)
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
