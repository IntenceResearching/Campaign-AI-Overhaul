-- Campaign AI Overhaul lobby options.
-- Families:
--   CAIO Difficulty - master preset that overrides the CAIO:OPT behavior settings below.
--   CAIO:OPT        - options that drive the real gameplay systems.
--   CAIO:LOG        - options that control what is written to the game log.
--   CAIO:DEBUG      - debug subsystems (sampling/trace), for troubleshooting only.
--
-- NOTE: the `default` field is a 1-based INDEX into the `values` array (FA lobby
-- convention); runtime code always receives the selected entry's `key`.
AIOpts = {
    -- ==================================================================
    -- CAIO Difficulty (master preset)
    -- ==================================================================
    {
        default = 1,
        label = "CAIO Difficulty",
        help = "Master difficulty preset. Custom uses the CAIO:OPT settings exactly as configured. Easy, Medium, Hard and Ultrahard override the CAIO:OPT behavior settings (engineer staff, factory assist, structure/factory auto-upgrade) regardless of those values. Hard and Ultrahard also enable aggressive extra attack batches for enemy AI armies; Ultrahard doubles that aggression.",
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
                help = "Engineer staff minimum 6, 3 bonus engineers per factory, all structures auto-upgrade. Enemy AI also sends one extra aggressive attack batch after a fully lost attack.",
                key = 4,
            },
            {
                text = "Ultrahard",
                help = "Engineer staff minimum 6, 8 bonus engineers per factory, all structures auto-upgrade. Enemy AI also sends two extra aggressive attack batches after a fully lost attack (double aggression).",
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
        label = "CAIO:OPT Revenge platoons after loss",
        help = "After a confirmed full loss of a supported AI attack platoon, the AI sends revenge platoons (attack-move, wide front) at the player. Side scope here is used only when CAIO Difficulty is Custom; Hard and Ultrahard force enemy-AI revenge on.",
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
        label = "CAIO:OPT Revenge platoons per loss",
        help = "Limit of revenge platoons sent per destroyed platoon. By difficulty uses the CAIO Difficulty preset; Custom uses the value chosen here. Global cap: 100 per AI army.",
        key = 'CoopRevengeCount',
        values = {
            { text = "By difficulty", help = "Use the limit of the CAIO Difficulty preset (Easy 0, Medium 1, Hard 2, Ultrahard 3). Custom: no revenge.", key = 1 },
            { text = "0", help = "Up to 0 revenge platoons per destroyed platoon.", key = 2 },
            { text = "1", help = "Up to 1 revenge platoon per destroyed platoon.", key = 3 },
            { text = "2", help = "Up to 2 revenge platoons per destroyed platoon.", key = 4 },
            { text = "3", help = "Up to 3 revenge platoons per destroyed platoon.", key = 5 },
            { text = "4", help = "Up to 4 revenge platoons per destroyed platoon.", key = 6 },
            { text = "5", help = "Up to 5 revenge platoons per destroyed platoon.", key = 7 },
            { text = "6", help = "Up to 6 revenge platoons per destroyed platoon.", key = 8 },
            { text = "7", help = "Up to 7 revenge platoons per destroyed platoon.", key = 9 },
            { text = "8", help = "Up to 8 revenge platoons per destroyed platoon.", key = 10 },
            { text = "9", help = "Up to 9 revenge platoons per destroyed platoon.", key = 11 },
            { text = "10", help = "Up to 10 revenge platoons per destroyed platoon.", key = 12 },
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
