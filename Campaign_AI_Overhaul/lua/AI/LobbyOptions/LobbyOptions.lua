-- Campaign AI Overhaul lobby options.
-- Families:
--   CAIO Difficulty - master preset that overrides the CAIO:OPT behavior settings below.
--   CAIO:OPT        - options that drive the real gameplay systems.
--   CAIO:LOG        - options that control what is written to the game log.
--   CAIO:DEBUG      - debug subsystems (sampling/trace), for troubleshooting only.
--
-- NOTE: the `default` field is a 1-based INDEX into the `values` array (FA lobby
-- convention); runtime code always receives the selected entry's `key`.
local CAIOpts = {
    -- ==================================================================
    -- CAIO Difficulty (master preset)
    -- ==================================================================
    {
        default = 1,
        label = "CAIO Difficulty",
        help = "Master difficulty preset. Custom uses the CAIO:OPT settings exactly as configured. Easy, Medium, Hard and Ultrahard override the CAIO:OPT behavior settings (engineer staff, factory assist, structure/factory auto-upgrade, revenge batches) regardless of those values. Medium, Hard and Ultrahard also enable aggressive extra attack batches for enemy AI armies (revenge batches per fully lost attack squad: Easy 0, Medium 1, Hard 2, Ultrahard 3).",
        key = 'CAIODifficulty',
        values = {
            {
                text = "Custom",
                help = "Use the CAIO:LOG, CAIO:DEBUG and CAIO:OPT settings as configured below.",
                key = 1,
            },
            {
                text = "Easy",
                help = "Engineer staff minimum 2, no bonus factory engineers, no structure or factory auto-upgrades.",
                key = 2,
            },
            {
                text = "Medium",
                help = "Engineer staff minimum 4, 1 bonus engineer per factory, non-factory structures auto-upgrade, factories do not.",
                key = 3,
            },
            {
                text = "Hard",
                help = "Engineer staff minimum 6, 3 bonus engineers per factory, all structures auto-upgrade. Enemy AI also sends two extra revenge attack batches after a fully lost attack squad.",
                key = 4,
            },
            {
                text = "Ultrahard",
                help = "Engineer staff minimum 6, 8 bonus engineers per factory, all structures auto-upgrade. Enemy AI also sends three extra revenge attack batches after a fully lost attack squad.",
                key = 5,
            },
        },
    },

    -- ==================================================================
    -- CAIO:OPT - real gameplay systems
    -- ==================================================================
    {
        default = 2,
        label = "CAIO:OPT Idle factory auto-upgrade",
        help = "Independent of bonus engineers. Enabled by default. Stock Kill and KillOrCapture structure targets follow completed upgrades. Overridden by CAIO Difficulty unless it is Custom.",
        key = 'CoopFactoryAutoUpgrade',
        values = {
            { text = "Disabled", help = "Do not request extra idle factory upgrades; mission-requested upgrades are unchanged.", key = 1 },
            { text = "Enabled", help = "Allow sequential idle factory upgrades with standard objective target migration.", key = 2 },
        },
    },
    {
        default = 2,
        label = "CAIO:OPT Idle non-factory structure auto-upgrade",
        help = "Sequential canonical blueprint upgrades of owned BaseManager structures, including initial spawns proven by maintenance identity. Enabled by default. Overridden by CAIO Difficulty unless it is Custom.",
        key = 'CoopStructureAutoUpgrade',
        values = {
            { text = "Disabled", help = "Do not request extra non-factory upgrades; existing orders and mission upgrades remain unchanged.", key = 1 },
            { text = "Enabled", help = "Allow budgeted canonical blueprint upgrades for named BaseManager structures.", key = 2 },
        },
    },
    {
        default = 5,
        label = "CAIO:OPT Minimum base engineer staff",
        help = "Raises nonzero campaign BaseManager engineer quotas to this minimum, for allied and enemy AI. Preserves zero and higher quotas. Default: at least 6. Overridden by CAIO Difficulty unless it is Custom.",
        key = 'CoopEngineerMinimum',
        values = {
            { text = "Disabled", help = "Use the mission's original engineer quotas.", key = 0 },
            { text = "At least 2", help = "Raise nonzero quotas below two to two.", key = 2 },
            { text = "At least 3", help = "Raise nonzero quotas below three to three.", key = 3 },
            { text = "At least 4", help = "Raise nonzero quotas below four to four.", key = 4 },
            { text = "At least 6", help = "Raise nonzero quotas below six to six.", key = 6 },
        },
    },
    {
        default = 3,
        label = "CAIO:OPT Bonus factory engineers per factory",
        help = "Build up to this many additional engineers for each eligible BaseManager factory, outside its normal engineer quota. Default: 2 per factory. Overridden by CAIO Difficulty unless it is Custom.",
        value_help = "Limit of %s additional engineers assigned to each eligible factory; 0 disables bonus engineers only.",
        key = 'CoopFactoryEngineerAssist',
        values = {
            { text = "Disabled (0)", help = "No bonus factory engineers.", key = 0 },
            { text = "1 per factory", key = 1 },
            { text = "2 per factory", key = 2 },
            { text = "3 per factory", key = 3 },
            { text = "4 per factory", key = 4 },
            { text = "5 per factory", key = 5 },
            { text = "6 per factory", key = 6 },
            { text = "7 per factory", key = 7 },
            { text = "8 per factory", key = 8 },
        },
    },
    {
        default = 2,
        label = "CAIO:OPT Bonus engineers: temporary construction guard",
        help = "Temporarily lend nearest bonus helpers (X/Z distance only) to registered engineers building structures. Keeps their assigned factory as home and returns helpers when the helper is no longer needed.",
        key = 'CoopBonusConstructionGuard',
        values = {
            { text = "Disabled", help = "Bonus helpers guard their assigned factories only.", key = 1 },
            { text = "Enabled", help = "Allow bounded nearest-helper construction loans; bonus engineers must be enabled separately.", key = 2 },
        },
    },
    {
        default = 1,
        label = "CAIO:OPT Use available pool engineers first",
        help = "Temporarily defer ordinary engineer production only while the base's existing PBM work builder can form from ArmyPool. Subject to PBM checks and timing.",
        key = 'CoopEngineerPoolFirst',
        values = {
            { text = "Disabled", help = "Keep existing engineer production conditions.", key = 1 },
            { text = "Enabled", help = "Prefer available pool engineers; subject to PBM checks and timing.", key = 2 },
        },
    },
    {
        default = 1,
        label = "CAIO:OPT Construction assist limit",
        help = "Limits observed guards and pending reservations for registered construction leaders in the generic assist thread. Other assist leaders keep ASSIST1.0 handoff behavior.",
        key = 'CoopAssistHandoffLimit',
        values = {
            { text = "Disabled", help = "Keep ASSIST1.0 handoff behavior.", key = 1 },
            { text = "Two guards", help = "Limit generic assist to two guards or pending reservations per registered leader.", key = 2 },
            { text = "Three guards", help = "Limit generic assist to three guards or pending reservations per registered leader.", key = 3 },
            { text = "Four guards", help = "Limit generic assist to four guards or pending reservations per registered leader.", key = 4 },
        },
    },
    {
        default = 1,
        label = "CAIO:OPT Extra attack batches after full loss",
        help = "Queues revenge attack batches through the existing AttackManager after a sampled full-cohort loss of a supported single-pool attack class. No normal replacement batch is queued. Side scope here is used only when CAIO Difficulty is Custom; Medium, Hard and Ultrahard force enemy-AI aggression on.",
        key = 'CoopAttackPressure',
        values = {
            { text = "Disabled", help = "No attack pressure changes.", key = 1 },
            { text = "Allied AI only", help = "Apply to supported AI armies allied to every human player.", key = 2 },
            { text = "Enemy AI only", help = "Apply to supported AI armies hostile to every human player.", key = 3 },
            { text = "All AI", help = "Apply to all supported non-civilian AI armies, regardless of alliance.", key = 4 },
        },
    },
    {
        default = 1,
        label = "CAIO:OPT Revenge batches per lost attack squad",
        help = "Baseline-sized revenge attack batches queued after a sampled full-cohort loss of a supported attack squad (no normal replacement batch). Each batch is randomly picked from ready attack platoons, preferring the destroyed squad's tier. Only used when CAIO Difficulty is Custom; presets override it (Easy 0, Medium 1, Hard 2, Ultrahard 3). Has no effect unless Extra attack batches after full loss is enabled for the army. Default: 0.",
        key = 'CoopAttackPressureRevenge',
        values = {
            { text = "0", help = "No revenge batches; a fully lost squad is only replaced normally.", key = 0 },
            { text = "1", key = 1 },
            { text = "2", key = 2 },
            { text = "3", key = 3 },
            { text = "4", key = 4 },
            { text = "5", key = 5 },
            { text = "6", key = 6 },
            { text = "7", key = 7 },
            { text = "8", key = 8 },
            { text = "9", key = 9 },
            { text = "10", help = "Ten revenge batches per fully lost squad, plus the normal replacement batch.", key = 10 },
        },
    },
    {
        default = 2,
        label = "CAIO:OPT Revive destroyed AI bases",
        help = "AI bases that were disabled by the scenario or razed (no factories left in the base area) are watched and revived after a delay: about 3 minutes when the army is at war with the players, 10 minutes of an empty base area when allied (an allied player's building appearing during the revival transfer cancels it). The first factory is rebuilt by a borrowed bonus engineer when the base has no engineers left. Intact bases the scenario switched off are left alone.",
        key = 'CoopBaseReclaim',
        values = {
            { text = "Disabled", help = "No base revival.", key = 1 },
            { text = "Enabled", help = "Revive disabled/razed AI bases per the rules above.", key = 2 },
        },
    },
    {
        default = 1,
        label = "CAIO:OPT Campaign AI cheats",
        help = "Enable, or disable Campaign AI cheats, they are applied to all AI armies, including allied ones.",
        key = 'CampaignAICheat',
        values = {
            {
                text = "Disabled",
                help = "Campaign AIs will not receive any cheat modifiers.",
                key = 1,
            },
            {
                text = "Enabled",
                help = "Campaign AIs will receive cheat modifiers.",
                key = 2,
            },
        },
    },
    {
        default = 1,
        label = "CAIO:OPT Campaign AI T3 Nuke Launchers",
        help = "Enable, or disable Campaign AI T3 Nuke Launchers. This could mess with maps that use scripted methods of controlling nuke launchers.",
        key = 'CampaignAINukes',
        values = {
            {
                text = "Disabled",
                help = "Campaign AIs won't do anything new with T3 Nuke Launchers.",
                key = 1,
            },
            {
                text = "Enabled",
                help = "Campaign AIs will use T3 Nuke Launchers automatically, might mess up maps that use scripted methods of controlling nuke launchers.",
                key = 2,
            },
        },
    },
    {
        default = 1,
        label = "CAIO:OPT Campaign AI Economy Cheat Rates",
        help = "Set the Economy cheat multiplier for the Campaign AIs, only relevant if the cheats are enabled. 1.0 rate is no change.",
        key = 'CampaignCheatMult',
        value_text = "%s",
        value_help = "Cheat multiplier of %s",
        values = {
            '1.0', '1.25', '1.5', '1.75', '2.0', '2.25', '2.5', '2.75', '3.0', '3.25', '3.5', '3.75', '4.0', '4.5', '5.0', '5.5', '6.0', '6.5', '7.0', '7.5', '8.0',
        },
    },
    {
        default = 1,
        label = "CAIO:OPT Campaign AI Build Power Cheat Rates",
        help = "Set the Build Power cheat multiplier for the Campaign AIs, only relevant if the cheats are enabled. 1.0 rate is no change.",
        key = 'CampaignBuildMult',
        value_text = "%s",
        value_help = "Cheat multiplier of %s",
        values = {
            '1.0', '1.25', '1.5', '1.75', '2.0', '2.25', '2.5', '2.75', '3.0', '3.25', '3.5', '3.75', '4.0', '4.5', '5.0', '5.5', '6.0', '6.5', '7.0', '7.5', '8.0',
        },
    },
    {
        default = 1,
        label = "CAIO:OPT Campaign AI Construction Delay",
        help = "Set the delay for AI Engineering units when to build another structure once it\\'s current structure has been finished.",
        key = 'EngineerBuildDelay',
        value_text = "%s",
        value_help = "Build delay of %s",
        values = {
            '5', '10', '15', '20', '25', '30', '35', '40', '45', '50', '55', '60', '65', '70', '75', '80', '85', '90', '95', '100',
        },
    },

    -- ==================================================================
    -- CAIO:LOG - log output
    -- ==================================================================
    {
        default = 2,
        label = "CAIO:LOG Game event log level",
        help = "Controls the size of the mod's game log output. Compact is enabled by default and keeps the bounded operational events (upgrades, factory upgrades, bonus loans, staff changes, warnings). Full adds every diagnostic stream and the periodic counter samples; enable Full when troubleshooting. Diagnostic traces are controlled separately by CAIO:DEBUG Trace mode below and also write at Compact (never when this level is Disabled).",
        key = 'CAIOLogLevel',
        values = {
            {
                text = "Disabled",
                help = "The mod writes nothing to the game log.",
                key = 1,
            },
            {
                text = "Compact (default)",
                help = "Bounded operational events and warnings only. Keeps logs small.",
                key = 2,
            },
            {
                text = "Full",
                help = "Everything: operational events, counter samples and any enabled CAIO:DEBUG streams. For troubleshooting.",
                key = 3,
            },
        },
    },

    -- ==================================================================
    -- CAIO:DEBUG - diagnostic traces (troubleshooting only)
    -- ==================================================================
    {
        default = 1,
        label = "CAIO:DEBUG Trace mode",
        help = "One switch for all diagnostic traces (replaces the former per-subsystem toggles). Disabled: no traces. Sampling: the bounded, report-friendly set only - production trace (orders, quotas and factory state per base, hard line budget) and the rotating engineer census; works at Compact log level. Full: Sampling plus the deep diagnostics - AI diagnostics snapshots and order dumps, engineer attack trace, assist decisions, attack lifecycle, per-aircraft air trace and transport snapshots; raise-proofed and budgeted, but the log gets large. All traces are silent when CAIO:LOG Game event log level is Disabled. Default: Disabled.",
        key = 'CAIOTraceMode',
        values = {
            { text = "Disabled", help = "No diagnostic traces.", key = 1 },
            { text = "Sampling", help = "Production trace + engineer census. Bounded; safe for bug-report logs.", key = 2 },
            { text = "Full", help = "Every trace, including per-aircraft air trace and order dumps. Large log.", key = 3 },
        },
    },
}


