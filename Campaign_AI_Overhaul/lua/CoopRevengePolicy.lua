-- Revenge policy core (prototype, NOT shipped, NOT wired into the game).
-- Pure decisions only. See REVENGE-LIMIT-SPEC.md ("Решения пользователя 2026-12-29").

local PRESET_LIMIT = { Easy = 0, Medium = 1, Hard = 2, Ultrahard = 3 }
local MAX_LIMIT = 10

-- Limit of revenge platoons per destroyed platoon.
function RevengeLimit(difficulty, custom)
    local preset = PRESET_LIMIT[difficulty]
    if preset then return preset end
    local value = tonumber(custom) or 0
    if value < 0 then value = 0 end
    if value > MAX_LIMIT then value = MAX_LIMIT end
    return value
end

-- Eligibility: only a fully destroyed in combat, non-revenge platoon, below its limit.
function RevengeEligible(record, limit)
    if not record then return false end
    if not record.fullyDestroyed or not record.combatDeath then return false end
    if record.disbanded or record.reassigned then return false end
    if record.isRevenge then return false end
    return (record.spawned or 0) < limit
end

-- Composition score captured at formation time: counts per blueprint id.
-- Returns a new table {bp -> count}, ignoring non-positive counts.
function RecordComposition(units)
    local score = {}
    for _, u in ipairs(units or {}) do
        if u.bp and (u.count or 0) > 0 then
            score[u.bp] = (score[u.bp] or 0) + u.count
        end
    end
    return score
end

-- Units to order for one revenge platoon: a copy of the recorded score,
-- sorted by blueprint id so the result is deterministic. PBM does the rest.
function RevengeOrder(score)
    local keys = {}
    for bp, n in pairs(score or {}) do
        if n > 0 then table.insert(keys, bp) end
    end
    table.sort(keys)
    local order = {}
    for _, bp in ipairs(keys) do
        table.insert(order, { bp = bp, count = score[bp] })
    end
    return order
end


-- Soft check (advisory only, does not change the score): at most 4 unit types,
-- and counts that are even or pair up symmetrically with another count.
-- Returns { types = n, ok = bool, oddBps = { bp... } }.
function CompositionCheck(score)
    local types, odd = 0, {}
    local counts = {}
    for bp, n in pairs(score or {}) do
        if n > 0 then
            types = types + 1
            table.insert(counts, n)
            if math.floor(n / 2) * 2 ~= n then table.insert(odd, bp) end
        end
    end
    table.sort(odd)
    local oddCount = 0
    for _ in pairs(odd) do oddCount = oddCount + 1 end
    local ok = types <= 4 and oddCount == 0
    return { types = types, ok = ok, oddBps = odd }
end

-- Variant (б) + interleaving, soft type limit (user decision 2026-12-29).
-- Keeps every original type (no truncation): the preferred maximum of 4 is soft,
-- so 5 types stay 5 types. Keeps the original total size N. Splits N into pairs
-- so counts are even. A type that would get 0 gets 1 unit (odd=true) so it is not lost;
-- if the sum then exceeds N, units are taken back from the largest counts (odd=true).
-- Orders units alternating by type.
-- Returns { counts = {bp->n}, sequence = { bp, ... }, types = k, odd = bool, overMax = bool }.
function RevengeMix(score)
    local list, total = {}, 0
    for bp, n in pairs(score or {}) do
        if n > 0 then
            table.insert(list, { bp = bp, n = n })
            total = total + n
        end
    end
    table.sort(list, function(a, b)
        if a.n ~= b.n then return a.n > b.n end
        return a.bp < b.bp
    end)
    local k = 0
    for _ in pairs(list) do k = k + 1 end
    local counts, types, sequence = {}, {}, {}
    if k == 0 then return { counts = counts, sequence = sequence, types = 0, odd = false, overMax = false } end
    if k > total then k = total end            -- cannot have more types than units
    for i = 1, k do types[i] = list[i].bp end

    local pairs_ = math.floor(total / 2)
    local odd = (total - pairs_ * 2) == 1
    local base = math.floor(pairs_ / k)
    local rest = pairs_ - base * k
    local sum = 0
    for i = 1, k do
        local p2 = base
        if i <= rest then p2 = p2 + 1 end
        counts[types[i]] = p2 * 2
        if p2 == 0 then                        -- keep the type: one unit, odd
            counts[types[i]] = 1
            odd = true
        end
        sum = sum + counts[types[i]]
    end
    if odd and (total - pairs_ * 2) == 1 then  -- odd total: extra unit to the first type
        counts[types[1]] = counts[types[1]] + 1
        sum = sum + 1
    end
    while sum > total do                       -- take back from the largest counts
        local big = types[1]
        for i = 2, k do
            if counts[types[i]] > counts[big] then big = types[i] end
        end
        counts[big] = counts[big] - 1
        sum = sum - 1
        odd = true
    end

    -- interleave: round-robin over the types while they still have units left
    local left = {}
    for i = 1, k do left[i] = counts[types[i]] end
    local remaining = sum
    local idx = 1
    while remaining > 0 do
        if left[idx] > 0 then
            table.insert(sequence, types[idx])
            left[idx] = left[idx] - 1
            remaining = remaining - 1
        end
        idx = idx + 1
        if idx > k then idx = 1 end
    end
    return { counts = counts, sequence = sequence, types = k, odd = odd, overMax = k > 4 }
