-- Keep the stock objective constructors/counters/criteria. Only their explicitly
-- registered structure targets gain logical identity across completed upgrades.
local CoopTracking
local CoopReplacement
for _, mod in pairs(__active_mods or {}) do
    if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
        CoopTracking = import(mod.location .. '/lua/CoopObjectiveTracking.lua')
        CoopReplacement = import(mod.location .. '/lua/CoopUnitReplacement.lua')
        break
    end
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
