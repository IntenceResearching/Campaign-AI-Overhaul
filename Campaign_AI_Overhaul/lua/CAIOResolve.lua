-- CAIO difficulty resolution layer.
--
-- CAIO Difficulty (lobby option `CAIODifficulty`) is a master preset that
-- overrides the CAIO:OPT behavior options before any gameplay system reads
-- them. Custom (key 1) is a no-op: the configured CAIO:OPT values are used.
-- Easy/Medium/Hard/Ultrahard write fixed values into ScenarioInfo.Options for:
--   CoopEngineerMinimum, CoopFactoryEngineerAssist,
--   CoopStructureAutoUpgrade, CoopFactoryAutoUpgrade, CoopAttackPressure.
-- Difficulty presets also fix the revenge batch count per fully lost attack
-- squad (Easy 0, Medium 1, Hard 2, Ultrahard 3). Custom uses the lobby option
-- CoopAttackPressureRevenge instead (0-10, default 0). Medium/Hard/Ultrahard
-- arm the attack-pressure scope for enemy AI armies (mode 3) so their revenge
-- counts can actually trigger; Easy leaves the scope disabled (mode 1).
--
-- Apply() is idempotent and never yields, so every read site can call it.

local PRESETS = {
    -- key 2: Easy
    [2] = {
        CoopEngineerMinimum = 2,
        CoopFactoryEngineerAssist = 0,
        CoopStructureAutoUpgrade = 1,
        CoopFactoryAutoUpgrade = 1,
        CoopAttackPressure = 1,
        Boost = 0,
    },
    -- key 3: Medium
    [3] = {
        CoopEngineerMinimum = 4,
        CoopFactoryEngineerAssist = 1,
        CoopStructureAutoUpgrade = 2,
        CoopFactoryAutoUpgrade = 1,
        CoopAttackPressure = 3,
        Boost = 1,
    },
    -- key 4: Hard
    [4] = {
        CoopEngineerMinimum = 6,
        CoopFactoryEngineerAssist = 3,
        CoopStructureAutoUpgrade = 2,
        CoopFactoryAutoUpgrade = 2,
        CoopAttackPressure = 3,
        Boost = 2,
    },
    -- key 5: Ultrahard
    [5] = {
        CoopEngineerMinimum = 6,
        CoopFactoryEngineerAssist = 8,
        CoopStructureAutoUpgrade = 2,
        CoopFactoryAutoUpgrade = 2,
        CoopAttackPressure = 3,
        Boost = 3,
    },
}

-- Log level helpers shared by the emitters:
--   1 = Disabled, 2 = Compact (default), 3 = Full.
function LogLevel()
    local value = ScenarioInfo and ScenarioInfo.Options
        and tonumber(ScenarioInfo.Options.CAIOLogLevel)
    if value == 1 or value == 2 or value == 3 then return value end
    return 2
end

-- Operational events and warnings: on at Compact and Full.
function EventsEnabled()
    return LogLevel() >= 2
end

-- Periodic counter samples and debug streams: only at Full.
function FullEnabled()
    return LogLevel() == 3
end

-- Debug subsystem gate: its own toggle AND Full level.
function DebugEnabled(toggle)
    return toggle == 2 and LogLevel() == 3
end

-- Returns the revenge batch count queued per fully lost attack squad.
-- A difficulty preset wins (Easy 0, Medium 1, Hard 2, Ultrahard 3); under
-- Custom the lobby option CoopAttackPressureRevenge applies (default 0).
function Boost()
    Apply()
    local preset = tonumber(ScenarioInfo and ScenarioInfo.CoopAttackPressureBoost)
    if preset ~= nil then return math.floor(math.max(preset, 0)) end
    local configured = tonumber(ScenarioInfo and ScenarioInfo.Options
        and ScenarioInfo.Options.CoopAttackPressureRevenge)
    if configured ~= nil then return math.floor(math.min(math.max(configured, 0), 10)) end
    return 0
end

function Apply()
    if not ScenarioInfo or not ScenarioInfo.Options then return end
    if ScenarioInfo.CAIODifficultyApplied then return end
    ScenarioInfo.CAIODifficultyApplied = true
    local options = ScenarioInfo.Options
    local preset = tonumber(options.CAIODifficulty)
    local values = preset and PRESETS[preset]
    if not values then return end
    options.CoopEngineerMinimum = values.CoopEngineerMinimum
    options.CoopFactoryEngineerAssist = values.CoopFactoryEngineerAssist
    options.CoopStructureAutoUpgrade = values.CoopStructureAutoUpgrade
    options.CoopFactoryAutoUpgrade = values.CoopFactoryAutoUpgrade
    options.CoopAttackPressure = values.CoopAttackPressure
    ScenarioInfo.CoopAttackPressureBoost = values.Boost
end

return {
    LogLevel = LogLevel,
    EventsEnabled = EventsEnabled,
    FullEnabled = FullEnabled,
    DebugEnabled = DebugEnabled,
    Boost = Boost,
    Apply = Apply,
}
