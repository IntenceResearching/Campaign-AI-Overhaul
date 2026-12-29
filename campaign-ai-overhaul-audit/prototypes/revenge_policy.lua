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
