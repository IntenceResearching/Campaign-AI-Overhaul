-- Campaign AI Overhaul v64 - lobby options panel dedup (layer B).
--
-- Appended to the stock /lua/ui/lobby/lobby.lua by the mod hook system
-- (MODS.LUA concatenates /hook/<path> onto the end of the stock
-- script), so this block shares the file scope of the stock code: the
-- locals `formattedOptions`, `nonDefaultFormattedOptions` and `GUI`
-- below are the stock file's own upvalues, not copies.
--
-- Why (evidence: coop-ai-audit/LOBBY-DUPLICATES-FIX.md): stock
-- RefreshOptionDisplayData (lobby.lua:4644) builds the lobby options
-- panel from lobbyOptions.globalOpts / .teamOptions / .AIOpts and then
-- from scenarioInfo.options (lobby.lua:4808-4822) without any dedup
-- across those groups - a duplicate row in AIOpts renders once more in
-- the lobby panel on every refresh. The stock body ends with
-- GUI.OptionContainer:CalcVisible() (lobby.lua:4824), i.e. the draw
-- happens INSIDE the stock body before any post-call cleanup could
-- run, so the draw itself is wrapped (the CalcVisible gate) and the
-- built lists are deduped after the stock body returns as well.
--
-- The stock body is also pre-normalized: the three shared source lists
-- are deduped in place (first entry wins by key - exactly what the
-- stock ImportModAIOptions merger does to AIOpts) and, when the
-- scenario was passed in, its options list too. When RefreshOption-
-- DisplayData() is called without a scenario (lobby.lua:3417/3510/3796)
-- the stock body loads one internally via MapUtil.LoadScenario, which
-- does not cache, so only the draw gate catches that case.
--
-- Removal rules: formatted rows are identified by their label text
-- (`option.text`, first entry wins) - formatted rows carry no option
-- key, only the selected value's key. Rows without text are kept.
--
-- Safety: everything runs under pcall; if the stock global, the GUI
-- table or the controls are missing (engine change, other UI, lobby
-- destroyed - `GUI` is false between lobbies) the wrapper degrades to
-- a no-op and stock behaviour is preserved. No RNG, no gameplay state,
-- gameInfo.GameOptions/Prefs untouched. Lua 5.0/LuaPlus syntax only.
do
    local function logOnce(message)
        pcall(function()
            LOG('[CAIO_HOOK] ' .. message)
        end)
    end

    -- Removes every later entry with an identity already seen (first
    -- entry wins), keeping the order. Forward marking pass + backwards
    -- table.remove, so no index shift is skipped. `identity` returns
    -- nil for rows that must never be removed.
    local function dedupeList(list, identity)
        if type(list) ~= 'table' then
            return 0
        end
        local n = 0
        for _ in ipairs(list) do n = n + 1 end
        local seen, remove, removeCount = {}, {}, 0
        for i = 1, n do
            local id = identity(list[i])
            if id ~= nil then
                if seen[id] then
                    removeCount = removeCount + 1
                    remove[removeCount] = i
                else
                    seen[id] = true
                end
            end
        end
        for j = removeCount, 1, -1 do
            table.remove(list, remove[j])
        end
        return removeCount
    end

    -- Source option rows: identity is the option key, type-prefixed so
    -- the string '1' and the number 1 stay distinct. Keyless rows are
    -- left alone (the stock merger never inserted them by key either).
    local function optionKeyIdentity(row)
        if type(row) == 'table' and row.key ~= nil then
            return type(row.key) .. ':' .. tostring(row.key)
        end
        return nil
    end

    -- Formatted rows: identity is the label text. Formatted rows carry
    -- no option key (only the selected value's key), and duplicates of
    -- one option always render with the same text.
    local function formattedTextIdentity(row)
        if type(row) == 'table' and type(row.text) == 'string' then
            return 'text:' .. row.text
        end
        return nil
    end

    local function dedupeSourceLists(scenarioInfo)
        local okModule, lobbyOptions = pcall(function()
            return import('/lua/ui/lobby/lobbyoptions.lua')
        end)
        if okModule and type(lobbyOptions) == 'table' then
            dedupeList(lobbyOptions.globalOpts, optionKeyIdentity)
            dedupeList(lobbyOptions.teamOptions, optionKeyIdentity)
            dedupeList(lobbyOptions.AIOpts, optionKeyIdentity)
        end
        if type(scenarioInfo) == 'table' then
            dedupeList(scenarioInfo.options, optionKeyIdentity)
        end
    end

    local function dedupeFormattedLists()
        local removed = dedupeList(formattedOptions, formattedTextIdentity)
        removed = removed + dedupeList(nonDefaultFormattedOptions, formattedTextIdentity)
        if removed > 0 then
            logOnce('lobby: dup_removed=' .. tostring(removed))
        end
        return removed
    end

    -- The stock body draws through GUI.OptionContainer:CalcVisible()
    -- (lobby.lua:4824). Wrap it once per container (recreated per lobby
    -- at lobby.lua:3632, `GUI` is false between lobbies) so the stock
    -- body's own draw renders deduped lists.
    local function installDrawGate()
        if type(GUI) == 'table' and type(GUI.OptionContainer) == 'table'
            and not GUI.OptionContainer.CAIODedupeInstalled then
            local stockCalcVisible = GUI.OptionContainer.CalcVisible
            if type(stockCalcVisible) == 'function' then
                GUI.OptionContainer.CAIODedupeInstalled = true
                GUI.OptionContainer.CalcVisible = function(self)
                    pcall(dedupeFormattedLists)
                    return stockCalcVisible(self)
                end
            end
        end
    end

    -- RefreshOptionDisplayData is a stock global; all four call sites
    -- (lobby.lua:2590/3417/3510/3796) resolve it through the module
    -- environment at call time, so the reassignment below intercepts
    -- them all.
    local stockRefreshOptionDisplayData = RefreshOptionDisplayData
    if type(stockRefreshOptionDisplayData) == 'function' then
        RefreshOptionDisplayData = function(scenarioInfo)
            pcall(dedupeSourceLists, scenarioInfo)
            pcall(installDrawGate)
            local ok, err = pcall(stockRefreshOptionDisplayData, scenarioInfo)
            pcall(dedupeFormattedLists)
            if not ok then
                error(err)
            end
        end
    end
end