-- Collapse accidental key duplicates (first wins) and register at most
-- once per UI session. Collectors differ: the legacy lobby imports this
-- file once per installed mod copy (and may re-run its merge when the
-- lobby refreshes), the new lobby groups options per selected mod -
-- with several copies of the mod in the mods folder every collector
-- then lists each CAIO option once per copy (the repeated Revenge
-- rows). Guard with independent stores; any of them answering "already
-- registered" makes this import contribute an empty list:
--   * our keys already present in a stock lobbyOptions list (the
--     legacy collector merges into that very table, so a previous
--     import/merge is visible there on later imports);
--   * a marker field on the stock lobbyOptions module - checked under
--     both path spellings, since clients import it as both
--     'lobbyOptions.lua' and 'lobbyoptions.lua' and a case-sensitive
--     import cache would otherwise keep two module tables;
--   * a plain global and a ScenarioInfo field as session fallbacks.
-- The first import in the VM always registers the full list.
local registeredOpts = {}
local seenKeys = {}
for _, option in ipairs(CAIOpts) do
    if not seenKeys[option.key] then
        seenKeys[option.key] = true
        table.insert(registeredOpts, option)
    end
end

local function stockLobbyOptions()
    local modules = {}
    for _, path in ipairs({ '/lua/ui/lobby/lobbyOptions.lua', '/lua/ui/lobby/lobbyoptions.lua' }) do
        local ok, module = pcall(function() return import(path) end)
        if ok and type(module) == 'table' then
            table.insert(modules, module)
        end
    end
    return modules
