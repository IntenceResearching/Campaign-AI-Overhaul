-- Global adapter for the stock generated NavalOpAI fleet child quota.
-- GenerateNaval's own condition remains in the builder list; this function
-- replaces only its hard-coded FleetChildren < 1 predicate with the shared
-- opt-in quota logic. All generated fleet composition and master conditions
-- stay stock.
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

local ScenarioFramework = import('/lua/scenarioframework.lua')
local CoopPressure
local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
if selfMod then
    CoopPressure = import(selfMod.location .. '/lua/CoopAttackPressure.lua')
end

---@param aiBrain AIBrain
---@param master string
---@return boolean
function ChildShouldBuild(aiBrain, master)
    local fleetCounter = ScenarioFramework.AMPlatoonCounter(aiBrain, master .. '_FleetChildren')
    if CoopPressure and CoopPressure.NavalChildBuildAllowed then
        return CoopPressure.NavalChildBuildAllowed(aiBrain, master, fleetCounter)
    end
    return fleetCounter < 1
end
