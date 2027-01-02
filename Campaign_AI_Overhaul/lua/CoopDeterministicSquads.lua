-- Deterministic category squads ("blueprint-less" platoon templates).
--
-- A small set of fixed attack squads per factory domain (Land/Air/Sea),
-- defined by unit categories instead of blueprint ids. At registration the
-- category is resolved to one concrete blueprint of the brain's faction by
-- a layered resolver (known-good preference, sanity/role-weapon/buildable
-- filters, trap blacklist, round-robin alternator between similar units),
-- so the template handed to PBM is a stock-shaped one. Squads are ordered through ordinary
-- PlatoonFormBuilder entries (brain:PBMAddPlatoon) whose BuildConditions
-- gate on a factory of the required tier/domain existing, and on the
-- rotation below.
--
-- Rotation per army+domain: variants are picked in listed order. For Land
-- and Air a size ladder caps the squad size (10 -> 16 -> 20 -> 24 -> reset);
-- fixed variant counts are truncated to the current cap, variants without a
-- fixed count use the cap itself (the Air hybrid splits it evenly). Sea
-- variants always use their fixed counts. Every third formation is, with
-- 50% probability, a uniformly random variant instead of the next in
-- rotation. The same variant is never picked more than three times in a
-- row. A variant whose categories resolve to no blueprint for this faction
-- (e.g. Aeon has no T2 land bot) is skipped in the rotation.
--
-- Formed squads follow the native scenario patrol on a deterministic
-- basis. The inventory is built from sim-side data only: Scenario.Chains
-- (engine-loaded map chains), the AttackManager master specs in
-- brain.AttackData.Platoons (the mission's PatrolChains / PatrolChain
-- data copied by ScenarioUtilities.LoadOSB), and the stock
-- DefaultOSBasePatrol lookup (brain+location, master, brain chains).
-- Names are filtered by domain/route tokens, deduplicated and sorted;
-- each army+domain then rotates through its own sorted pool with a
-- plain counter in ScenarioInfo (round-robin, no Random, no table.random,
-- no math.random). The chosen chain is set as PlatoonData.PatrolChain and
-- handed to the stock ScenarioPlatoonAI.PatrolThread ->
-- ScenarioFramework.PlatoonPatrolRoute (IssueFormPatrol, contact fight
-- on the way, endless patrol). Land/Air may also use a
-- <Brain>_<Location>_BasePatrolChain exactly like stock AM platoons;
-- Sea uses naval attack chains only, never a MAIN-base land route.
-- Missions without a usable chain fall back to the revenge-style attack:
-- AttackFormation plus an attack-move to the target picked by spec
-- priority (nearest enemy structure, else nearest enemy unit, else the
-- enemy commander). Squads are also registered with the revenge observer
-- under a real AttackManager master name of the same domain, so a full
-- loss of a deterministic squad queues revenge batches exactly like a
-- loss of a stock squad.

local LADDER = { 10, 16, 20, 24 }
local LADDER_DOMAINS = { Land = true, Air = true }
local MAX_REPEAT = 3

-- Category definitions: required tags (all) and excluded tags (none).
local CATS = {
    T2Tank = { all = { 'LAND', 'MOBILE', 'TECH2', 'TANK' }, none = {} },
    T2Bot = { all = { 'LAND', 'MOBILE', 'TECH2', 'BOT' }, none = {} },
    T2Flak = { all = { 'LAND', 'MOBILE', 'TECH2', 'ANTIAIR' }, none = { 'DIRECTFIRE' } },
    T2Missile = { all = { 'LAND', 'MOBILE', 'TECH2', 'INDIRECTFIRE' }, none = { 'BOT' } },
    T2Fighter = { all = { 'AIR', 'MOBILE', 'TECH2', 'ANTIAIR', 'HIGHALTAIR' }, none = {} },
    -- NOTE: real T2 gunships carry TRANSPORTATION (uea0203); transports are
    -- separated by the absence of GROUNDATTACK, never exclude TRANSPORTATION.
    T2Gunship = { all = { 'AIR', 'MOBILE', 'TECH2', 'GROUNDATTACK' }, none = { 'EXPERIMENTAL' } },
    T2Bomber = { all = { 'AIR', 'MOBILE', 'TECH2', 'BOMBER', 'ANTINAVY' }, none = {} },
    T3Fighter = { all = { 'AIR', 'MOBILE', 'TECH3', 'ASF' }, none = {} },
    T3Bomber = { all = { 'AIR', 'MOBILE', 'TECH3', 'BOMBER' }, none = {} },
    T3Gunship = { all = { 'AIR', 'MOBILE', 'TECH3', 'GROUNDATTACK' }, none = { 'EXPERIMENTAL' } },
    Frigate = { all = { 'NAVAL', 'MOBILE', 'FRIGATE' }, none = {} },
    Submarine = { all = { 'NAVAL', 'MOBILE', 'SUBMERSIBLE' },
        none = { 'EXPERIMENTAL', 'DESTROYER', 'FRIGATE', 'CRUISER', 'BATTLESHIP', 'CARRIER', 'NUKESUB' } },
    Destroyer = { all = { 'NAVAL', 'MOBILE', 'TECH2', 'DESTROYER' }, none = {} },
    Cruiser = { all = { 'NAVAL', 'MOBILE', 'TECH2', 'CRUISER' }, none = {} },
    Battleship = { all = { 'NAVAL', 'MOBILE', 'TECH3', 'BATTLESHIP' }, none = {} },
    -- Reserved protocol categories (coop-ai-audit/TAG-PROTOCOL.md): validated
    -- against FAF unit blueprints, no variants use them yet.
    T1Tank = { all = { 'LAND', 'MOBILE', 'TECH1', 'TANK' }, none = {} },
    T3Tank = { all = { 'LAND', 'MOBILE', 'TECH3', 'TANK' }, none = {} },
    T1Bot = { all = { 'LAND', 'MOBILE', 'TECH1', 'BOT' }, none = {} },
    T3Bot = { all = { 'LAND', 'MOBILE', 'TECH3', 'BOT' }, none = {} },
    T1Flak = { all = { 'LAND', 'MOBILE', 'TECH1', 'ANTIAIR' }, none = {} },
    T3Flak = { all = { 'LAND', 'MOBILE', 'TECH3', 'ANTIAIR' }, none = {} },
    T1Artillery = { all = { 'LAND', 'MOBILE', 'TECH1', 'ARTILLERY' }, none = {} },
    T3Artillery = { all = { 'LAND', 'MOBILE', 'TECH3', 'ARTILLERY' }, none = {} },
    MobileShield = { all = { 'LAND', 'MOBILE', 'SHIELD' }, none = {} },
    MobileStealth = { all = { 'LAND', 'MOBILE', 'STEALTHFIELD' }, none = {} },
    T1Fighter = { all = { 'AIR', 'MOBILE', 'TECH1', 'ANTIAIR', 'HIGHALTAIR' }, none = {} },
    T1Bomber = { all = { 'AIR', 'MOBILE', 'TECH1', 'BOMBER' }, none = { 'ANTINAVY' } },
    T1Gunship = { all = { 'AIR', 'MOBILE', 'TECH1', 'GROUNDATTACK' }, none = {} },
    T3TorpedoBomber = { all = { 'AIR', 'MOBILE', 'TECH3', 'BOMBER', 'ANTINAVY' }, none = {} },
    T2Transport = { all = { 'AIR', 'TRANSPORTATION', 'TECH2' }, none = { 'GROUNDATTACK' } },
    T1Transport = { all = { 'AIR', 'TRANSPORTATION', 'TECH1' }, none = { 'GROUNDATTACK' } },
    T2SubHunter = { all = { 'NAVAL', 'MOBILE', 'T2SUBMARINE' }, none = {} },
    T3SubHunter = { all = { 'NAVAL', 'MOBILE', 'SUBMERSIBLE', 'TECH3' }, none = { 'NUKESUB' } },
    NukeSub = { all = { 'NAVAL', 'MOBILE', 'NUKESUB' }, none = {} },
    Carrier = { all = { 'NAVAL', 'MOBILE', 'CARRIER' }, none = { 'EXPERIMENTAL' } },
    MissileShip = { all = { 'NAVAL', 'MOBILE', 'TECH3', 'BATTLESHIP', 'INDIRECTFIRE' }, none = {} },
    AmphibiousCombat = { all = { 'LAND', 'MOBILE', 'AMPHIBIOUS' }, none = { 'ENGINEER', 'COMMAND' } },
}

