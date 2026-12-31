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


-- ==================================================================
-- Register into the lobby's own option list, once per key (v61; v63:
-- also removes rows duplicated earlier in this UI session)
-- ==================================================================
-- Why the shape changed. v54-v60 tried to decide whether "somebody
-- already registered" our options and returned either the full list or
-- an empty list. That decision needs state shared between imports: a
-- global, a marker on the stock lobbyOptions module, a ScenarioInfo
-- field. On the affected client the collectors re-import this file
-- and/or append the returned list to the stock list without that state
-- being common, so each import can add another set of rows. The
-- screenshots show the last-added option,
-- 'CAIO:OPT Revenge batches per lost attack squad', repeated 4-7 times
-- with empty values (evidence/lobby-duplicate-revenge-1.png and -2.png).
--
-- Registration is now idempotent by data, not by session state: do what
-- the collectors themselves do - normalize and insert our options into
-- the stock AIOpts list(s), skipping any key already there - and return
-- an empty list. Consequences for each known collector:
--   * legacy ImportModAIOptions reads our empty list and merges nothing;
--     its own AIOpts is the stock list we just filled;
--   * RefreshOptionDisplayData re-imports the stock list by either path
--     spelling, so it sees our options once on every refresh;
--   * the new custom lobby's GetLobbyOptions reads the same stock list
--     (AppendUniqueByKey dedups it), while LoadModOptions gets {}.
-- Re-imports, refreshes and leftover mod copies therefore cannot add
-- duplicate rows, even if the collector itself does not dedup by key.
-- v63 addition: dedupeStockOpts() also removes duplicate rows that are
-- already in the stock list (v61 only skipped adding new ones, so rows
-- from earlier passes in the same UI session were still rendered).
--
-- v64: the normalizer no longer ignores non-string keys. v63 compared
-- only `type(option.key) == 'string'`, so a stock list polluted with
-- repeated numeric-key rows passed noDuplicateKeys() and the dialog kept
-- drawing them. Identity is now any non-nil key (type-prefixed so the
-- string key '1' and the number 1 stay distinct), and a keyless row whose
-- label is one of ours is treated as a stray copy of that option: the
-- collectors dedup by key, so such a row can never be matched and only
-- renders as a label-only duplicate. v64 also writes one bounded audit
-- line per import (duplicates removed / guard fallback) through LOG().
--
-- Fail-safe (v59 black-screen regression): AIOpts is assigned a full,
-- valid list before anything else, all probing/merging runs inside
-- pcall, and if no stock list can be reached or written we keep the full
-- list instead of breaking the options load.
local registeredOpts = {}
local seenKeys = {}
for _, option in ipairs(CAIOpts) do
    if not seenKeys[option.key] then
        seenKeys[option.key] = true
        table.insert(registeredOpts, option)
    end
end
AIOpts = registeredOpts

-- Length of our own list, counted without table.getn (removed in the
-- Lua versions above 5.1 that the static test VMs use).
local registeredCount = 0
for _ in ipairs(registeredOpts) do
    registeredCount = registeredCount + 1
end

-- Both path spellings: clients import the stock module as
-- 'lobbyOptions.lua' and 'lobbyoptions.lua'; with a case-sensitive
-- import cache these can be two different module tables/lists.
local function stockLobbyOptions()
    local modules = {}
    local seen = {}
    for _, path in ipairs({ '/lua/ui/lobby/lobbyOptions.lua', '/lua/ui/lobby/lobbyoptions.lua' }) do
        local ok, module = pcall(function() return import(path) end)
        -- Both spellings usually resolve to the same cached module; keep
        -- each table once so a merge is never mistaken for a previous
        -- registration (and a frozen module is never probed twice).
        if ok and type(module) == 'table' and not seen[module] then
            seen[module] = true
            table.insert(modules, module)
        end
    end
    return modules
end

local function hasKey(stockOpts, key)
    for _, option in ipairs(stockOpts) do
        if type(option) == 'table' and option.key == key then
            return true
        end
    end
    return false
end

local function allKeysPresent(stockOpts)
    for _, option in ipairs(registeredOpts) do
        if not hasKey(stockOpts, option.key) then
            return false
        end
    end
    return true
end

