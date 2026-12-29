-- Revenge policy core (prototype, NOT shipped, NOT wired into the game).
-- Pure decisions only: limit, eligibility, target priority. No unit creation,
-- no orders, no engine calls. See campaign-ai-overhaul-audit/REVENGE-LIMIT-SPEC.md.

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

-- A platoon is eligible for revenge only if it was fully destroyed in combat,
-- was not itself a revenge platoon, and its own limit is not used up.
function RevengeEligible(record, limit)
    if not record then return false end
    if not record.fullyDestroyed or not record.combatDeath then return false end
    if record.disbanded or record.reassigned then return false end
    if record.isRevenge then return false end          -- revenge never avenges
    return (record.spawned or 0) < limit
end

local function Dist2(a, b)
    local dx, dz = a[1] - b[1], a[3] - b[3]
    return dx * dx + dz * dz
end

-- Nearest entry in list within radius (radius nil = any distance).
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

-- Target priority (user decision): player structure in area -> player units in
-- area -> player commander (BMK). Returns entry or nil.
function PickTarget(origin, radius, playerStructures, playerUnits, playerCommander)
    local structure = Nearest(origin, playerStructures, radius)
    if structure then return structure, 'structure' end
    local unit = Nearest(origin, playerUnits, radius)
    if unit then return unit, 'unit' end
    if playerCommander then return playerCommander, 'commander' end
    return nil, nil
end
