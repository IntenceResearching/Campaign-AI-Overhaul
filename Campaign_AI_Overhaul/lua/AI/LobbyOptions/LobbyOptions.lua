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
        help = "Controls the size of the mod's game log output. Compact is enabled by default and keeps the bounded operational events (upgrades, factory upgrades, bonus loans, staff changes, warnings). Full adds every diagnostic stream and the periodic counter samples; enable Full when troubleshooting. Debug subsystems below only write at Full.",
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
    -- CAIO:DEBUG - debug subsystems (troubleshooting only)
    -- ==================================================================
    {
        default = 1,
        label = "CAIO:DEBUG Engineering and platoon diagnostics",
        help = "Requires CAIO:LOG Full. Read-only diagnostic events and 30-second snapshots. Adds logging overhead. No cap or queue changes.",
        key = 'CoopAIDiagnostics',
        values = {
            { text = "Disabled", help = "No extra engineering/platoon diagnostics.", key = 1 },
            { text = "Enabled", help = "Log SACU, gate and attack formation diagnostics.", key = 2 },
        },
    },
    {
        default = 1,
        label = "CAIO:DEBUG Engineer attack trace",
        help = "Requires CAIO:LOG Full and engineering/platoon diagnostics. Trace up to three engineer transport assaults per AI army for two minutes; samples position, attachment and optional command queue.",
        key = 'CoopEngineerAttackTrace',
        values = {
            { text = "Disabled", help = "No detailed engineer attack trace.", key = 1 },
            { text = "Enabled", help = "Sample engineer position, attachment and optional command queue.", key = 2 },
        },
    },
    {
        default = 1,
        label = "CAIO:DEBUG Assist decision diagnostics",
        help = "Requires CAIO:LOG Full and engineering/platoon diagnostics. Observe selected engineer branches and sampled assist orders. Read-only.",
        key = 'CoopAssistDiagnostics',
        values = {
            { text = "Disabled", help = "No detailed assist decision sampling.", key = 1 },
            { text = "Enabled", help = "Observe selected branches, slot rejections and issued guard/repair commands.", key = 2 },
        },
    },
    {
        default = 1,
        label = "CAIO:DEBUG Attack lifecycle trace",
        help = "Requires CAIO:LOG Full and engineering/platoon diagnostics. Samples up to four AM platoons per army; increases simulation and log overhead.",
        key = 'CoopAttackLifecycle',
        values = {
            { text = "Disabled", help = "No attack lifecycle sampling.", key = 1 },
            { text = "Enabled", help = "Observe sampled membership, deaths, locks, counters and PBM callbacks; events may be incomplete.", key = 2 },
        },
    },
    {
        default = 1,
        label = "CAIO:DEBUG Engineer census",
        help = "Requires CAIO:LOG Full and engineering/platoon diagnostics. Rotating read-only engineer snapshots every 30 seconds, up to 32 units per AI army per sample.",
        key = 'CoopEngineerCensus',
        values = {
            { text = "Disabled", help = "No engineer census snapshots.", key = 1 },
            { text = "Enabled", help = "Sample engineer positions, assignment, guard, idle and queue state.", key = 2 },
        },
    },
    {
        default = 1,
        label = "CAIO:DEBUG Production trace (works on Compact)",
        help = "Unlike the other traces, this one logs at Compact as well as Full, because that is the level most reports are sent with. Once per base every 20 seconds: engineer quota and counters, engineer builders with handle slots and build conditions, primary factories and their guards, bonus-assistant loans. Also logs every engineer order with its real batch size. Read-only, bounded to 320 lines per army.",
        key = 'CoopProductionTrace',
        values = {
            { text = "Disabled", help = "No production trace.", key = 1 },
            { text = "Enabled", help = "Log engineer quota, builders, factories and orders at Compact.", key = 2 },
        },
    },
    {
        default = 1,
        label = "CAIO:DEBUG Air unit trace",
        help = "Requires CAIO:LOG Full and engineering/platoon diagnostics. Follows the individual aircraft that air PBM orders and formations produce: template, pool at order time, platoon membership, idle state, position, up to 40 orders and 40 samples per unit per army. Read-only, but adds logging overhead and a large log.",
        key = 'CoopAirUnitTrace',
        values = {
            { text = "Disabled", help = "No per-unit air trace.", key = 1 },
            { text = "Enabled", help = "Follow individual aircraft from order to dispatch.", key = 2 },
        },
    },
    {
        default = 1,
        label = "CAIO:DEBUG Transport diagnostics",
        help = "Requires CAIO:LOG Full. Log transport demand and PBM handle snapshots at most every 10 simulation seconds per evaluated base. No transport behavior changes.",
        key = 'CampaignTransportDebug',
        values = {
            { text = "Disabled", help = "No additional transport logging.", key = 1 },
            { text = "Enabled", help = "Diagnostic logging; may add simulation overhead.", key = 2 },
        },
    },
}


-- Collapse accidental key duplicates (first wins) and register at most
-- once per UI session. FAF imports this file once per installed mod
-- copy (the legacy lobby scans every mod folder regardless of whether
-- the mod is enabled; the new lobby imports the selected mods), and
-- collectors that merge without key-dedup would then list every CAIO
-- option once per copy. import() caches the lobbyOptions module env,
-- so a marker on it survives re-imports of this file from other copies
-- in the same UI VM; later copies contribute an empty list. The first
-- import in the VM always registers the full list.
local registeredOpts = {}
local seenKeys = {}
for _, option in ipairs(CAIOpts) do
    if not seenKeys[option.key] then
        seenKeys[option.key] = true
        table.insert(registeredOpts, option)
    end
end
local alreadyImported = false
pcall(function()
    local lobbyOptions = import('/lua/ui/lobby/lobbyOptions.lua')
    if lobbyOptions then
        if lobbyOptions.CampaignAIOverhaulOptsImported then
            alreadyImported = true
        else
            lobbyOptions.CampaignAIOverhaulOptsImported = true
        end
    end
end)
AIOpts = alreadyImported and {} or registeredOpts