-- v63: v61 only avoided ADDING a key that was already in the stock list.
-- Rows inserted earlier in the same UI session (old mod copies, repeated
-- refreshes, a collector without key dedup) stayed there: hasKey() found
-- the first copy, allKeysPresent() passed, we returned {} and the dialog
-- kept rendering 4-7 identical Revenge rows. Normalize the list itself:
-- remove every later entry with a key already seen, first entry wins.
-- Iterate backwards so table.remove cannot shift an unvisited index.
--
-- v64: identity is any non-nil key, not only a string one. The type prefix
-- keeps the string key '1' and the numeric key 1 apart.

-- Labels of our own options. A stock row with one of these labels but no
-- key cannot be matched by any collector's key dedup, so it survives as a
-- stray label-only duplicate; it is removed as a duplicate of our option.
local registeredLabels = {}
for _, option in ipairs(registeredOpts) do
    if type(option) == 'table' and type(option.label) == 'string' then
        registeredLabels[option.label] = true
    end
end

local function optionIdentity(option)
    if type(option) ~= 'table' then return nil end
    if option.key == nil then return nil end
    return type(option.key) .. ':' .. tostring(option.key)
end

-- Canonical definition per identity, for the rows this mod owns. The
-- stock collector imports LobbyOptions.lua from EVERY mod on disk (in
-- map order, selected or not), so a foreign row can sit in the stock
-- list under one of our keys before this file ever runs. Such a row may
-- lack `values` entirely, carry textless entries or a default the
-- dialog cannot resolve; it renders as a blank row whose combo opens
-- on nothing (the single black strip on the owner screenshot). v63/v64
-- dedupe kept the first row per key blind and deleted the good copy as
-- a "duplicate" - the repair below is the fix.
local canonicalByIdentity = {}
for _, option in ipairs(registeredOpts) do
    local identity = optionIdentity(option)
    if identity ~= nil then
        canonicalByIdentity[identity] = option
    end
end

-- Identity per canonical label, for the label pass in dedupeStockOpts:
-- a row that carries our label under a foreign key is not ours by key,
-- but if it also cannot render it is a blank duplicate in the dialog.
local canonicalIdentityByLabel = {}
for _, option in ipairs(registeredOpts) do
    if type(option) == 'table' and type(option.label) == 'string' then
        canonicalIdentityByLabel[option.label] = optionIdentity(option)
    end
end

local function valuesCount(values)
    if type(values) ~= 'table' then return 0 end
    local count = 0
    for _ in ipairs(values) do count = count + 1 end
    return count
end

-- Shape check only: a row the legacy dialog can actually render.
-- `values` present and non-empty, every entry usable (text from the
-- entry or the option-level value_text, plus a key for the table form),
-- and a numeric default index inside the list (SetDefaults indexes
-- values[default] directly and errors on a missing/out-of-range one).
local function rowValuesUsable(option)
    if type(option) ~= 'table' then return false end
    local values = option.values
    local count = valuesCount(values)
    if count == 0 then return false end
    local fallbackText = type(option.value_text) == 'string'
        and option.value_text ~= ''
    for _, entry in ipairs(values) do
        local entryType = type(entry)
        if entryType == 'table' then
            if entry.key == nil then return false end
            if not fallbackText
                and (type(entry.text) ~= 'string' or entry.text == '') then
                return false
            end
        elseif entryType == 'string' or entryType == 'number' then
            if not fallbackText then return false end
        else
            return false
        end
    end
    local default = option.default
    if type(default) ~= 'number' or default < 1 or default > count then
        return false
    end
    return true
end

