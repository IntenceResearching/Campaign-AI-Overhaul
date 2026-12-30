-- Campaign AI Overhaul v64 - map-select options dialog dedup (layer B).
--
-- Appended to the stock /lua/ui/dialogs/mapselect.lua by the mod hook
-- system (MODS.LUA concatenates /hook/<path> onto the end of the stock
-- script), so this block shares the file scope of the stock code: the
-- locals `Options` and `OptionContainer` below are the stock file's own
-- upvalues, not copies.
--
-- Why (evidence: coop-ai-audit/LOBBY-DUPLICATES-FIX.md, screenshots
-- evidence/lobby-duplicate-revenge-1.png / -2.png): stock RefreshOptions
-- (mapselect.lua:747) rebuilds the drawn `Options` list from
-- OptionSource[1..4] - including lobbyOptions.AIOpts - without any
-- dedup by key, so every duplicate row in a source list (the bug this
-- release fixes at the source in LobbyOptions.lua) renders once more
-- each time the dialog refreshes. PreloadMap (mapselect.lua:415) calls
-- RefreshOptions(false) on every map hover and the stock body ends with
-- OptionContainer:CalcVisible(), i.e. the draw happens INSIDE the stock
-- body, before any post-refresh cleanup could run. The only reliable
-- gate is therefore the draw itself: SetupOptionsPanel is wrapped so
-- each fresh OptionContainer gets a CalcVisible wrapper that dedups
-- `Options` before the stock renderer reads it.
--
-- Removal rules (first entry wins, order preserved):
--   * option rows with a non-nil key: a later row with the same key is
--     a duplicate (identity is type-prefixed so the string '1' and the
--     number 1 stay distinct);
--   * option rows with no key: if their label was already drawn (our
--     own options are the realistic source of stray keyless label-only
--     copies - see evidence screenshots) the row is removed; otherwise
--     it is kept, exactly like stock renders it.
-- Title and spacer rows are untouched.
--
-- Safety: everything runs under pcall; if the stock globals or the
-- controls are missing (engine change, other UI) the wrapper degrades
-- to a no-op and stock behaviour is preserved. No RNG, no gameplay
-- state, GameOptions/Prefs untouched. Lua 5.0/LuaPlus syntax only.
do
    local function logOnce(message)
        pcall(function()
            LOG('[CAIO_HOOK] ' .. message)
        end)
    end

    -- Removes every later entry with an identity already seen (first
    -- entry wins), plus keyless rows whose label was already drawn.
    -- Forward marking pass + backwards table.remove, so no index shift
    -- is skipped. Logs one bounded line whenever rows were actually
    -- removed - both call sites (the CalcVisible draw gate and the
    -- RefreshOptions post-dedup) go through this function, so the
    -- removal is reported exactly once per event.
    local function dedupeDrawnOptions()
        local n = 0
        for _ in ipairs(Options) do n = n + 1 end
        local seenKeys, seenLabels, remove, removeCount = {}, {}, {}, 0
        for i = 1, n do
            local row = Options[i]
            local isDuplicate = false
            if type(row) == 'table' and row.type == 'option' and type(row.data) == 'table' then
                local key = row.data.key
                local label = row.data.label
                if key ~= nil then
                    local identity = type(key) .. ':' .. tostring(key)
                    if seenKeys[identity] then
                        isDuplicate = true
                    else
                        seenKeys[identity] = true
                    end
                    if type(label) == 'string' then
                        seenLabels[label] = true
                    end
                elseif type(label) == 'string' then
                    if seenLabels[label] then
                        isDuplicate = true
                    else
                        seenLabels[label] = true
                    end
                end
            end
            if isDuplicate then
                removeCount = removeCount + 1
                remove[removeCount] = i
            end
        end
        for j = removeCount, 1, -1 do
            table.remove(Options, remove[j])
        end
        if removeCount > 0 then
            logOnce('mapselect: dup_removed=' .. tostring(removeCount))
        end
        return removeCount
    end

    -- RefreshOptions is a stock global: callers inside this file
    -- (PreloadMap at mapselect.lua:415, SetupOptionsPanel at :806)
    -- resolve it through the module environment at call time, so the
    -- reassignment below intercepts both. The stock body may draw
    -- (CalcVisible) when skipRefresh is false; the CalcVisible wrapper
    -- installed by SetupOptionsPanel below dedups before that draw, and
    -- this post-dedup keeps the list itself clean for DataSize() and
    -- the scrollbar between refreshes.
    local stockRefreshOptions = RefreshOptions
    if type(stockRefreshOptions) == 'function' then
        RefreshOptions = function(skipRefresh)
            local ok, err = pcall(stockRefreshOptions, skipRefresh)
            pcall(dedupeDrawnOptions)
            if not ok then
                error(err)
            end
        end
    end

    -- After the stock body created a fresh OptionContainer
    -- (mapselect.lua:799), wrap its CalcVisible - the single entry point
    -- every redraw goes through (stock body of RefreshOptions(false)
    -- draws before our RefreshOptions wrapper can post-dedup). The
    -- marker lives on the control, which SetupOptionsPanel recreates
    -- per dialog, so the wrap is installed exactly once per container.
    local stockSetupOptionsPanel = SetupOptionsPanel
    if type(stockSetupOptionsPanel) == 'function' then
        SetupOptionsPanel = function(parent, curOptions)
            local ok, err = pcall(stockSetupOptionsPanel, parent, curOptions)
            pcall(function()
                if type(OptionContainer) == 'table' and not OptionContainer.CAIODedupeInstalled then
                    local stockCalcVisible = OptionContainer.CalcVisible
                    if type(stockCalcVisible) == 'function' then
                        OptionContainer.CAIODedupeInstalled = true
                        OptionContainer.CalcVisible = function(self)
                            pcall(dedupeDrawnOptions)
                            return stockCalcVisible(self)
                        end
                    end
                end
            end)
            if not ok then
                error(err)
            end
        end
    end
end
