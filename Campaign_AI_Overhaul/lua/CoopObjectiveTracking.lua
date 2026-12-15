-- Logical targets for stock SimObjectives.Kill / KillOrCapture structures.
-- Never searches by category/position to add targets; only an actual completed
-- Upgrade can replace an existing target. Other mission callbacks are untouched.
local ReplacementRegistry
local ObjectiveObserver = {}

local function RemoveValue(list, value)
    for i = table.getn(list), 1, -1 do
        if list[i] == value then table.remove(list, i) end
    end
end

local function Trace(state, event, old, new)
    -- Bounded, deterministic evidence even when general AI diagnostics are off.
    local level = ScenarioInfo and ScenarioInfo.Options
        and tonumber(ScenarioInfo.Options.CAIOLogLevel or 2) or 2
    if level < 2 then return end
    state.logs = state.logs or 0
    if state.logs >= 128 then return end
    state.logs = state.logs + 1
    LOG('[COOP_OBJECTIVE_UPGRADE] t=' .. tostring(GetGameTimeSeconds()) .. ' event=' .. event
        .. ' objective=' .. tostring(state.objective.Tag)
        .. ' kind=' .. state.kind
        .. ' old=' .. tostring(old and old.EntityId)
        .. ' old_bp=' .. tostring(old and old.UnitId)
        .. ' new=' .. tostring(new and new.EntityId)
        .. ' new_bp=' .. tostring(new and new.UnitId))
end

local function AddSlotToUnit(unit, slot)
    local slots = unit.CoopObjectiveUpgradeSlots
    if not slots then
        slots = {}
        unit.CoopObjectiveUpgradeSlots = slots
    end
    for _, existing in ipairs(slots) do
        if existing == slot then return end
    end
    table.insert(slots, slot)
end

local function IsCurrent(slot, unit)
    return slot.current == unit and not slot.resolved and slot.state.objective.Active
end

local Bind
local ReplaceTarget

local function Finish(slot, boundUnit, eventUnit, callback, reason)
    if not IsCurrent(slot, boundUnit) then return end
    -- Latch before upstream progress/result callbacks (which may reenter).
    slot.resolved = true
    Trace(slot.state, reason, boundUnit, eventUnit)
    callback(eventUnit)
end

Bind = function(slot, unit)
    local state = slot.state
    local objective = state.objective
    -- Remove ONLY this stock objective's original registration, e.g. after the
    -- upstream OnUnitGiven path installs it. Do not copy arbitrary callbacks.
    for _, callback in pairs(state.callbacks) do
        unit:RemoveCallback(callback)
    end
    if slot.bound == unit then return end
    slot.bound = unit
    AddSlotToUnit(unit, slot)
    ReplacementRegistry.Register(unit, ObjectiveObserver, function(old, new)
        ReplaceTarget(old, new)
    end, function(current)
        for _, currentSlot in ipairs(current.CoopObjectiveUpgradeSlots or {}) do
            if IsCurrent(currentSlot, current) then return true end
        end
        return false
    end)

    local killed = function(eventUnit)
        if eventUnit ~= unit then return end
        Finish(slot, unit, eventUnit, state.callbacks.killed, 'killed')
    end
    unit:AddUnitCallback(killed, 'OnKilled')
    unit:AddUnitCallback(function(eventUnit)
        if eventUnit ~= unit then return end
        local callback = state.callbacks.reclaimed or state.callbacks.killed
        Finish(slot, unit, eventUnit, callback, 'reclaimed')
    end, 'OnReclaimed')

    if state.kind == 'KillOrCapture' then
        -- FAF calls the NEW-owner callback with the captured replacement, not
        -- the old object. The bound old logical slot is intentionally closed.
        unit:AddOnCapturedCallback(nil, function(newUnit)
            Finish(slot, unit, newUnit, state.callbacks.captured, 'captured')
        end)
    end

    unit:AddUnitCallback(function(oldUnit, newUnit)
        if oldUnit ~= unit or not newUnit or newUnit.Dead or not IsCurrent(slot, unit) then return end
        slot.current = newUnit
        AddSlotToUnit(newUnit, slot)
        -- Preserve upstream ownership/captured-list/UI semantics. It edits the
        -- same Target.Units array and registers callbacks, which Bind guards.
        state.callbacks.given(oldUnit, newUnit)
        Bind(slot, newUnit)
        Trace(state, 'given', oldUnit, newUnit)
    end, 'OnGiven')
end

function Attach(objective, target, kind)
    if not objective or not objective.Active or objective.CoopLogicalTargets
        or not target or type(target.Units) ~= 'table' then return end
    if type(objective.OnUnitKilled) ~= 'function' or type(objective.OnUnitGiven) ~= 'function'
        or type(objective.CoopReplaceUpgradeVisual) ~= 'function'
        or (kind == 'KillOrCapture' and (type(objective.OnUnitCaptured) ~= 'function'
            or type(objective.OnUnitReclaimed) ~= 'function')) then
        WARN('[COOP_OBJECTIVE_UPGRADE] unsupported objective shape; leaving tracking unchanged')
        return
    end
    local seen = {}
    for _, unit in pairs(target.Units) do
        if seen[unit] then
            WARN('[COOP_OBJECTIVE_UPGRADE] unsupported duplicate target; leaving stock tracking unchanged')
            return
        end
        seen[unit] = true
    end
    local state = {
        objective = objective, target = target, kind = kind, slots = {},
        callbacks = {
            killed = objective.OnUnitKilled,
            given = objective.OnUnitGiven,
            captured = objective.OnUnitCaptured,
            reclaimed = objective.OnUnitReclaimed,
        },
    }
    objective.CoopLogicalTargets = state
    for _, unit in pairs(target.Units) do
        if not unit.Dead and EntityCategoryContains(categories.STRUCTURE, unit) then
            local slot = { state = state, current = unit, resolved = false }
            table.insert(state.slots, slot)
            Bind(slot, unit)
            Trace(state, 'target_registered', unit)
        end
    end
    if table.getn(state.slots) > 0 then Trace(state, 'registered') end
