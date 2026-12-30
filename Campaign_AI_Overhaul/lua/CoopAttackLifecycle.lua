-- Opt-in, bounded observations only. No callbacks, orders or production changes.
-- Module-local trace state is intentionally not persistent across save/load.
local active = {}
local serial = {}
local pbmEvents = {}
local combineEvents = {}
local nextSnapshot = {}
local releaseEvents = {}
local MAX_ACTIVE = 4
local MAX_UNITS = 80
local MAX_SAMPLES = 120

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
    LOG(string.format('[COOP_ATTACK_LIFE] t=%.1f army=%s %s %s',
        GetGameTimeSeconds(), tostring(brain:GetArmyIndex()), event, detail))
end

local function Field(t, key)
    if t == nil then return 'absent' end
    local ok, value = pcall(function() return t[key] end)
    if not ok then return 'read_error' end
    if value == nil then return 'absent' end
    return tostring(value)
end

function Snapshot(brain)
    if not Enabled() then return end
    local army = brain:GetArmyIndex()
    local now = GetGameTimeSeconds()
    if nextSnapshot[army] and now < nextSnapshot[army] then return end
    nextSnapshot[army] = now + 30
    local attack = brain.AttackData or {}
    for _, field in ipairs({'PlatoonCount', 'AMPlatoonCount'}) do
        local values = attack[field]
        if type(values) ~= 'table' then
            Log(brain, 'counter_table', 'field=' .. field .. ' status=' .. (values == nil and 'absent' or 'not_table'))
        else
            local total, logged = 0, 0
            for name, value in pairs(values) do
                total = total + 1
                if logged < 32 then
                    Log(brain, 'counter', 'field=' .. field .. ' name=' .. tostring(name) .. ' value=' .. tostring(value))
                    logged = logged + 1
                end
            end
            Log(brain, 'counter_table', 'field=' .. field .. ' status=present entries=' .. total .. ' logged=' .. logged)
        end
    end
    local total, logged = 0, 0
    for kind, builders in pairs(brain.PBM and brain.PBM.Platoons or {}) do
        for _, builder in pairs(builders) do
            total = total + 1
            if logged < 40 then
                local occupied, building, free = 0, 0, 0
                for _, handle in pairs(builder.PlatoonHandles or {}) do
                    if handle == 'BUILDING' then building = building + 1
                    elseif handle then occupied = occupied + 1
                    else free = free + 1 end
                end
                Log(brain, 'pbm_handle', 'builder=' .. tostring(builder.BuilderName) .. ' type=' .. tostring(kind)
                    .. ' building=' .. building .. ' occupied=' .. occupied .. ' free=' .. free
                    .. ' named_count=' .. Field(brain.PlatoonNameCounter, builder.BuilderName))
                logged = logged + 1
            end
        end
    end
    Log(brain, 'pbm_handle_table', 'builders=' .. total .. ' logged=' .. logged)
end

function PBMDestroyed(brain, platoon)
    if not Enabled() then return end
    local army = brain:GetArmyIndex()
    local n = pbmEvents[army] or 0
    if n >= 200 then return end
    pbmEvents[army] = n + 1
    Log(brain, 'pbm_destroy_callback', 'platoon=' .. tostring(platoon)
        .. ' builder=' .. tostring(platoon.BuilderName)
        .. ' reason=unknown before_handle_release=true')
    if n == 199 then Log(brain, 'pbm_limit', 'further_callbacks_not_logged=true') end
end

-- Observe after the stock release and name-counter update; this callback also
-- fires on disband, so it is never evidence of combat loss.
function PBMReleased(brain, platoon)
    if not Enabled() then return end
    local army = brain:GetArmyIndex()
    local n = releaseEvents[army] or 0
    if n >= 200 then return end
    local ok, detail = pcall(function()
        local remaining = 0
        for _, builders in pairs(brain.PBM and brain.PBM.Platoons or {}) do
            for _, builder in pairs(builders) do
                for _, handle in pairs(builder.PlatoonHandles or {}) do
                    if handle == platoon then remaining = remaining + 1 end
                end
            end
        end
        local name = platoon.PlatoonData and platoon.PlatoonData.BuilderName
        return 'platoon=' .. tostring(platoon) .. ' builder=' .. tostring(name)
            .. ' remaining_matching_handles=' .. remaining
            .. ' named_count=' .. Field(brain.PlatoonNameCounter, name) .. ' reason=unknown'
    end)
    releaseEvents[army] = n + 1
    Log(brain, 'pbm_release_observed', ok and detail or 'status=read_error reason=unknown')
    if n == 199 then Log(brain, 'pbm_release_limit', 'further_releases_not_logged=true') end
end

function Combine(brain, name, children)
    if not Enabled() then return end
    local army = brain:GetArmyIndex()
    local budget = 200 - (combineEvents[army] or 0)
    if budget <= 0 then return end
    local n = table.getn(children)
    local limit = math.min(n, 16, budget)
    combineEvents[army] = (combineEvents[army] or 0) + limit
    for i = 1, limit do
        local child = children[i]
        Log(brain, 'combine_child', 'master=' .. tostring(name) .. ' child=' .. tostring(child)
            .. ' builder=' .. tostring(child.BuilderName) .. ' index=' .. i .. ' total=' .. n)
    end
    if n > limit then Log(brain, 'combine_truncated', 'master=' .. tostring(name) .. ' total=' .. n) end
end