-- Known-good vanilla blueprints per category, verified against FAF unit
-- blueprints (coop-ai-audit/TAG-PROTOCOL.md). Resolver preference order:
-- known-good ids first (list order), then any other matching blueprint
-- by sorted id. Mod units with misleading tags therefore cannot
-- displace a known-good pick; they are only used when no known-good
-- blueprint is available and buildable for this brain.
local KNOWN_GOOD = {
    T2Tank = { 'ual0202', 'uel0202', 'uel0203', 'url0202', 'url0203', 'xal0203', 'xsl0203' },
    T2Bot = { 'del0204', 'drl0204', 'xrl0302', 'xsl0202' },
    T2Flak = { 'ual0205', 'uel0205', 'url0205', 'xsl0205' },
    T2Missile = { 'ual0111', 'uel0111', 'url0111', 'xsl0111' },
    T2Fighter = { 'dea0202', 'dra0202', 'xaa0202', 'xsa0202' },
    T2Gunship = { 'uaa0203', 'uea0203', 'ura0203', 'xsa0203' },
    T2Bomber = { 'uaa0204', 'uea0204', 'ura0204', 'xsa0204' },
    T3Fighter = { 'uaa0303', 'uea0303', 'ura0303', 'xsa0303' },
    T3Bomber = { 'uaa0304', 'uea0304', 'ura0304', 'xaa0306', 'xsa0304' },
    T3Gunship = { 'uea0305', 'xaa0305', 'xra0305' },
    Frigate = { 'uas0103', 'ues0103', 'urs0103', 'xss0103' },
    Submarine = { 'uas0203', 'ues0203', 'urs0203', 'xas0204', 'xrs0204', 'xss0203', 'uas0304', 'ues0304', 'urs0304', 'xsb3202', 'xss0201', 'xss0304' },
    Destroyer = { 'uas0201', 'ues0201', 'urs0201', 'xss0201' },
    Cruiser = { 'uas0202', 'ues0202', 'urs0202', 'xss0202' },
    Battleship = { 'uas0302', 'ues0302', 'urs0302', 'xas0306', 'xes0307', 'xss0302' },
    T1Tank = { 'ual0201', 'uel0201', 'xsl0201' },
    T3Tank = { 'dal0310', 'xsl0303' },
    T1Bot = { 'ual0106', 'uel0106', 'url0101', 'url0106', 'url0107', 'xsl0101', 'xsl0104' },
    T3Bot = { 'dalk003', 'drlk001', 'ual0303', 'uel0303', 'url0303', 'xal0305', 'xel0305', 'xrl0305', 'xsl0304', 'xsl0305' },
    T1Flak = { 'ual0104', 'uel0104', 'url0104', 'xsl0104' },
    T3Flak = { 'dalk003', 'delk002', 'drlk001', 'dslk004' },
    T1Artillery = { 'ual0103', 'uel0103', 'url0103', 'uxl0021', 'xsl0103' },
    T3Artillery = { 'ual0304', 'uel0304', 'url0304', 'xsl0304' },
    MobileShield = { 'ual0307', 'uel0307', 'uel0401', 'xsl0307' },
    MobileStealth = { 'url0306', 'url0402' },
    T1Fighter = { 'uaa0102', 'uea0102', 'ura0102', 'xsa0102' },
    T1Bomber = { 'uaa0103', 'uea0103', 'ura0103', 'xsa0103' },
    T1Gunship = { 'xra0105' },
    T3TorpedoBomber = { 'xaa0306' },
    T2Transport = { 'uaa0104', 'uea0104', 'ura0104', 'xsa0104' },
    T1Transport = { 'uaa0107', 'uea0107', 'ura0107', 'xsa0107' },
    T2SubHunter = { 'xas0204', 'xrs0204' },
    T3SubHunter = { 'xss0304' },
    NukeSub = { 'uas0304', 'ues0304', 'urs0304' },
    Carrier = { 'uas0303', 'urs0303', 'xss0303' },
    MissileShip = { 'xas0306' },
    AmphibiousCombat = { 'ual0401', 'uel0401', 'url0203', 'url0401', 'url0402', 'xel0305', 'xrl0305', 'xrl0403', 'xsl0303', 'xsl0401' },
}

local DOMAIN_CATEGORY = { Land = 'LAND', Air = 'AIR', Sea = 'NAVAL' }

-- Variant templates. Squad entry: { cat = <CATS key>, count = fixed count }
-- or { cat = <key>, share = fraction of the ladder cap } (counts sum to cap).
local VARIANTS = {
    Land = {
        { name = 't2_tanks', squads = { { cat = 'T2Tank', count = 8 } } },
        { name = 't2_bots', squads = { { cat = 'T2Bot', count = 8 } } },
        { name = 't2_flak', squads = { { cat = 'T2Flak', count = 8 } } },
        { name = 't2_missiles', squads = { { cat = 'T2Missile', count = 8 } } },
    },
    Air = {
        { name = 't2_fighters', squads = { { cat = 'T2Fighter', share = 1 } } },
        { name = 't2_gunships', squads = { { cat = 'T2Gunship', share = 1 } } },
        { name = 't2_bombers', squads = { { cat = 'T2Bomber', share = 1 } } },
        { name = 't2_hybrid', squads = { { cat = 'T2Fighter', share = 0.5 }, { cat = 'T2Gunship', share = 0.5 } } },
        { name = 't3_bombers', squads = { { cat = 'T3Bomber', count = 8 } } },
        { name = 't3_fighters', squads = { { cat = 'T3Fighter', count = 20 } } },
        { name = 't3_gunships', squads = { { cat = 'T3Gunship', count = 8 }, { cat = 'T2Gunship', count = 12 } } },
    },
    Sea = {
        { name = 'frigates', squads = { { cat = 'Frigate', count = 12 } } },
        { name = 'submarines', squads = { { cat = 'Submarine', count = 12 } } },
        { name = 'destroyers', squads = { { cat = 'Destroyer', count = 8 } } },
        { name = 'destroyers_cruisers', squads = { { cat = 'Destroyer', count = 4 }, { cat = 'Cruiser', count = 4 } } },
        { name = 'battleships_destroyers', squads = { { cat = 'Battleship', count = 2 }, { cat = 'Destroyer', count = 8 } } },
        { name = 'battleships_cruisers', squads = { { cat = 'Battleship', count = 2 }, { cat = 'Cruiser', count = 4 } } },
    },
}

local DOMAINS = { 'Land', 'Air', 'Sea' }

-- "LAND * MOBILE * TECH2 * TANK" style string for a category definition.
function CategoryExpr(catKey)
    local def = CATS[catKey]
    if not def then return nil end
    local parts = {}
    for _, tag in ipairs(def.all) do table.insert(parts, tag) end
    local expr = ''
    for i, part in ipairs(parts) do
        if i > 1 then expr = expr .. ' * ' end
        expr = expr .. part
    end
    for _, tag in ipairs(def.none) do
        expr = expr .. ' - ' .. tag
    end
    return expr
end

local function BpHasTag(bp, tag)
    if type(bp) ~= 'table' then return false end
    local hash = bp.CategoriesHash
    if type(hash) == 'table' and hash[tag] ~= nil then return hash[tag] == true end
    local cats = bp.Categories
    if type(cats) ~= 'table' then return false end
    for _, v in ipairs(cats) do
        if v == tag then return true end
    end
    return false
