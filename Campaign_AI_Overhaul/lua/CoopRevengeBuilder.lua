-- Revenge platoon builder spec (generator only, NOT registered in any AI brain yet).
-- Input: a plan from the revenge policy: { formation, target, mix = { counts = {bp -> n} } }.
-- Output: a stock-shaped PlatoonTemplate (GlobalSquads per blueprint) and a
-- PlatoonFormBuilder entry, so the same engine path as scenario AI can add it later.
-- `parse` is ParseEntityCategory in game; injected so the logic can be tested offline.

local function SortedBlueprints(counts)
    local keys = {}
    for bp, n in pairs(counts or {}) do
        if n > 0 then table.insert(keys, bp) end
    end
    table.sort(keys)
    return keys
end

-- One squad per blueprint: exactly the count from the mix, attack role,
-- AttackFormation (wide front). Min == max so the template matches the score.
function RevengeTemplate(name, plan, parse)
    local squads = {}
    local keys = SortedBlueprints(plan.mix and plan.mix.counts)
    for _, bp in ipairs(keys) do
        local n = plan.mix.counts[bp]
        table.insert(squads, { parse(bp), n, n, 'Attack', plan.formation })
    end
    return { Name = name, GlobalSquads = squads }
end

-- Builder entry in the stock form (PlatoonFormBuilder), one instance, any builder type.
function RevengeBuilder(name, plan, locationType, priority)
    return {
        BuilderName = name,
        PlatoonTemplate = name,
        Priority = priority or 1,
        InstanceCount = 1,
        BuilderType = 'Any',
        LocationType = locationType,
        BuilderData = {
            NeverGuardBases = true,
            NeverGuardEngineers = true,
            UseFormation = plan.formation,
            AggressiveMove = true,
            RevengeOrder = plan.order,
            RevengeTarget = plan.target,
        },
        BuilderConditions = {},
    }
end