end

ReplaceTarget = function(old, new)
    -- Only the common replacement registry calls this adapter after validating
    -- the physical transition. Here we own objective semantics, not lifecycle.
    local changedLists = {}
    for _, slot in ipairs(old.CoopObjectiveUpgradeSlots) do
        if IsCurrent(slot, old) then
            local state = slot.state
            local replaced = false
            for key, unit in pairs(state.target.Units) do
                if unit == old then
                    state.target.Units[key] = new
                    replaced = true
                end
            end
            -- Objectives may share the very same Units array. A preceding slot
            -- in this notification has then already changed old -> new.
            if replaced then
                changedLists[state.target.Units] = true
            elseif changedLists[state.target.Units] then
                for _, unit in pairs(state.target.Units) do
                    if unit == new then replaced = true end
                end
            end
            -- A mission may have explicitly removed this target meanwhile.
            if replaced then
                slot.current = new
                -- Preserve named lookups only if the registry still belongs to
                -- this old object. Never overwrite a newer registration or a
                -- separately named replacement supplied by another script.
                local names = ScenarioInfo and ScenarioInfo.UnitNames and ScenarioInfo.UnitNames[old.Army]
                if old.UnitName and names and names[old.UnitName] == old
                    and (not new.UnitName or new.UnitName == old.UnitName) then
                    new.UnitName = old.UnitName
                    new.BaseName = new.BaseName or old.BaseName
                    names[old.UnitName] = new
                end
                Bind(slot, new)
                if state.objective.CoopReplaceUpgradeVisual then
                    state.objective:CoopReplaceUpgradeVisual(old, new)
                end
                Trace(state, 'upgraded', old, new)
            end
        end
    end
end

-- Visual bookkeeping is separate from progress. Reuse the existing target tag
-- and stock AddUnitTarget implementation; invalidate stale old-blip callbacks.
local function NewItems(list, first)
    local result = {}
    for i = first, table.getn(list) do table.insert(result, list[i]) end
    return result
end

function AddUnitTarget(base, objective, unit, mark, flash, always)
    if not EntityCategoryContains(categories.STRUCTURE, unit) then
        return base(objective, unit, mark, flash, always)
    end
    local entry = { tag = objective.NextTargetTag + 1, mark = mark, always = always }
    objective.CoopUpgradeVisualUnits = objective.CoopUpgradeVisualUnits or {}
    objective.CoopUpgradeVisualTags = objective.CoopUpgradeVisualTags or {}
    objective.CoopUpgradeVisualUnits[unit] = entry
    objective.CoopUpgradeVisualTags[entry.tag] = entry
    local arrows = table.getn(objective.UnitMarkers) + 1
    local vision = table.getn(objective.VizMarkers) + 1
    base(objective, unit, mark, flash, always)
    entry.arrows = NewItems(objective.UnitMarkers, arrows)
    entry.vision = NewItems(objective.VizMarkers, vision)
end

function GuardDestroyedNotify(base, objective, tag)
    local entry = objective.CoopUpgradeVisualTags and objective.CoopUpgradeVisualTags[tag]
    local callback = base(objective, tag)
    if not entry then return callback end
    return function()
        if objective.CoopUpgradeVisualTags[tag] == entry then callback() end
    end
end

function ReplaceVisual(base, objective, old, new)
    local entries = objective.CoopUpgradeVisualUnits
    local entry = entries and entries[old]
    if not entry then return end
    if objective.PositionUpdateThreads[entry.tag] then
        KillThread(objective.PositionUpdateThreads[entry.tag])
        objective.PositionUpdateThreads[entry.tag] = nil
    end
    for _, resource in ipairs(entry.arrows) do
        RemoveValue(objective.UnitMarkers, resource)
        if not resource:BeenDestroyed() then resource:Destroy() end
    end
    for _, resource in ipairs(entry.vision) do
        RemoveValue(objective.VizMarkers, resource)
        if not resource:BeenDestroyed() then resource:Destroy() end
    end
    RemoveValue(objective.IconOverrides, old)
    if not old:BeenDestroyed() then old:SetStrategicUnderlay('') end
    entries[old] = nil
    -- Stock AddUnitTarget increments NextTargetTag. Temporarily select this
    -- slot's existing tag; it does not yield (only starts notification threads).
    local nextTag = objective.NextTargetTag
    objective.NextTargetTag = entry.tag - 1
    AddUnitTarget(base, objective, new, entry.mark, false, entry.always)
    objective.NextTargetTag = nextTag
end

function SetReplacementRegistry(registry)
    assert(registry and type(registry.Register) == 'function', 'Replacement registry is required')
    ReplacementRegistry = registry
end

function Progress(objective, current, required, total)
    local state = objective.CoopLogicalTargets
    if state and objective.Active then
        Trace(state, 'progress:' .. tostring(current) .. '/' .. tostring(required)
            .. ':total=' .. tostring(total))
    end
end

return {
    SetReplacementRegistry = SetReplacementRegistry,
    Progress = Progress,
    Attach = Attach,
    AddUnitTarget = AddUnitTarget,
    GuardDestroyedNotify = GuardDestroyedNotify,
    ReplaceVisual = ReplaceVisual,
}