end

-- True when a blueprint (stub or real) carries every required tag of the
-- category definition and none of the excluded ones.
function BpMatches(bp, catKey)
    local def = CATS[catKey]
    if not def then return false end
    for _, tag in ipairs(def.all) do
        if not BpHasTag(bp, tag) then return false end
    end
    for _, tag in ipairs(def.none) do
        if BpHasTag(bp, tag) then return false end
    end
    return true
end

-- Cross-check of the unit's real weapon role against the squad class.
-- Strings verified against FAF unit blueprints (WeaponCategory values).
local ROLE_WEAPON = {
    T1Tank = { ['Direct Fire'] = true }, T2Tank = { ['Direct Fire'] = true }, T3Tank = { ['Direct Fire'] = true },
    T1Bot = { ['Direct Fire'] = true }, T2Bot = { ['Direct Fire'] = true }, T3Bot = { ['Direct Fire'] = true },
    T1Flak = { ['Anti Air'] = true }, T2Flak = { ['Anti Air'] = true }, T3Flak = { ['Anti Air'] = true },
    T2Missile = { ['Missile'] = true, ['Indirect Fire'] = true },
    T1Fighter = { ['Anti Air'] = true }, T2Fighter = { ['Anti Air'] = true }, T3Fighter = { ['Anti Air'] = true },
    T1Gunship = { ['Direct Fire'] = true }, T2Gunship = { ['Direct Fire'] = true }, T3Gunship = { ['Direct Fire'] = true },
}

-- Tags that mark a blueprint unfit for combat-squad ordering (mod traps,
-- props, experimental-only units, units that cannot form up, ...).
local TRAP_TAGS = { 'CIVILIAN', 'CIVILLIAN', 'DUMMYUNIT', 'DEBUG', 'UNSELECTABLE',
    'UNSPAWNABLE', 'EXPERIMENTAL', 'STRUCTURE', 'NOFORMATION', 'BUILTBYQUANTUMGATE', 'BOMB' }

local function BpWeaponOk(bp, catKey)
    local allowed = ROLE_WEAPON[catKey]
    if not allowed then return true end
    local weapons = bp.Weapon
    if type(weapons) ~= 'table' then return true end -- unknown shape: do not block
    if table.getn(weapons) == 0 then return false end
    for _, weapon in ipairs(weapons) do
        if type(weapon) == 'table' and allowed[weapon.WeaponCategory] then return true end
    end
    return false
end

local function BpSanityOk(bp)
    for _, tag in ipairs(TRAP_TAGS) do
        if BpHasTag(bp, tag) then return false end
    end
    if type(bp.Weapon) == 'table' and table.getn(bp.Weapon) == 0 then return false end
    return true
end

local function CatDomain(catKey)
    local def = CATS[catKey]
    if not def then return nil end
    for _, tag in ipairs(def.all) do
        if tag == 'LAND' then return 'Land' end
        if tag == 'AIR' then return 'Air' end
        if tag == 'NAVAL' then return 'Sea' end
    end
    return nil
end

-- Buildable by an existing factory of the domain? factoryTiers maps domain
-- to the highest factory tier the army currently owns (nil = unknown: pass).
-- A blueprint with no BUILTBY*FACTORY tag is not factory-buildable at all
-- (engineer/SCU/experimental-sub prints) and is rejected when tiers known.
local function BpBuildableOk(bp, catKey, factoryTiers)
    if not factoryTiers then return true end
    local domain = CatDomain(catKey)
    local maxTier = domain and factoryTiers[domain]
    if maxTier == nil then return true end
    local minTier = nil
    for n = 1, 3 do
        if BpHasTag(bp, 'BUILTBYTIER' .. n .. 'FACTORY')
            or BpHasTag(bp, 'TRANSPORTBUILTBYTIER' .. n .. 'FACTORY') then
            minTier = n
            break
        end
    end
    if minTier == nil then return false end
    return minTier <= maxTier
end

-- Highest TECHn among a variant's categories (the factory tier it needs).
function VariantFactoryTier(variant)
    local tier = 1
    for _, entry in ipairs(variant.squads or {}) do
        local def = CATS[entry.cat]
        if def then
            for _, tag in ipairs(def.all) do
                local _, _, n = string.find(tag, '^TECH([123])$')
                if n then
                    n = tonumber(n)
                    if n > tier then tier = n end
                end
            end
        end
    end
    return tier
end

function NewDomainState(domain)
    return {
        domain = domain,
        nextIndex = 1,
        ladderIndex = 1,
        formed = 0,
        lastVariant = nil,
        streak = 0,
        current = nil,
        builders = {},
    }
end

-- Pure plan for one variant at the state's current ladder step.
-- Fixed counts are truncated to the ladder cap in ladder domains; share
-- entries split the cap (rounding remainder goes to the last share entry).
function PlanForVariant(state, domain, variantIndex)
    local variants = VARIANTS[domain]
    local variant = variants and variants[variantIndex]
    if not variant then return nil end
    local cap = nil
    if LADDER_DOMAINS[domain] then cap = LADDER[state.ladderIndex] or LADDER[1] end
    local squads, shareTotal, shareCount = {}, 0, 0
    for _, entry in ipairs(variant.squads) do
        if entry.count ~= nil then
            local n = entry.count
            if cap and n > cap then n = cap end
            table.insert(squads, { cat = entry.cat, count = n })
        else
            shareTotal = shareTotal + (entry.share or 1)
            shareCount = shareCount + 1
        end
    end
    if shareCount > 0 then
        local budget = cap or LADDER[1]
        local assigned = 0
        local shareSeen = 0
        for pos, entry in ipairs(variant.squads) do
            if entry.count == nil then
                shareSeen = shareSeen + 1
                local n
                if shareSeen == shareCount then
                    n = budget - assigned
                else
                    n = math.floor(budget * (entry.share or 1) / shareTotal + 0.5)
                    assigned = assigned + n
                end
                table.insert(squads, pos, { cat = entry.cat, count = n })
            end
        end
    end
    local total = 0
    for _, squad in ipairs(squads) do total = total + squad.count end
    return {
        domain = domain,
        variant = variant.name,
        variantIndex = variantIndex,
        squads = squads,
        total = total,
        cap = cap,
        randomized = false,
    }
end

-- Choose the next variant: rotation order, except every third formation is
-- replaced by a uniformly random variant with 50% probability, and never
-- the same variant more than MAX_REPEAT times in a row.
-- rng: { unit = function -> [0,1), int = function(n) -> 1..n }.
function PickPlan(state, domain, rng)
    local variants = VARIANTS[domain]
    if not variants or table.getn(variants) == 0 then return nil end
    local n = table.getn(variants)
    local index = state.nextIndex
    local randomized = false
    if math.mod(state.formed + 1, 3) == 0 and rng and rng.unit and rng.unit() < 0.5 then
        index = rng.int(n)
        randomized = true
    end
    if variants[index].name == state.lastVariant and state.streak >= MAX_REPEAT then
        index = math.mod(index, n) + 1
        randomized = false
    end
    local plan = PlanForVariant(state, domain, index)
    plan.randomized = randomized
    return plan
end

-- Record a formation of the plan: advance rotation, ladder and streak.
function ConsumePlan(state, plan)
    if not plan then return end
    local variants = VARIANTS[plan.domain]
    local n = variants and table.getn(variants) or 0
    state.formed = state.formed + 1
    if plan.variant == state.lastVariant then
        state.streak = state.streak + 1
    else
        state.lastVariant = plan.variant
        state.streak = 1
    end
    if n > 0 then state.nextIndex = math.mod(plan.variantIndex, n) + 1 end
    if LADDER_DOMAINS[plan.domain] then
        state.ladderIndex = math.mod(state.ladderIndex, table.getn(LADDER)) + 1
    end
    if state.current == plan then state.current = nil end
end

