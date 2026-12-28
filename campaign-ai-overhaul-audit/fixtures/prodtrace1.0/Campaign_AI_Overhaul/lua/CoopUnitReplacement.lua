-- Common structure replacement lifecycle. No map, faction, base, objective or
-- blueprint allowlists. Adapters register observers of physical identity; they
-- alone own the meaning of their lists, counters, callbacks and UI.
local function Trace(old, new, source, order, result)
    -- Bounded lifecycle events: compact logs keep these, disabled drops them.
    local level = ScenarioInfo and ScenarioInfo.Options
        and tonumber(ScenarioInfo.Options.CAIOLogLevel or 2) or 2
    if level < 2 then return end
    old.CoopReplacementLogCount = old.CoopReplacementLogCount or 0
    if old.CoopReplacementLogCount >= 4 then return end
    old.CoopReplacementLogCount = old.CoopReplacementLogCount + 1
    LOG('[COOP_UNIT_REPLACEMENT] source=' .. tostring(source)
        .. ' order=' .. tostring(order) .. ' result=' .. result
        .. ' old=' .. tostring(old.EntityId) .. ' old_bp=' .. tostring(old.UnitId)
        .. ' new=' .. tostring(new and new.EntityId) .. ' new_bp=' .. tostring(new and new.UnitId))
end

local function ObserverError(old, message)
    old.CoopReplacementErrorCount = old.CoopReplacementErrorCount or 0
    if old.CoopReplacementErrorCount >= 4 then return end
    old.CoopReplacementErrorCount = old.CoopReplacementErrorCount + 1
    WARN('[COOP_UNIT_REPLACEMENT] event=observer_error old=' .. tostring(old.EntityId) .. message)
end

function Register(unit, owner, onReplace, isActive)
    assert(unit and owner and type(onReplace) == 'function'
        and (isActive == nil or type(isActive) == 'function'), 'Invalid replacement observer')
    local observers = unit.CoopReplacementObservers
    if not observers then
        observers = {}
        unit.CoopReplacementObservers = observers
    end
    for _, entry in ipairs(observers) do
        if entry.owner == owner and entry.current == unit then return entry end
    end
    local entry = { owner = owner, current = unit, onReplace = onReplace, isActive = isActive }
    table.insert(observers, entry)
    return entry
end

-- Trusted lifecycle entry: callers must be in an actual upgrade-completion
-- state, not an ordinary production callback. `order` is evidence ONLY: stock
-- faction delegates can drop it. No kill, capture or given event is synthesized.
function NotifyUpgradeComplete(old, new, source, order)
    local observers = old.CoopReplacementObservers
    if not observers then return end
    local reason
    if old.Dead then reason = 'rejected:old_dead'
    elseif not new or new.Dead then reason = 'rejected:replacement_missing_or_dead'
    elseif old == new or old.UnitBeingBuilt ~= new then reason = 'rejected:pair_mismatch'
    elseif old.Army ~= new.Army then reason = 'rejected:owner_change'
    elseif not EntityCategoryContains(categories.STRUCTURE, new) then reason = 'rejected:not_structure'
    elseif new:GetFractionComplete() ~= 1 then reason = 'rejected:incomplete'
    end
    if reason then Trace(old, new, source, order, reason); return end

    local migrated = false
    -- Snapshot the observer list: an adapter can register another observer
    -- during notification without changing which ones receive this transition.
    local pending = {}
    for _, entry in ipairs(observers) do table.insert(pending, entry) end
    for _, entry in ipairs(pending) do
        if entry.current == old and not entry.notifying then
            entry.notifying = true
            local active, enabled = true, true
            if entry.isActive then active, enabled = pcall(entry.isActive, old) end
            if not active then
                ObserverError(old, ' phase=isActive reason=' .. tostring(enabled))
            elseif enabled then
                entry.current = new -- latch before invoking adapters / reentry
                new.CoopReplacementObservers = new.CoopReplacementObservers or {}
                table.insert(new.CoopReplacementObservers, entry)
                local ok, message = pcall(entry.onReplace, old, new)
                if not ok then
                    ObserverError(old, ' phase=replace new=' .. tostring(new.EntityId)
                        .. ' reason=' .. tostring(message))
                end
                migrated = true
            end
            entry.notifying = nil
        end
    end
    Trace(old, new, source, order, migrated and 'notified' or 'duplicate_or_inactive')
end

return { Register = Register, NotifyUpgradeComplete = NotifyUpgradeComplete }