local function Trace(brain, platoon, name, trace)
    local tracked = {}
    local count = 0
    local prior = {}
    local incomplete = false
    local absent = false
    local previousLock = nil
    for sample = 1, MAX_SAMPLES do
        if not Enabled() then return end
        local units = {}
        if not absent then
            local ok, exists = pcall(function() return brain:PlatoonExists(platoon) end)
            if not ok or exists == nil then
                Log(brain, 'trace_end', 'trace=' .. trace .. ' reason=exists_read_error loss=unknown')
                return
            end
            if not exists then
                absent = true
                Log(brain, 'platoon_absent', 'trace=' .. trace .. ' sample=' .. sample .. ' reason=unknown')
            else
                local read, result = pcall(function() return platoon:GetPlatoonUnits() end)
                if not read or type(result) ~= 'table' then
                    Log(brain, 'trace_end', 'trace=' .. trace .. ' reason=members_read_error loss=unknown')
                    return
                end
                units = result
            end
        end
        local current = {}
        for _, unit in pairs(units) do
            if not tracked[unit] then
                if count < MAX_UNITS then
                    count = count + 1
                    tracked[unit] = {dead = false}
                    Log(brain, 'member_seen', 'trace=' .. trace .. ' sample=' .. sample
                        .. ' entity=' .. tostring(unit.EntityId) .. ' bp=' .. tostring(unit.UnitId)
                        .. ' first_sample=' .. tostring(sample == 1))
                elseif not incomplete then
                    incomplete = true
                    Log(brain, 'trace_truncated', 'trace=' .. trace .. ' max_units=' .. MAX_UNITS)
                end
            end
            current[unit] = true
        end
        for unit, data in pairs(tracked) do
            if prior[unit] and not current[unit] and not unit.Dead then
                Log(brain, 'member_left', 'trace=' .. trace .. ' sample=' .. sample
                    .. ' entity=' .. tostring(unit.EntityId) .. ' reason=unknown')
            elseif sample > 1 and current[unit] and not prior[unit] then
                Log(brain, 'member_joined', 'trace=' .. trace .. ' sample=' .. sample
                    .. ' entity=' .. tostring(unit.EntityId) .. ' reason=unknown')
            end
            if unit.Dead and not data.dead then
                data.dead = true
                Log(brain, 'unit_dead_observed', 'trace=' .. trace .. ' sample=' .. sample
                    .. ' entity=' .. tostring(unit.EntityId) .. ' cause=unknown')
            end
        end
        prior = current
        local dead = 0
        for _, data in pairs(tracked) do
            if data.dead then dead = dead + 1 end
        end
        if count > 0 and dead == count then
            Log(brain, 'observed_cohort_dead', 'trace=' .. trace .. ' sample=' .. sample
                .. ' tracked=' .. count .. ' truncated=' .. tostring(incomplete)
                .. ' coverage=sampled_only cause=unknown platoon_loss=unproven')
            Log(brain, 'trace_end', 'trace=' .. trace .. ' reason=observed_cohort_dead loss=unknown')
            return
        end
        local lockValue = Field(ScenarioInfo.AMLockTable, name)
        if previousLock ~= nil and lockValue ~= previousLock then
            Log(brain, 'lock_change_observed', 'trace=' .. trace .. ' master=' .. tostring(name)
                .. ' sample=' .. sample .. ' before=' .. previousLock .. ' after=' .. lockValue
                .. ' reason=unknown sampling=5s')
        end
        previousLock = lockValue
        if sample == 1 or math.mod(sample, 6) == 0 then
            local data = brain.AttackData
            local lock = ScenarioInfo.AMLockTable
            Log(brain, 'state', 'trace=' .. trace .. ' master=' .. tostring(name)
                .. ' sample=' .. sample .. ' current=' .. table.getn(units) .. ' tracked=' .. count .. ' dead=' .. dead .. ' platoon_absent=' .. tostring(absent)
                .. ' truncated=' .. tostring(incomplete)
                .. ' platoon_count=' .. Field(data and data.PlatoonCount, name)
                .. ' legacy_am_count=' .. Field(data and data.AMPlatoonCount, name)
                .. ' lock=' .. Field(lock, name)
                .. ' builder_count=' .. Field(brain.PlatoonNameCounter, name))
        end
        if sample < MAX_SAMPLES then WaitTicks(50) end
    end
    Log(brain, 'trace_end', 'trace=' .. trace .. ' reason=sample_limit loss=unknown tracked=' .. count)
end

local function TraceSafe(brain, platoon, name, trace, army)
    -- Do not wrap the yielding trace in pcall: Lua 5.0 cannot yield across it.
    Trace(brain, platoon, name, trace)
    active[army] = math.max(0, (active[army] or 1) - 1)
end

function Start(brain, platoon, name)
    if not Enabled() then return end
    local army = brain:GetArmyIndex()
    if (active[army] or 0) >= MAX_ACTIVE then
        Log(brain, 'trace_skipped', 'master=' .. tostring(name) .. ' reason=active_limit')
        return
    end
    serial[army] = (serial[army] or 0) + 1
    local trace = serial[army]
    active[army] = (active[army] or 0) + 1
    Log(brain, 'trace_start', 'trace=' .. trace .. ' master=' .. tostring(name)
        .. ' platoon=' .. tostring(platoon) .. ' location=' .. tostring(platoon.PlatoonData and platoon.PlatoonData.LocationType)
        .. ' max_samples=' .. MAX_SAMPLES .. ' max_units=' .. MAX_UNITS .. ' sampling_ticks=50')
    ForkThread(TraceSafe, brain, platoon, name, trace, army)
end