-- Pick and memoize the current plan, resolving every squad category through
-- resolver(catKey) -> blueprint id or nil. Unresolvable variants are skipped
-- in cyclic order; returns nil when no variant resolves.
function EnsurePick(state, domain, rng, resolver)
    if state.current then return state.current end
    local variants = VARIANTS[domain]
    if not variants then return nil end
    local n = table.getn(variants)
    local first = PickPlan(state, domain, rng)
    if not first then return nil end
    local index = first.variantIndex
    for _ = 1, n do
        local plan = PlanForVariant(state, domain, index)
        plan.randomized = (index == first.variantIndex) and first.randomized or false
        local blueprints, ok = {}, true
        for pos, squad in ipairs(plan.squads) do
            local bpId = resolver and resolver(squad.cat) or nil
            if bpId == nil then ok = false; break end
            blueprints[pos] = bpId
        end
        if ok then
            plan.blueprints = blueprints
            state.current = plan
            return plan
        end
        index = math.mod(index, n) + 1
    end
    return nil
end

-- ---------------------------------------------------------------------------
-- Engine glue. Everything below is guarded; failures degrade to "no squad".

local function LogLine(army, msg)
    -- Strict module globals throw on absent names (PSG ENGINE-RULES E-3):
    -- resolve LOG through rawget instead of a plain read.
    local log = rawget(_G, 'LOG')
    if log then log('[COOP_DETERMINISTIC] army=' .. tostring(army) .. ' ' .. msg) end
end

local modLocation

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

local function FindModLocation()
    if modLocation then return modLocation end
    local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
    if selfMod then
        modLocation = selfMod.location
    end
    return modLocation
end


local FACTION_TAGS = { 'UEF', 'AEON', 'CYBRAN', 'SERAPHIM' }

local function BrainFactionTag(brain)
    local ok, index = pcall(function() return brain:GetFactionIndex() end)
    if ok and type(index) == 'number' then return FACTION_TAGS[index] end
    return nil
end

-- Deterministic blueprint for a category. Candidates must match the
-- category, pass the sanity and role-weapon checks, be buildable by an
-- existing factory tier (when tiers are supplied) and not be blacklisted.
-- Faction-tagged blueprints of another faction are excluded; untagged
-- blueprints are allowed but rank below tagged ones. Preference order:
-- known-good vanilla ids in KNOWN_GOOD list order, then the rest by id.
-- opts: { factoryTiers = {Land=n,Air=n,Sea=n}, blacklist = {bpId=true} }
function ResolveBlueprint(brain, catKey, opts)
    local blueprints = rawget(_G, '__blueprints')
    local units = blueprints and (blueprints.Unit or blueprints)
    if type(units) ~= 'table' then return nil end
    opts = opts or {}
    local faction = brain and BrainFactionTag(brain) or nil
    local knownRank = {}
    for rank, id in ipairs(KNOWN_GOOD[catKey] or {}) do knownRank[id] = rank end
    local candidates = {}
    for id, bp in pairs(units) do
        -- Registry aliases can be numeric; PBM requires a string blueprint ID.
        if type(id) == 'string' and id ~= '' and BpMatches(bp, catKey) and BpSanityOk(bp) and BpWeaponOk(bp, catKey)
            and not (opts.excludeTorpedo and BpHasTag(bp, 'ANTINAVY'))
            and BpBuildableOk(bp, catKey, opts.factoryTiers)
            and not (opts.blacklist and opts.blacklist[id]) then
            local factionRank = 1
            local accept = true
            if faction ~= nil and not BpHasTag(bp, faction) then
                local hasFaction = false
                for _, tag in ipairs({ 'UEF', 'AEON', 'CYBRAN', 'SERAPHIM' }) do
                    if BpHasTag(bp, tag) then hasFaction = true; break end
                end
                if hasFaction then accept = false else factionRank = 2 end
            end
            if accept then
                table.insert(candidates, { id = id, known = knownRank[id], factionRank = factionRank })
            end
        end
    end
    if table.getn(candidates) == 0 then return nil end
    table.sort(candidates, function(a, b)
        local aKnown, bKnown = a.known ~= nil, b.known ~= nil
        if aKnown ~= bKnown then return aKnown end
        if aKnown and a.known ~= b.known then return a.known < b.known end
        if a.factionRank ~= b.factionRank then return a.factionRank < b.factionRank end
        return a.id < b.id
    end)
    local chosen = candidates[1]
    if opts.altIndex ~= nil then
        chosen = candidates[math.mod(opts.altIndex, table.getn(candidates)) + 1]
    end
    return chosen.id
end

local function ArmyState(brain)
    if not ScenarioInfo then return nil end
    local ok, army = pcall(function() return brain:GetArmyIndex() end)
    if not ok or type(army) ~= 'number' then return nil end
    ScenarioInfo.CoopDeterministicSquads = ScenarioInfo.CoopDeterministicSquads or {}
    local perArmy = ScenarioInfo.CoopDeterministicSquads[army]
    if not perArmy then
        perArmy = { registered = false, domains = {}, formedTotal = 0, blacklist = {}, blacklistTime = {}, altCounters = {} }
        ScenarioInfo.CoopDeterministicSquads[army] = perArmy
    end
    return perArmy, army
end

local function DomainState(brain, domain)
    local perArmy = ArmyState(brain)
    if not perArmy then return nil end
    local state = perArmy.domains[domain]
    if not state then
        state = NewDomainState(domain)
        perArmy.domains[domain] = state
    end
    return state
end

-- Sim RNG: the engine Random() draws the same sequence on every peer
-- (synchronized sim stream); math.random is NOT synchronized in FAF
-- sim and using it for gameplay choices desyncs co-op games. It stays
-- only as a fallback where the engine global is absent (unit tests).
-- Resolved per call via _G (E-3/E-1).
local function SimRandomInt(n)
    local fn = rawget(_G, 'Random')
    local t = type(fn)
    if (t == 'function' or t == 'cfunction') and type(n) == 'number' and n >= 1 then
        return fn(1, n)
    end
    return math.random(n)
end

local engineRng = {
    unit = function() return SimRandomInt(1000000) / 1000000 end,
    int = function(n) return SimRandomInt(n) end,
}

local STALL_SECONDS = 240
local BLACKLIST_SECONDS = 900

local function SimNow()
    -- Native engine functions report type 'cfunction', not 'function'
    -- (PSG ENGINE-RULES E-1); accept both. GetGameTimeSeconds gives
    -- numeric sim seconds (E-33), unlike the formatted GetGameTime().
    local fn = GetGameTimeSeconds
    local t = type(fn)
    if t == 'function' or t == 'cfunction' then return fn() end
    return 0
end

-- Query the sim entity directly, as CoopBonusFactoryEngineers.FactoryTech does.
local function FactoryTierOfUnit(unit)
    if unit.Dead then return 0 end
    if EntityCategoryContains(categories.TECH3, unit) or EntityCategoryContains(categories.EXPERIMENTAL, unit) then return 3 end
    if EntityCategoryContains(categories.TECH2, unit) then return 2 end
    if EntityCategoryContains(categories.TECH1, unit) then return 1 end
    return nil
end

-- Highest factory tier the army owns in a domain (nil = unknown).
local function MaxFactoryTier(brain, domain)
    if type(categories) ~= 'table' or not categories.FACTORY then return nil end
    local domainCat = categories[DOMAIN_CATEGORY[domain] or 'LAND']
    if not domainCat then return nil end
    local ok, units = pcall(function() return brain:GetListOfUnits(categories.FACTORY * domainCat, false) end)
    if not ok or type(units) ~= 'table' then return nil end
    local best = 0
    local unreadable = false
    for _, unit in pairs(units) do
        local read, tier = pcall(FactoryTierOfUnit, unit)
        if not read or tier == nil then
            unreadable = true
        elseif tier > best then
            best = tier
        end
    end
    -- Zero is evidence of no live factory, not a failed tier read.
    if unreadable and best == 0 then return nil end
    return best