local function dedupeStockOpts(stockOpts)
    -- ipairs-based length: Lua 5.0/LuaPlus has table.getn, but the
    -- test harness VM (Lua 5.1) does not. Keep one code path for both.
    local n = 0
    for _ in ipairs(stockOpts) do n = n + 1 end
    -- First pass forward marks duplicate positions (first entry wins),
    -- second pass removes them backwards so no index shift is skipped.
    -- For our own keys an unusable first row (no values, textless
    -- entries, bad default) loses its slot to a later usable copy
    -- instead of deleting the good row as a "duplicate".
    local seen, remove, removeCount = {}, {}, 0
    local keptAt = {}
    local keylessOurs = 0
    local replacedInvalid = 0
    for i = 1, n do
        local option = stockOpts[i]
        local identity = optionIdentity(option)
        if identity ~= nil then
            if seen[identity] then
                local keptIndex = keptAt[identity]
                if canonicalByIdentity[identity] ~= nil
                    and keptIndex ~= nil
                    and not rowValuesUsable(stockOpts[keptIndex])
                    and rowValuesUsable(option) then
                    removeCount = removeCount + 1
                    remove[removeCount] = keptIndex
                    replacedInvalid = replacedInvalid + 1
                    keptAt[identity] = i
                else
                    removeCount = removeCount + 1
                    remove[removeCount] = i
                end
            else
                seen[identity] = true
                keptAt[identity] = i
            end
        elseif type(option) == 'table' and option.key == nil
            and registeredLabels[option.label] then
            keylessOurs = keylessOurs + 1
            removeCount = removeCount + 1
            remove[removeCount] = i
        end
    end
    -- Replacement can record an earlier index after later ones; sort so
    -- the backwards removal below visits every marked index exactly.
    table.sort(remove)
    for j = removeCount, 1, -1 do
        table.remove(stockOpts, remove[j])
    end
    -- Label pass: a row carrying one of our labels under a FOREIGN key
    -- escapes key dedupe completely. The v69 owner log shows the
    -- result: seven rendered Revenge rows, six of them blank
    -- (SetTextLine LOCF nil on textless values). Such a row can never
    -- be driven through our key; if it also cannot render
    -- (rowValuesUsable == false) it is pure dialog garbage and is
    -- removed. A usable foreign row stays untouched.
    local labelDupRemoved = 0
    local labelRemove = {}
    local labelRemoveCount = 0
    local afterCount = 0
    for _ in ipairs(stockOpts) do afterCount = afterCount + 1 end
    for i = 1, afterCount do
        local option = stockOpts[i]
        if type(option) == 'table' and type(option.label) == 'string' then
            local wantedIdentity = canonicalIdentityByLabel[option.label]
            if wantedIdentity ~= nil
                and optionIdentity(option) ~= wantedIdentity
                and not rowValuesUsable(option) then
                labelRemoveCount = labelRemoveCount + 1
                labelRemove[labelRemoveCount] = i
            end
        end
    end
    for j = labelRemoveCount, 1, -1 do
        table.remove(stockOpts, labelRemove[j])
        labelDupRemoved = labelDupRemoved + 1
    end
    -- Repair pass: a surviving row under one of our keys that the dialog
    -- cannot render gets the canonical values/default (and label/help
    -- when missing). Foreign rows with a usable shape stay untouched.
    local repaired = 0
    for _, option in ipairs(stockOpts) do
        local identity = optionIdentity(option)
        local canonical = identity ~= nil and canonicalByIdentity[identity] or nil
        if canonical ~= nil and not rowValuesUsable(option) then
            option.values = canonical.values
            option.default = canonical.default
            if type(option.label) ~= 'string' or option.label == '' then
                option.label = canonical.label
            end
            if type(option.help) ~= 'string' or option.help == '' then
                option.help = canonical.help
            end
            repaired = repaired + 1
        end
    end
    return removeCount, keylessOurs, replacedInvalid, repaired, labelDupRemoved
end

local function noDuplicateKeys(stockOpts)
    local seen = {}
    for _, option in ipairs(stockOpts) do
        local identity = optionIdentity(option)
        if identity ~= nil then
            if seen[identity] then return false end
            seen[identity] = true
        end
    end
    return true
end

-- One bounded line per import: the normalization counts, the read-back
-- result of the registration, or the fail-safe fallback. Nothing is
-- logged per row or per refresh, and every call is guarded so a missing
-- LOG (static test VMs) can never break the import.
local function auditLog(message)
    pcall(function()
        LOG('[CAIO_LOBBY] ' .. message)
    end)
end