end

-- Fail-safe: the whole guard runs inside pcall and AIOpts is assigned
-- a valid list no matter what. Any error while probing or marking
-- foreign tables (frozen module tables, odd metamethods, missing
-- ScenarioInfo) falls back to registering the full list - duplicates
-- are a cosmetic bug, a broken lobby options load is a black screen
-- (v59 regression: unguarded writes aborted this file before the
-- AIOpts assignment, and the legacy collector then died on nil).
AIOpts = registeredOpts
local function runGuard()
    if CampaignAIOverhaulOptsImported then return true end
    local okInfo, scenarioInfo = pcall(function() return ScenarioInfo end)
    if okInfo and type(scenarioInfo) == 'table' and scenarioInfo.CampaignAIOverhaulOptsImported then
        return true
    end
    local stockModules = stockLobbyOptions()
    for _, module in ipairs(stockModules) do
        if module.CampaignAIOverhaulOptsImported then
            return true
        end
        local stockOpts = module.AIOpts
        if type(stockOpts) == 'table' then
            for _, option in ipairs(stockOpts) do
                if type(option) == 'table' and seenKeys[option.key] then
                    return true
                end
            end
        end
    end
    -- Not registered yet: mark every store we can reach. Each write is
    -- independent - a frozen target must not stop the others.
    CampaignAIOverhaulOptsImported = true
    if okInfo and type(scenarioInfo) == 'table' then
        pcall(function() scenarioInfo.CampaignAIOverhaulOptsImported = true end)
    end
    for _, module in ipairs(stockModules) do
        pcall(function() module.CampaignAIOverhaulOptsImported = true end)
    end
    return false
end
local guardOk, alreadyImported = pcall(runGuard)
if guardOk and alreadyImported then
    AIOpts = {}
end