end

-- BuildCondition for PBM: import(file)[func](brain, domain, variantName).
-- True only for the rotation's current pick; also stamps the builder
-- template blueprint ids and squad counts from the current plan. A pick
-- that never forms (mislabeled or unbuildable blueprint trap) is
-- blacklisted after STALL_SECONDS once this army has proven it can form
-- deterministic squads, and the rotation moves to the next candidate.
-- Before the first success the pick is recycled after 2x STALL_SECONDS
-- without blacklisting (poverty is not proof of a trap). Blacklist
-- entries expire after BLACKLIST_SECONDS (E-12).
-- Successive picks of the same category also rotate through the ranked
-- candidate blueprints (alternator): unlisted similar units get their own
-- squads in turn instead of never being used, while incompatible units
-- (kamikaze BOMB carriers, surface hulls/nuke boats in the submarine
-- class) are excluded from the pool entirely.
-- Diagnostic cache only; never consulted by selection or RNG. Do not key on
-- the requested variant: PBM polls several builders for the same domain.
-- Same sim-side enemy census used by campaign build conditions. Only a
-- capability gate for CAO recipes, never an order to attack a hidden unit.
local function HasNavalTarget(brain)
    local ok, count = pcall(function()
        return brain:GetNumUnitsAroundPoint(categories.NAVAL, Vector(0, 0, 0), 100000, 'Enemy')
    end)
    return ok and type(count) == 'number' and count > 0
end

local lastReject = {}
function VariantSelected(brain, domain, variantName)
    local army, reason, detail
    local ok, result = pcall(function()
        local perArmy
        perArmy, army = ArmyState(brain)
        if not perArmy then reason = 'no_army_state'; return false end
        local state = DomainState(brain, domain)
        if not state then reason = 'no_domain_state'; return false end
        local now = SimNow()
        local navalTarget = nil
        local function NavalTargetAvailable()
            if navalTarget == nil then navalTarget = HasNavalTarget(brain) end
            return navalTarget
        end
        -- PBM is evaluating this builder for a new order. Do not cancel
        -- factories or touch the orders of already formed platoons.
        if state.current and state.current.variant == variantName
            and state.current.requiresNavalTarget and not NavalTargetAvailable() then
            state.current = nil
        end
        local tierCache = {}
        local variantTier = 1
        local domainTier = nil
        if state.current then
            -- Do not age the pick while the variant's factory tier does
            -- not exist at all (factories destroyed / not built yet):
            -- a missing factory is not a blueprint trap. Unknown tier
            -- (API failure) fails open to the plain stall rule. The
            -- tier is cached for the resolver closure below.
            for _, v in ipairs(VARIANTS[domain] or {}) do
                if v.name == variantName then variantTier = VariantFactoryTier(v); break end
            end
            domainTier = MaxFactoryTier(brain, domain)
            tierCache[domain] = domainTier or -1
            if state.current.pickTime == nil then state.current.pickTime = now end
            -- Before the first success the pick is still recycled (2x
            -- window, no blacklist): a trap blueprint the filters cannot
            -- see (scenario/lobby restriction) must not wedge the domain
            -- forever, but poverty must not poison good blueprints.
            -- PBM deep-copies the template at order time, so recycling
            -- cannot corrupt a platoon already building.
            local proven = (perArmy.formedTotal or 0) > 0
            local stallLimit = proven and STALL_SECONDS or (STALL_SECONDS * 2)
            if now - state.current.pickTime > stallLimit and (domainTier == nil or domainTier >= variantTier) then
                local names = {}
                for pos, squad in ipairs(state.current.squads) do
                    local bpId = state.current.blueprints and state.current.blueprints[pos]
                    if bpId then
                        table.insert(names, bpId)
                        if proven then
                            perArmy.blacklist = perArmy.blacklist or {}
                            perArmy.blacklist[squad.cat] = perArmy.blacklist[squad.cat] or {}
                            perArmy.blacklist[squad.cat][bpId] = true
                            perArmy.blacklistTime = perArmy.blacklistTime or {}
                            perArmy.blacklistTime[squad.cat] = perArmy.blacklistTime[squad.cat] or {}
                            perArmy.blacklistTime[squad.cat][bpId] = now
                        end
                    end
                end
                local _, army = ArmyState(brain)
                LogLine(army, (proven and 'stall_blacklist' or 'stall_repick') .. ' domain=' .. domain .. ' variant=' .. state.current.variant
                    .. ' bps=' .. table.concat(names, ','))
                state.current = nil
            end
        end
        -- Blacklist entries expire (PSG ENGINE-RULES E-12: a latch on a
        -- transient stall must not freeze the pick for the whole match).
        if perArmy.blacklistTime and now > 0 then
            for cat, byId in pairs(perArmy.blacklistTime) do
                for bpId, at in pairs(byId) do
                    if now - at > BLACKLIST_SECONDS then
                        byId[bpId] = nil
                        if perArmy.blacklist[cat] then perArmy.blacklist[cat][bpId] = nil end
                    end
                end
            end
        end
        local lastCat, lastTier
        local plan = EnsurePick(state, domain, engineRng, function(cat)
            -- Returning nil makes EnsurePick try the next variant now,
            -- not after a stall timeout. Keep registration unconditional.
            if cat == 'T2Bomber' and not NavalTargetAvailable() then return nil end
            local excludeTorpedo = cat == 'T3Bomber' and not NavalTargetAvailable()
            local catDomain = CatDomain(cat)
            if catDomain and tierCache[catDomain] == nil then
                tierCache[catDomain] = MaxFactoryTier(brain, catDomain) or -1
            end
            local tiers = nil
            if catDomain and tierCache[catDomain] ~= nil and tierCache[catDomain] >= 0 then
                tiers = { [catDomain] = tierCache[catDomain] }
            end
            perArmy.altCounters = perArmy.altCounters or {}
            local altIndex = perArmy.altCounters[cat] or 0
            perArmy.altCounters[cat] = altIndex + 1
            lastCat, lastTier = cat, tierCache[catDomain]
            return ResolveBlueprint(brain, cat, {
                factoryTiers = tiers,
                blacklist = perArmy.blacklist and perArmy.blacklist[cat] or nil,
                altIndex = altIndex,
                excludeTorpedo = excludeTorpedo,
            })
        end)
        if not plan then
            reason = 'no_plan'
            detail = 'last_category=' .. tostring(lastCat) .. ' max_factory_tier=' .. tostring(lastTier)
            return false
        end
        if plan.requiresNavalTarget == nil then
            plan.requiresNavalTarget = false
            for i, squad in ipairs(plan.squads) do
                if squad.cat == 'T2Bomber' then plan.requiresNavalTarget = true end
                if squad.cat == 'T3Bomber' then
                    local registry = rawget(_G, '__blueprints')
                    local units = registry and (registry.Unit or registry)
                    local bp = units and units[plan.blueprints[i]]
                    if bp and BpHasTag(bp, 'ANTINAVY') then plan.requiresNavalTarget = true end
                end
            end
        end
        if plan.variant ~= variantName then
            reason, detail = 'other_variant', 'selected=' .. tostring(plan.variant)
            return false
        end
        if plan.pickTime == nil then plan.pickTime = now end
        local builder = state.builders[variantName]
        if builder and type(builder.PlatoonTemplate) == 'table' then
            for i, squad in ipairs(plan.squads) do
                local row = builder.PlatoonTemplate[i + 2]
                if row then
                    row[1] = plan.blueprints and plan.blueprints[i] or row[1]
                    row[2] = squad.count
                    row[3] = squad.count
                end
            end
        end
        return true
    end)
    if not ok or reason then
        pcall(function()
            if not ok then reason, detail = 'lua_error', tostring(result) end
            local key = tostring(army) .. ':' .. tostring(domain)
            local signature = reason .. ' ' .. (detail or '')
            if lastReject[key] ~= signature then
                lastReject[key] = signature
                LogLine(army, 'selection_rejected domain=' .. tostring(domain)
                    .. ' requested=' .. tostring(variantName) .. ' reason=' .. signature)
            end
        end)
    end
    return ok and result == true
