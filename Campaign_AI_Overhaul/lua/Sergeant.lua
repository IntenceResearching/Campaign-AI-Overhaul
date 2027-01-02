-- Passive SIM ledger. A factory callback has no PBM order token: report a
-- matching build in an order window as a candidate, never as proven ownership.
local serial = 0
local replacement
function SetReplacement(adapter) replacement = adapter end
local function ours(name)
    return type(name) == 'string' and string.find(name, '^CoopDeterministic_') ~= nil
end
local function emit(event, r, extra)
    LOG('[Sergeant] event=' .. event .. ' tick=' .. GetGameTick() .. ' order=' .. r.id
        .. ' order_owner=' .. r.owner .. ' army=' .. r.army .. ' builder=' .. r.name .. ' location=' .. tostring(r.location) .. ' ' .. extra)
end
local function watch(f, migrated)
    if f.SergeantWatch then return f.SergeantWatch end
    local w = {}
    f.SergeantWatch = w
    f:AddOnStartBuildCallback(function(source, u)
        pcall(function()
            local r = w.order
            if source ~= f or not r or not u then return end
            if w.pending == u then return end
            w.pending = nil
            if categories and EntityCategoryContains(categories.FACTORY,u) then return end
            if GetGameTick() >= r.untilTick or u:GetArmy() ~= r.army or f:GetArmy() ~= r.army then return end
            local bp = u:GetBlueprint().BlueprintId
            w.match = r.models[bp] == true
            w.pending = u
            emit('start_observed', r, 'production_owner=unknown_to_us model_match=' .. tostring(w.match) .. ' factory=' .. f.EntityId .. ' unit=' .. u.EntityId .. ' bp=' .. bp)
        end)
    end)
    f:AddOnUnitBuiltCallback(function(source, u)
        pcall(function()
            if source ~= f or not u or w.pending ~= u then return end
            w.pending = nil
            local r = w.order
            if not r or u:GetArmy() ~= r.army then return end
            u.SergeantCandidate = w.match and r.id or nil
            emit('built_observed', r, 'production_owner=unknown_to_us model_match=' .. tostring(w.match) .. ' factory=' .. f.EntityId .. ' unit=' .. u.EntityId)
        end)
    end, categories.ALLUNITS)
    if replacement and not migrated then
        replacement.Register(f, 'Sergeant', function(old,new)
            local state = old.SergeantWatch
            local nextState = watch(new,true)
            nextState.order = nil -- never transfer a build claim across physical factories
            state.pending=nil; state.order=nil
            LOG('[Sergeant] event=factory_replaced old=' .. old.EntityId .. ' new=' .. new.EntityId)
        end)
    end
    w.ready = true
    return w
end
function Dispatch(brain, builder, location, template, factories)
    local r
    local tracked = ours(builder.BuilderName)
    if not tracked then
        for _, f in ipairs(factories) do if f.SergeantWatch then tracked=true end end
    end
    if tracked then
        serial = serial + 1
        r = {id=serial, army=brain:GetArmyIndex(), name=builder.BuilderName, location=location,
            owner=ours(builder.BuilderName) and 'ours' or 'other', models={}, untilTick=GetGameTick() + 10 * (tonumber(builder.BuildTimeOut) or 240)}
        for i=3,table.getn(template) do r.models[template[i][1]] = true end
    end
    -- Every PBM dispatch invalidates the preceding observed factory window,
    -- including a mission order for exactly the same blueprint.
    for _, f in ipairs(factories) do
        local w = f.SergeantWatch
        if w then w.order=nil; w.pending=nil end
        if r and (w or r.owner == 'ours') then
            emit('dispatch_attempt', r, 'factory=' .. f.EntityId)
            w = watch(f)
            if w.ready then w.order=r end
        end
    end
end
function Formed(brain, builder, platoon)
    for _, u in ipairs(platoon:GetPlatoonUnits()) do
        if ours(builder.BuilderName) or u.SergeantCandidate then
        LOG('[Sergeant] event=formed_member tick=' .. GetGameTick() .. ' army=' .. brain:GetArmyIndex()
            .. ' builder=' .. builder.BuilderName .. ' unit=' .. u.EntityId
            .. ' formed_owner=' .. (ours(builder.BuilderName) and 'ours' or 'other') .. ' production_owner=unknown_to_us candidate_order=' .. tostring(u.SergeantCandidate or 'unattributed'))
        end
    end
end

-- Report transitions only. A site gate occurs before any builder-specific order.
function Gate(brain, location, domain, reason, builder)
    if builder and not ours(builder.BuilderName) then return end
    local key=tostring(location)..':'..domain..':'..(builder and builder.BuilderName or '-')
    brain.SergeantGates=brain.SergeantGates or {}
    if brain.SergeantGates[key]==reason then return end
    brain.SergeantGates[key]=reason
    if reason then
        LOG('[Sergeant] event=' .. (builder and 'candidate_rejected' or 'site_not_attempted')
            .. ' tick=' .. GetGameTick() .. ' army=' .. brain:GetArmyIndex() .. ' site=' .. key .. ' reason=' .. reason)
    end
end
