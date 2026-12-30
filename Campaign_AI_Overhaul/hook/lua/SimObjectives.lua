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

-- Keep the stock objective constructors/counters/criteria. Only their explicitly
-- registered structure targets gain logical identity across completed upgrades.
local CoopTracking
local CoopReplacement
local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
if selfMod then
    CoopTracking = import(selfMod.location .. '/lua/CoopObjectiveTracking.lua')
    CoopReplacement = import(selfMod.location .. '/lua/CoopUnitReplacement.lua')
end
assert(CoopTracking and CoopReplacement, 'Coop objective tracking modules not found')
CoopTracking.SetReplacementRegistry(CoopReplacement)

local StockKill = Kill
local StockKillOrCapture = KillOrCapture
local StockAddUnitTarget = Objective.AddUnitTarget
local StockDestroyedNotify = Objective.GetTargetDestroyedNotifyCallback
local StockProgress = Objective.OnProgress
LOG('[COOP_OBJECTIVE_UPGRADE] event=hook_loaded revision=objectivetracking1.1 support=Kill,KillOrCapture')

function Kill(objType, complete, title, description, target)
    local objective = StockKill(objType, complete, title, description, target)
    CoopTracking.Attach(objective, target, 'Kill')
    return objective
end

function KillOrCapture(objType, complete, title, description, target)
    local objective = StockKillOrCapture(objType, complete, title, description, target)
    CoopTracking.Attach(objective, target, 'KillOrCapture')
    return objective
end

Objective.AddUnitTarget = function(self, unit, mark, flashVisible, alwaysVisible)
    return CoopTracking.AddUnitTarget(StockAddUnitTarget, self, unit, mark, flashVisible, alwaysVisible)
end

Objective.GetTargetDestroyedNotifyCallback = function(self, tag)
    return CoopTracking.GuardDestroyedNotify(StockDestroyedNotify, self, tag)
end

Objective.CoopReplaceUpgradeVisual = function(self, old, new)
    CoopTracking.ReplaceVisual(StockAddUnitTarget, self, old, new)
end

Objective.OnProgress = function(self, current, required, total)
    CoopTracking.Progress(self, current, required, total)
    return StockProgress(self, current, required, total)
end