end



local function FindTargetPoint(platoon)
    local units = platoon:GetPlatoonUnits()
    if not units or table.getn(units) == 0 then return nil end
    local brain = platoon:GetBrain()
    local okO, origin = pcall(function() return units[1]:GetPosition() end)
    if not okO or type(origin) ~= 'table' then return nil end
    local army = brain:GetArmyIndex()
    local ok, around = pcall(function()
        return brain:GetUnitsAroundPoint(categories.ALLUNITS, origin, 100000)
    end)
    if not ok or type(around) ~= 'table' then return origin end
    local bestStructure, bestStructureD, bestUnit, bestUnitD, bestAcu, bestAcuD = nil, nil, nil, nil, nil, nil
    for _, unit in pairs(around) do
        -- Immediate pcall per unit (E-5): a unit dying mid-scan must skip
        -- itself, not abort the whole target search.
        pcall(function()
            local okE, v = pcall(function() return IsEnemy(army, unit:GetArmy()) end)
            if okE and v == true and not unit.Dead then
                local okP, pos = pcall(function() return unit:GetPosition() end)
                if okP and type(pos) == 'table' then
                    local dx, dz = pos[1] - origin[1], pos[3] - origin[3]
                    local d = dx * dx + dz * dz
                    if EntityCategoryContains(categories.COMMAND, unit) then
                        if not bestAcuD or d < bestAcuD then bestAcu, bestAcuD = unit, d end
                    elseif EntityCategoryContains(categories.STRUCTURE, unit) then
                        if not bestStructureD or d < bestStructureD then bestStructure, bestStructureD = unit, d end
                    elseif EntityCategoryContains(categories.MOBILE, unit) then
                        if not bestUnitD or d < bestUnitD then bestUnit, bestUnitD = unit, d end
                    end
                end
            end
        end)
    end
    local target = bestStructure or bestUnit or bestAcu
    if target then return target:GetPosition() end
    return origin
end

-- PlatoonAddFunctions hook: consume the rotation pick, stamp the formation,
-- and register the platoon with the revenge observer (avenged on loss).
function OnPlatoonFormed(platoon)
    pcall(function()
        local data = platoon.PlatoonData or {}
        local domain = data.DeterministicDomain
        local variant = data.DeterministicVariant
        local brain = platoon:GetBrain()
        if domain and variant then
            local state = DomainState(brain, domain)
            if state and state.current and state.current.variant == variant then
                local plan = state.current
                ConsumePlan(state, plan)
                local perArmy, army = ArmyState(brain)
                if perArmy then perArmy.formedTotal = (perArmy.formedTotal or 0) + 1 end
                LogLine(army, 'formed domain=' .. domain .. ' variant=' .. variant
                    .. ' units=' .. tostring(plan.total) .. ' cap=' .. tostring(plan.cap)
                    .. ' randomized=' .. tostring(plan.randomized == true))
            end
        end
        platoon:SetPlatoonFormationOverride('AttackFormation')
    end)
end

-- Scenario patrol chain for this platoon, mirroring the stock
-- ScenarioPlatoonAI.DefaultOSBasePatrol lookup order: brain+location,
-- then master (BuilderName with the stock 10-char prefix stripped via
-- sub(..., 11)), then brain alone. Returns the chain name or nil.
-- Scenario.Chains is engine-loaded map data, identical on every peer.
local function FindScenarioPatrolChain(brain, locationType, builderName)
    local scenario = rawget(_G, 'Scenario')
    local chains = scenario and scenario.Chains
    if type(chains) ~= 'table' then return nil end
    local okName, brainName = pcall(function() return brain.Name end)
    if not okName or type(brainName) ~= 'string' then brainName = nil end
    if brainName and locationType and chains[brainName .. '_' .. locationType .. '_BasePatrolChain'] then
        return brainName .. '_' .. locationType .. '_BasePatrolChain'
    end
    if type(builderName) == 'string' then
        local master = string.sub(builderName, 11)
        if chains[master .. '_BasePatrolChain'] then return master .. '_BasePatrolChain' end
    end
    if brainName and chains[brainName .. '_BasePatrolChain'] then
        return brainName .. '_BasePatrolChain'
    end
    return nil
end

-- Native patrol chain inventory. Everything here comes from the sim
-- state and is identical on every peer; there is no RNG, no UI state,
-- no unsynchronized math.random and no table.random. The native
-- ScenarioPlatoonAI.PatrolChainPickerThread picks one of a master's
-- PatrolChains with table.random (engine Random stream); we reuse the
-- very same candidate data but order it by name and rotate through it.
local CHAIN_DOMAIN_TOKENS = {
    Land = { 'land', 'basepatrolchain' },
    Air = { 'air', 'basepatrolchain' },
    Sea = { 'naval', 'sea' },
}
local CHAIN_ROUTE_TOKENS = { 'attack', 'assault', 'basepatrolchain' }
local CHAIN_EXCLUDE_TOKENS = { 'def', 'scout', 'return' }

-- Domain/route classification by name tokens. Case-insensitive plain
-- substring search (Lua 5.0: no string.match / patterns).
function ChainMatchesDomain(chainName, domain)
    if type(chainName) ~= 'string' then return false end
    local tokens = CHAIN_DOMAIN_TOKENS[domain]
    if not tokens then return false end
    local lower = string.lower(chainName)
    local hasDomain, hasRoute = false, false
    for _, token in ipairs(tokens) do
        if string.find(lower, token, 1, true) then hasDomain = true; break end
    end
    for _, token in ipairs(CHAIN_ROUTE_TOKENS) do
        if string.find(lower, token, 1, true) then hasRoute = true; break end
    end
    if not hasDomain or not hasRoute then return false end
    for _, token in ipairs(CHAIN_EXCLUDE_TOKENS) do
        if string.find(lower, token, 1, true) then return false end
    end
    return true
end

-- A chain is usable only when the engine actually loaded it and its
-- marker list is not explicitly empty: stock ChainToPositions raises on
-- an unknown name, and an empty route would patrol nowhere. An unknown
-- chain shape (no Markers field) passes, as in the unit-test stubs.
local function ChainUsable(chains, chainName)
    local chain = chains[chainName]
    if type(chain) ~= 'table' then return false end
    if type(chain.Markers) == 'table' and table.getn(chain.Markers) == 0 then return false end
    return true
end

-- Sorted, deduplicated list of native patrol chains for one domain.
-- Sources, in the order they are collected (the final order is by name):
-- 1. Scenario.Chains keys (engine-loaded map chains);
-- 2. AM master specs' PlatoonData.PatrolChains / PatrolChain
--    (brain.AttackData.Platoons, written by ScenarioUtilities.LoadOSB
--    from the mission OpAI data, e.g. PatrolChainPickerThread masters);
-- 3. the stock DefaultOSBasePatrol lookup (brain+location, master,
--    brain chains) via FindScenarioPatrolChain.
function PatrolChainCandidates(brain, domain, locationType, builderName)
    local scenario = rawget(_G, 'Scenario')
    local chains = scenario and scenario.Chains
    if type(chains) ~= 'table' then return {} end
    local found = {}
    local function add(name)
        if type(name) ~= 'string' or found[name] then return end
        if not ChainMatchesDomain(name, domain) then return end
        if not ChainUsable(chains, name) then return end
        found[name] = true
    end
    pcall(function()
        for name in pairs(chains) do add(name) end
    end)
    pcall(function()
        local platoons = brain.AttackData.Platoons
        if type(platoons) ~= 'table' then return end
        for _, spec in pairs(platoons) do
            if type(spec) == 'table' and (spec.PlatoonType == nil or spec.PlatoonType == domain) then
                local pdata = spec.PlatoonData
                if type(pdata) == 'table' then
                    if type(pdata.PatrolChains) == 'table' then
                        for _, name in pairs(pdata.PatrolChains) do add(name) end
                    end
                    add(pdata.PatrolChain)
                end
            end
        end
    end)
    add(FindScenarioPatrolChain(brain, locationType, builderName))
    local names = {}
    for name in pairs(found) do table.insert(names, name) end
    table.sort(names)
    return names