-- Session markers are only a shortcut for VMs without a reachable stock
-- list; they are never the authority. Every write is independently
-- guarded - a frozen target must not stop the others (v59 regression).
local function markSession(stockModules)
    pcall(function()
        if type(_G) == 'table' then _G.CampaignAIOverhaulOptsImported = true end
    end)
    -- rawget on the globals table: a bare ScenarioInfo read raises on
    -- strict-global builds when it is absent (and the engine dumps a
    -- full thread trace for the swallowed error on every import); we
    -- only need the table when it happens to exist.
    pcall(function()
        local info = type(_G) == 'table' and rawget(_G, 'ScenarioInfo') or nil
        if type(info) == 'table' then
            info.CampaignAIOverhaulOptsImported = true
        end
    end)
    for _, module in ipairs(stockModules) do
        pcall(function() module.CampaignAIOverhaulOptsImported = true end)
    end
end

local function sessionAlreadyRegistered(stockModules)
    if type(_G) == 'table' and rawget(_G, 'CampaignAIOverhaulOptsImported') then
        return true
    end
    local info = type(_G) == 'table' and rawget(_G, 'ScenarioInfo') or nil
    if type(info) == 'table' and info.CampaignAIOverhaulOptsImported then
        return true
    end
    for _, module in ipairs(stockModules) do
        local ok, value = pcall(function() return rawget(module, 'CampaignAIOverhaulOptsImported') end)
        if ok and value then return true end
    end
    return false
end

-- Returns true only when returning an empty AIOpts is safe.
local function runGuard()
    local stockModules = stockLobbyOptions()
    local handled = false
    for _, module in ipairs(stockModules) do
        local okList, stockOpts = pcall(function() return module.AIOpts end)
        if okList and type(stockOpts) == 'table' then
            -- Clean up stale duplicate rows before deciding anything.
            -- Failure here (frozen/metamethod-driven list) is not fatal:
            -- the read-back checks below decide whether we can trust it.
            local dedupOk, dupRemoved, keylessRemoved, replacedInvalid, repairedCount, labelDupRemoved =
                pcall(dedupeStockOpts, stockOpts)
            if dedupOk and (dupRemoved > 0 or keylessRemoved > 0
                or (replacedInvalid or 0) > 0 or (repairedCount or 0) > 0
                or (labelDupRemoved or 0) > 0) then
                local msg = 'normalized stock list: dup_removed=' .. tostring(dupRemoved)
                    .. ', keyless_removed=' .. tostring(keylessRemoved)
                    .. ', invalid_first_replaced=' .. tostring(replacedInvalid or 0)
                    .. ', values_repaired=' .. tostring(repairedCount or 0)
                if (labelDupRemoved or 0) > 0 then
                    msg = msg .. ', label_dup_removed=' .. tostring(labelDupRemoved)
                end
                auditLog(msg)
            end
            local already = allKeysPresent(stockOpts)
            local merged = pcall(function()
                for _, option in ipairs(registeredOpts) do
                    if not hasKey(stockOpts, option.key) then
                        table.insert(stockOpts, option)
                    end
                end
            end)
            local marked = pcall(function() module.CampaignAIOverhaulOptsImported = true end)
            -- Prove the result by reading the list back, not by trusting
            -- pcall: a frozen or metamethod-driven list must not make us
            -- hide the only copy of the options we have. A list that
            -- still has duplicate keys is not evidence of a clean
            -- registration either.
            if (already or (merged and marked)) and allKeysPresent(stockOpts)
                and noDuplicateKeys(stockOpts) then
                handled = true
                auditLog('registered: caio_keys=' .. registeredCount .. '/' .. registeredCount)
            end
        end
    end
    if handled then
        markSession(stockModules)
        return true
    end
    -- No reachable/writable stock list: keep the v54-v60 register-once
    -- behaviour for this VM and return the full list on first import.
    if sessionAlreadyRegistered(stockModules) then
        auditLog('session already registered: returning empty list')
        return true
    end
    markSession(stockModules)
    auditLog('guard fallback: stock list unreachable, returning full list')
    return false
end
local guardOk, alreadyImported = pcall(runGuard)
if guardOk and alreadyImported then
    AIOpts = {}
end