end

-- Full plan for one revenge platoon (pure; nothing is spawned here).
-- record: destroyed platoon record { fullyDestroyed, combatDeath, spawned, score, pos, ... }
-- pos = rally point of the factory that builds the revenge platoon, not the death point.
-- sentTotal: revenge platoons already sent by this army on the whole map (cap 100).
-- confirmedPoints: list of {pos} where a MOD platoon's destruction was confirmed.
-- Returns plan table, or nil and a reason string.
-- Plan: attack-move (AggressiveMoveToLocation) in AttackFormation (wide front),
-- target from PickTarget, units from RevengeMix(record.score).
REVENGE_FORMATION = 'AttackFormation'

-- Global cap per AI army for the whole map (user decision 2026-12-29).
REVENGE_GLOBAL_CAP = 100

-- True while the army has sent fewer than the global cap.
function RevengeGlobalAllowed(sentTotal)
    return (tonumber(sentTotal) or 0) < REVENGE_GLOBAL_CAP
end

function RevengePlan(record, difficulty, custom, confirmedPoints, playerStructures, playerUnits, playerCommander, radius, sentTotal)
    local limit = RevengeLimit(difficulty, custom)
    if limit <= 0 then return nil, 'limit_zero' end
    if not RevengeGlobalAllowed(sentTotal) then return nil, 'global_cap' end
    if not RevengeEligible(record, limit) then return nil, 'not_eligible' end
    local origin = record.pos
    if not origin then return nil, 'no_origin' end
    local target, kind = PickTarget(origin, radius, confirmedPoints, playerStructures, playerUnits, playerCommander)
    if not target then return nil, 'no_target' end
    local mix = RevengeMix(record.score)
    if mix.types == 0 then return nil, 'empty_composition' end
    return {
        formation = REVENGE_FORMATION,
        order = 'AttackMove',
        target = target.pos,
        targetKind = kind,
        mix = mix,
    }
end

local function Dist2(a, b)
    local dx, dz = a[1] - b[1], a[3] - b[3]
    return dx * dx + dz * dz
end

-- Nearest entry (entry.pos = {x,y,z}) within radius (nil = unlimited).
local function Nearest(origin, list, radius)
    local best, bestD
    local limit2 = radius and radius * radius or nil
    for _, entry in ipairs(list or {}) do
        local d = Dist2(origin, entry.pos)
        if (not limit2 or d <= limit2) and (not bestD or d < bestD) then
            best, bestD = entry, d
        end
    end
    return best
end

-- Target priority (user decision 2026-12-29):
--   1. nearest confirmed point where a MOD platoon's destruction was confirmed (no radius)
--   2. player structure within radius
--   3. player unit within radius
--   4. player commander (BMK)
-- Returns entry, kind; or nil, nil.
function PickTarget(origin, radius, confirmedPoints, playerStructures, playerUnits, playerCommander)
    local point = Nearest(origin, confirmedPoints, nil)
    if point then return point, 'confirmed' end
    local structure = Nearest(origin, playerStructures, radius)
    if structure then return structure, 'structure' end
    local unit = Nearest(origin, playerUnits, radius)
    if unit then return unit, 'unit' end
    if playerCommander then return playerCommander, 'commander' end
    return nil, nil
end

return {
    RevengeLimit = RevengeLimit,
    RevengeEligible = RevengeEligible,
    RevengeGlobalAllowed = RevengeGlobalAllowed,
    RecordComposition = RecordComposition,
    RevengeOrder = RevengeOrder,
    CompositionCheck = CompositionCheck,
    RevengeMix = RevengeMix,
    RevengePlan = RevengePlan,
    PickTarget = PickTarget,
}