end

-- Round-robin cursor per army+domain, kept in the sim-side ScenarioInfo
-- store beside the other deterministic-squad counters. The cursor is
-- the 1-based index of the last chain handed out; the next pick is
-- math.mod(cursor, n) + 1. Recomputing the pool each call keeps the
-- rotation well defined even if a mission adds AM masters mid-game.
function PickPatrolChain(brain, domain, locationType, builderName)
    local names = PatrolChainCandidates(brain, domain, locationType, builderName)
    local n = table.getn(names)
    if n == 0 then return nil end
    local perArmy = ArmyState(brain)
    if not perArmy then return names[1] end
    perArmy.chainCursors = perArmy.chainCursors or {}
    local cursor = perArmy.chainCursors[domain] or 0
    return names[math.mod(cursor, n) + 1]
end

-- Advance only after the stock PatrolThread actually accepted the chain.
function AdvancePatrolChain(brain, domain, chainName, locationType, builderName)
    local perArmy = ArmyState(brain)
    if not perArmy or type(chainName) ~= 'string' then return end
    local names = PatrolChainCandidates(brain, domain, locationType, builderName)
    for index, name in ipairs(names) do
        if name == chainName then
            perArmy.chainCursors = perArmy.chainCursors or {}
            perArmy.chainCursors[domain] = index
            return
        end
    end
end

-- A route is an observed production task, not an entry in the map catalogue.
local function checkedPoints(chain)
    local rect = ScenarioInfo.MapData and ScenarioInfo.MapData.PlayableRect
    if not rect and ScenarioInfo.size then rect={0,0,ScenarioInfo.size[1],ScenarioInfo.size[2]} end
    if not rect then return nil,'missing_bounds' end
    local points = import('/lua/sim/scenarioutilities.lua').ChainToPositions(chain)
    if not points or table.getn(points)==0 then return nil,'empty_chain' end
    for _,p in ipairs(points) do
        if p[1]<rect[1] or p[1]>rect[3] or p[3]<rect[2] or p[3]>rect[4] then return nil,'outside_area' end
    end
    return points
end
local function readPoints(chain)
    local ok,points,reason=pcall(checkedPoints,chain)
    if not ok then return nil,'route_read_error',tostring(points) end
    return points,reason
end
-- Keep each observed handler/chain outcome separately. A later master or a
-- successful alternative must not erase the evidence for the rejected one.
local function candidateResult(brain,site,domain,b,spec,chain,reason,detail)
    local source=spec.PlatoonName or b.BuilderName
    local key=site..':'..domain..':'..source..':'..tostring(chain)
    b.CAOCandidateResults=b.CAOCandidateResults or {}
    local signature=reason and (reason..':'..tostring(detail))
    if b.CAOCandidateResults[key]==signature then return end
    b.CAOCandidateResults[key]=signature
    if reason then
        LogLine(brain:GetArmyIndex(),'route_candidate_rejected site='..site..' domain='..domain..' builder='..b.BuilderName
            ..' source='..source..' chain='..tostring(chain)..' reason='..reason..' detail='..tostring(detail))
    end
end
local function routeSpec(brain, site, domain, builder, spec, fn)
    local d=spec.PlatoonData
    if type(d)~='table' or type(fn)~='table' or type(fn[1])~='string' then return nil,'no_route_handler' end
    if d.UseTransports then return nil,'unsupported_transport' end
    local path=string.lower(fn[1])
    local stock=path=='/lua/scenarioplatoonai.lua'
    local list,mode
    if stock and fn[2]=='PatrolThread' then list={d.PatrolChain}; mode='patrol'
    elseif stock and fn[2]=='PatrolChainPickerThread' then list=d.PatrolChains; mode='patrol'
    elseif stock and fn[2]=='MoveToThread' then list={d.MoveChain}; mode='move_to'
    elseif path=='/maps/faf_coop_operation_blockade/faf_coop_operation_blockade_customfunctions.lua' and fn[2]=='MoveChainPickerThread' then
        list=d.MoveChains; mode='move_route'
    else return nil,'unsupported_handler',path..':'..tostring(fn[2]) end
    local reason,detail='missing_chain',nil
    for _,chain in ipairs(list or {}) do
        local points,why,err=readPoints(chain)
        candidateResult(brain,site,domain,builder,spec,chain,why,err)
        if not points then reason,detail=why,chain..' '..(err or '') end
        if points then
            brain.CAOTasks=brain.CAOTasks or {}; brain.CAOTasks[site]=brain.CAOTasks[site] or {}
            local prev=brain.CAOTasks[site][domain]
            if not prev or prev.chain~=chain or prev.phase~=ScenarioInfo.MissionNumber then
                LogLine(brain:GetArmyIndex(),'route_learned site='..site..' source='..(spec.PlatoonName or builder.BuilderName)..' domain='..domain..' mode='..mode..' chain='..chain)
            end
            brain.CAOTasks[site][domain]={site=site,domain=domain,chain=chain,mode=mode,
                source=spec.PlatoonName or builder.BuilderName,phase=ScenarioInfo.MissionNumber,tick=GetGameTick()}
            return true
        end
    end
    return nil,reason,detail
end
local function inspectSpec(brain,site,domain,b,spec,fn)
    local ok,reason,detail=routeSpec(brain,site,domain,b,spec,fn)
    candidateResult(brain,site,domain,b,spec,'(handler)',reason,detail)
    return ok,reason,detail
end
local function observe(brain,b,site,domain)
    if not site or b.LocationType~=site or not b.RequiresConstruction then return nil,'not_local_construction' end
    local template=b.PlatoonTemplate
    -- Do not borrow engineer, scout, transport or other support jobs.
    for i=3,table.getn(template) do
        local bp=__blueprints[template[i][1]]
        if not bp and __blueprints.Unit then bp=__blueprints.Unit[template[i][1]] end
        if not bp then return nil,'missing_blueprint',tostring(template[i][1]) end
        for _,tag in ipairs(bp.Categories or {}) do
            if tag=='ENGINEER' or tag=='SCOUT' or tag=='TRANSPORTFOCUS' then return nil,'support_unit' end
        end
    end
    local learned,reason,detail=inspectSpec(brain,site,domain,b,b,b.PlatoonAIFunction)
    if learned then return true end
    local masters=b.PlatoonData and b.PlatoonData.AMPlatoons
    if masters and masters[1] then reason,detail='no_matching_master',tostring(masters[1]) end
    for _,name in ipairs(masters or {}) do
        for _,m in ipairs(brain.AttackData and brain.AttackData.Platoons or {}) do
            if m.PlatoonName==name and (not m.LocationType or m.LocationType==site) and
                (not m.PlatoonType or m.PlatoonType==domain) then
                learned,reason,detail=inspectSpec(brain,site,domain,b,m,m.AIThread)
                if learned then return true end
            end
        end
    end
    return nil,reason,detail
end
function ObserveTask(brain,b,site,domain)
    local ok, learned,reason,detail=pcall(observe,brain,b,site,domain)
    if not ok then reason,detail='observer_error',tostring(learned) end
    local key=tostring(site)..':'..tostring(domain)
    brain.CAORouteObservation=brain.CAORouteObservation or {}
    if ok and learned then brain.CAORouteObservation[key]=nil; b.CAOLastRouteReject=nil; return end
    brain.CAORouteObservation[key]=reason
    if b.CAOLastRouteReject~=reason then
        b.CAOLastRouteReject=reason
        LogLine(brain:GetArmyIndex(),'route_rejected site='..tostring(site)..' domain='..domain..' builder='..tostring(b.BuilderName)..' reason='..tostring(reason)..' detail='..tostring(detail))
    end