-- Dialog-time re-clean: the collector executes every mod's
-- LobbyOptions chunk in AllMods map order, and a chunk that runs AFTER
-- ours can append rows to the shared stock list directly (the
-- collector's key dedup only covers rows it appends itself). The
-- one-shot normalization above cannot see rows added afterwards - the
-- v66 owner log (28349901) shows exactly that: clean 18/18
-- registration, seven blank Revenge rows in the dialog anyway. The
-- layer-B UI hooks cannot help here (they do not mount for a game
-- mod), but this chunk always executes in the lobby UI VM, so install
-- the same normalization on the map-select dialog's render entry:
-- every RefreshOptions redraw first re-normalizes the stock lists
-- (dedupe + repair), whatever appended the rows. Fully guarded: a
-- missing/frozen mapselect module leaves the dialog untouched.
local function installMapselectCleaner()
    local okImport, mapselect = pcall(function()
        return import('/lua/ui/dialogs/mapselect.lua')
    end)
    if not okImport or type(mapselect) ~= 'table' then
        auditLog('mapselect cleaner NOT installed: import failed: ' .. tostring(mapselect))
        return false
    end
    if rawget(mapselect, 'CAIODedupeInstalled') then return true end
    local stockRefreshOptions = rawget(mapselect, 'RefreshOptions')
    if type(stockRefreshOptions) ~= 'function' then
        auditLog('mapselect cleaner NOT installed: RefreshOptions missing')
        return false
    end
    local diagnosticDone = false
    local dedupeErrorLogged = false
    local function cleanStockLists()
        for _, module in ipairs(stockLobbyOptions()) do
            local okList, stockOpts = pcall(function() return module.AIOpts end)
            if okList and type(stockOpts) == 'table' then
                if not diagnosticDone then
                    -- One bounded snapshot of what the dialog is about
                    -- to draw: total rows and the keys (foreign ones
                    -- included) under our Revenge label. This is what
                    -- identifies a polluter that appends textless
                    -- copies under made-up keys after we registered.
                    diagnosticDone = true
                    local rowCount = 0
                    local labelKeyCount = 0
                    local labelKeys = {}
                    for _, option in ipairs(stockOpts) do
                        rowCount = rowCount + 1
                        if type(option) == 'table'
                            and option.label == 'CAIO:OPT Revenge batches per lost attack squad'
                            and labelKeyCount < 8 then
                            labelKeyCount = labelKeyCount + 1
                            labelKeys[labelKeyCount] = tostring(option.key)
                        end
                    end
                    auditLog('dialog-time first pass: rows=' .. tostring(rowCount)
                        .. ', revenge_label_keys=' .. table.concat(labelKeys, ','))
                end
                local okDedup, dupRemoved, keylessRemoved, replacedInvalid, repairedCount, labelDupRemoved =
                    pcall(dedupeStockOpts, stockOpts)
                if not okDedup and not dedupeErrorLogged then
                    dedupeErrorLogged = true
                    auditLog('dialog-time dedupe error: ' .. tostring(dupRemoved))
                end
                if okDedup and (dupRemoved > 0 or keylessRemoved > 0
                    or (replacedInvalid or 0) > 0 or (repairedCount or 0) > 0
                    or (labelDupRemoved or 0) > 0) then
                    local msg = 'dialog-time normalized stock list: dup_removed='
                        .. tostring(dupRemoved)
                        .. ', keyless_removed=' .. tostring(keylessRemoved)
                        .. ', invalid_first_replaced=' .. tostring(replacedInvalid or 0)
                        .. ', values_repaired=' .. tostring(repairedCount or 0)
                    if (labelDupRemoved or 0) > 0 then
                        msg = msg .. ', label_dup_removed=' .. tostring(labelDupRemoved)
                    end
                    auditLog(msg)
                end
            end
        end
    end
    -- Lua 5.0 has no bare `...` expression: forwarding as
    -- stockRefreshOptions(...) is a PARSE error there and kills the
    -- whole chunk before any guard runs (v67/v68 lobby black screen -
    -- the stock collector then dies iterating our nil AIOpts). Stock
    -- RefreshOptions(skipRefresh) takes exactly one parameter, so
    -- forward it by name - no varargs involved.
    mapselect.RefreshOptions = function(skipRefresh)
        pcall(cleanStockLists)
        return stockRefreshOptions(skipRefresh)
    end
    mapselect.CAIODedupeInstalled = true
    auditLog('mapselect cleaner installed')
    return true
end
pcall(installMapselectCleaner)