end
function SiteTask(brain,site,domain)
    local t=brain.CAOTasks and brain.CAOTasks[site] and brain.CAOTasks[site][domain]
    local key=tostring(site)..':'..domain
    if t and t.phase==ScenarioInfo.MissionNumber and GetGameTick()-t.tick<=2400 then
        if brain.CAORouteWait then brain.CAORouteWait[key]=nil end
        return t
    end
    brain.CAORouteWait=brain.CAORouteWait or {}
    local reason=t and 'stale_task' or (brain.CAORouteObservation and brain.CAORouteObservation[key]) or 'no_local_task'
    if brain.CAORouteWait[key]~=reason then
        brain.CAORouteWait[key]=reason
        LogLine(brain:GetArmyIndex(),'route_wait site='..tostring(site)..' domain='..domain..' reason='..reason)
    end
end
function AttackThread(platoon)
    local t=platoon.CAORouteTask
    local army=platoon:GetBrain():GetArmyIndex()
    if not t or t.phase~=ScenarioInfo.MissionNumber then LogLine(army,'route_held reason=missing_or_stale_task'); return end
    local points,reason,detail=readPoints(t.chain)
    if not points then LogLine(army,'route_held chain='..t.chain..' reason='..reason..' detail='..tostring(detail)); return end
    platoon:SetPlatoonFormationOverride('AttackFormation')
    local function sample()
        local function report(label)
            local pos=platoon:GetPlatoonPosition()
            if pos then LogLine(army,'route_sample stage='..label..' site='..t.site..' chain='..t.chain..' x='..pos[1]..' z='..pos[3]) end
        end
        report('dispatch'); WaitSeconds(20); report('after20s')
    end
    if platoon.ForkThread then platoon:ForkThread(sample) end
    if t.mode=='move_to' then
        for _,point in ipairs(points) do platoon:MoveToLocation(point,false) end
    elseif t.mode=='patrol' or t.mode=='move_route' then
        local sf=import('/lua/ScenarioFramework.lua')
        platoon:Stop()
        if t.mode=='patrol' then sf.PlatoonPatrolRoute(platoon,points) else sf.PlatoonMoveRoute(platoon,points) end
    else LogLine(army,'route_held reason=unsupported_mode'); return end
    LogLine(army,'route_issued site='..t.site..' source='..t.source..' mode='..t.mode..' chain='..t.chain
        ..' first_x='..points[1][1]..' first_z='..points[1][3])
end

local function TryRegister(brain)
    if not brain.PBM or not brain.CurrentPlan then return false end
    if not ScenarioInfo or not ScenarioInfo.BuilderTable then return false end
    if not ScenarioInfo.BuilderTable[brain.CurrentPlan] then return false end
    local perArmy, army = ArmyState(brain)
    if not perArmy or perArmy.registered then return perArmy ~= nil end
    local loc = FindModLocation()
    if not loc then return false end
    local file = loc .. '/lua/CoopDeterministicSquads.lua'
    local registered = 0
    for _, domain in ipairs(DOMAINS) do
        local state = DomainState(brain, domain)
        local variants = VARIANTS[domain]
        for index, variant in ipairs(variants) do
            local plan = PlanForVariant(state, domain, index)
            -- Builder/template names must be unique per army: PBMAddPlatoon
            -- checks duplicates against the SHARED ScenarioInfo.BuilderTable
            -- of the brain's plan, and campaign brains (e.g. all Dawn armies)
            -- share one plan, so the first army to register would otherwise
            -- block every later army with BUILDER DUPLICATE NAME.
            local builderName = 'CoopDeterministic_' .. domain .. '_' .. variant.name .. '_' .. tostring(army)
            local template = { builderName, 'CoopDeterministicAI' }
            local okAll = true
            for pos, squad in ipairs(plan.squads) do
                local bpId = ResolveBlueprint(brain, squad.cat)
                if bpId == nil then okAll = false; break end
                plan.blueprints = plan.blueprints or {}
                plan.blueprints[pos] = bpId
                table.insert(template, { bpId, squad.count, squad.count, 'Attack', 'AttackFormation' })
            end
            if okAll then
                local tier = VariantFactoryTier(variant)
                local factoryCat = ParseEntityCategory('FACTORY * ' .. (DOMAIN_CATEGORY[domain] or 'LAND') .. ' * TECH' .. tostring(tier))
                -- An upgraded land base must not lose access to our T2 squads.
                -- PBM still checks the actual template against the primary factory.
                if domain == 'Land' and tier == 2 then
                    factoryCat = factoryCat + ParseEntityCategory('FACTORY * LAND * TECH3')
                end
                -- No LocationType on the builder: campaign PBM locations
                -- are named per base (M1_Order_MainBase etc.), so a fixed
                -- location type matches no location and PBM silently
                -- never evaluates the builder (game_28344434: registered
                -- for every army, zero orders in 424 s). Nil matches
                -- every location; the base whose primary factory can
                -- build the template wins, and the single handle limits
                -- the builder to one building squad at a time.
                local builder = {
                    BuilderName = builderName,
                    PlatoonTemplate = template,
                    Priority = 400,
                    InstanceCount = 1,
                    PlatoonType = domain,
                    RequiresConstruction = true,
                    BuildConditions = {
                        { file, 'VariantSelected', { domain, variant.name } },
                        { '/lua/editor/UnitCountBuildConditions.lua', 'HaveGreaterThanUnitsWithCategory',
                            { 0, factoryCat } },
                    },
                    PlatoonData = {
                        DeterministicDomain = domain,
                        DeterministicVariant = variant.name,
                    },
                    PlatoonAddFunctions = { { file, 'OnPlatoonFormed' } },
                    PlatoonAIFunction = { file, 'AttackThread' },
                }
                local ok, err = pcall(function() brain:PBMAddPlatoon(builder) end)
                if ok then
                    state.builders[variant.name] = builder
                    registered = registered + 1
                else
                    LogLine(army, 'register_failed domain=' .. domain .. ' variant=' .. variant.name
                        .. ' err=' .. tostring(err))
                end
            else
                LogLine(army, 'register_skipped domain=' .. domain .. ' variant=' .. variant.name .. ' reason=no_blueprint')
            end
        end
    end
    perArmy.registered = true
    LogLine(army, 'registered builders=' .. tostring(registered))
    return true
end

local function RegisterThread(brain)
    while true do
        local ok = false
        pcall(function() ok = TryRegister(brain) end)
        if ok then return end
        WaitTicks(50)
    end
end

-- Forked once per AI brain from the campaign-ai OnCreateAI hook.
function StartBrain(brain)
    if not brain or not brain.ForkThread then return end
    local perArmy = ArmyState(brain)
    if not perArmy or perArmy.started then return end
    perArmy.started = true
    pcall(function() brain:ForkThread(RegisterThread) end)
end

return {
    CategoryExpr = CategoryExpr,
    BpMatches = BpMatches,
    VariantFactoryTier = VariantFactoryTier,
    NewDomainState = NewDomainState,
    PlanForVariant = PlanForVariant,
    PickPlan = PickPlan,
    ConsumePlan = ConsumePlan,
    EnsurePick = EnsurePick,
    ResolveBlueprint = ResolveBlueprint,
    VariantSelected = VariantSelected,
    EngineRng = engineRng,
    OnPlatoonFormed = OnPlatoonFormed,
    AttackThread = AttackThread, ObserveTask=ObserveTask, SiteTask=SiteTask,
    FindScenarioPatrolChain = FindScenarioPatrolChain,
    ChainMatchesDomain = ChainMatchesDomain,
    PatrolChainCandidates = PatrolChainCandidates,
    PickPatrolChain = PickPatrolChain,
    AdvancePatrolChain = AdvancePatrolChain,
    StartBrain = StartBrain,
}
