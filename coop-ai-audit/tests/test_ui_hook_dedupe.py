"""UI hook dedup (v64 layer B): the render gate catches what the sources hold.

The v64 hooks are appended to the stock UI scripts by the engine hook
system (MODS.LUA concatenates /hook/<path> onto the end of the stock
script), so the tests below concatenate each hook onto a structural
model of the stock file and load ONE chunk - the same mechanism. The
models mirror the facts verified in the FAF source (f643861):

* ``mapselect.lua`` - ``RefreshOptions`` (747-792) rebuilds the drawn
  ``Options`` list from ``OptionSource[1..4]`` without key dedup and
  DRAWS inside the stock body (``OptionContainer:CalcVisible()`` at
  :790, reached from ``PreloadMap`` :415 on every map hover);
  ``SetupOptionsPanel`` (794+) creates a fresh ``OptionContainer``
  (:799) and calls ``RefreshOptions(true)`` (:806) without drawing.

* ``lobby.lua`` - ``formattedOptions``/``nonDefaultFormattedOptions``
  are file-scope locals reassigned per refresh (:179-180, :4651-4652);
  ``RefreshOptionDisplayData`` (:4644-4825) merges the lobbyoptions
  module lists plus ``scenarioInfo.options`` without dedup across
  groups and draws inside the stock body
  (``GUI.OptionContainer:CalcVisible()`` at :4824); ``GUI`` is a
  file-scope local that is ``false`` between lobbies (:286, :1952).

The core assertion everywhere: the DRAWN list is already deduped even
though the draw happens inside the stock body - that is the v64
guarantee the v61-v63 source normalization could not provide alone.
"""
import unittest
from pathlib import Path

from lupa import LuaError, LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / 'Campaign_AI_Overhaul' / 'hook'
MAPSELECT_HOOK = (HOOKS / 'lua' / 'ui' / 'dialogs' / 'mapselect.lua').read_text(encoding='utf-8')
LOBBY_HOOK = (HOOKS / 'lua' / 'ui' / 'lobby' / 'lobby.lua').read_text(encoding='utf-8')

REVENGE = 'CAIO:OPT Revenge batches per lost attack squad'

MAPSELECT_MODEL = '''
-- Structural model of the stock /lua/ui/dialogs/mapselect.lua.
local Options = {}
local OptionSource = {}
local OptionContainer = nil
local changedOptions = {}

stockBodyRuns = 0
drawLog = {}

function RefreshOptions(skipRefresh)
    stockBodyRuns = stockBodyRuns + 1
    Options = {}
    for _, source in pairs(OptionSource or {}) do
        table.insert(Options, {type = 'title', text = source.title})
        for _, optData in ipairs(source.options or {}) do
            table.insert(Options, {type = 'option', text = optData.label, data = optData})
        end
    end
    if (not skipRefresh) and OptionContainer then
        OptionContainer:CalcVisible()
    end
end

function SetupOptionsPanel(parent, curOptions)
    OptionContainer = {
        CalcVisible = function(self)
            local labels = {}
            for _, row in ipairs(Options) do
                if row.type == 'option' then
                    table.insert(labels, row.data.label)
                end
            end
            table.insert(drawLog, labels)
        end
    }
    RefreshOptions(true)  -- stock mapselect.lua:806
end

function installSources(list)
    OptionSource = list
end

function breakSources()
    OptionSource = {5}  -- the stock body errors while rebuilding Options
end

function drawnLabels()
    local copy = {}
    for _, v in ipairs(drawLog[#drawLog] or {}) do
        table.insert(copy, v)
    end
    return copy
end

function currentOptionLabels()
    local labels = {}
    for _, row in ipairs(Options) do
        if row.type == 'option' then
            table.insert(labels, row.data.label)
        end
    end
    return labels
end
'''

LOBBY_MODEL = '''
-- Structural model of the stock /lua/ui/lobby/lobby.lua option display.
local formattedOptions = {}
local nonDefaultFormattedOptions = {}
local GUI = false

lobbyModule = { globalOpts = {}, teamOptions = {}, AIOpts = {} }
function import(path)
    return lobbyModule
end

stockBodyRuns = 0
drawLog = {}

function RefreshOptionDisplayData(scenarioInfo)
    stockBodyRuns = stockBodyRuns + 1
    formattedOptions = {}
    nonDefaultFormattedOptions = {}
    local function addFrom(list)
        for _, optData in ipairs(list or {}) do
            local option = {text = optData.label}
            table.insert(formattedOptions, option)
            table.insert(nonDefaultFormattedOptions, option)
        end
    end
    addFrom(lobbyModule.globalOpts)
    addFrom(lobbyModule.teamOptions)
    addFrom(lobbyModule.AIOpts)
    if type(scenarioInfo) == 'table' then
        addFrom(scenarioInfo.options)
    end
    if type(GUI) == 'table' and type(GUI.OptionContainer) == 'table' then
        GUI.OptionContainer:CalcVisible()
    end
end

function createLobbyGUI()
    GUI = { OptionContainer = {
        CalcVisible = function(self)
            local texts = {}
            for _, row in ipairs(formattedOptions) do
                table.insert(texts, row.text)
            end
            table.insert(drawLog, texts)
        end
    } }
end

function destroyLobbyGUI()
    GUI = false
end

function containerMarker()
    return GUI.OptionContainer.CAIODedupeInstalled
end

function breakLobbySources()
    lobbyModule = nil  -- the stock body errors while building the lists
end

function setLobbySources(globalOpts, teamOptions, AIOpts)
    lobbyModule.globalOpts = globalOpts
    lobbyModule.teamOptions = teamOptions
    lobbyModule.AIOpts = AIOpts
end

function drawnTexts()
    local copy = {}
    for _, v in ipairs(drawLog[#drawLog] or {}) do
        table.insert(copy, v)
    end
    return copy
end

function currentFormattedTexts()
    local texts = {}
    for _, row in ipairs(formattedOptions) do
        table.insert(texts, row.text)
    end
    return texts
end

function currentNonDefaultTexts()
    local texts = {}
    for _, row in ipairs(nonDefaultFormattedOptions) do
        table.insert(texts, row.text)
    end
    return texts
end

function sourceKeyedRows()
    local n = 0
    for _, o in ipairs(lobbyModule.AIOpts) do
        if type(o) == 'table' and o.key ~= nil then n = n + 1 end
    end
    return n
end

function sourceKeylessStrays()
    local n = 0
    for _, o in ipairs(lobbyModule.AIOpts) do
        if type(o) == 'table' and o.key == nil then n = n + 1 end
    end
    return n
end
'''


def load_chunk(model, hook):
    lua = LuaRuntime()
    lua.execute('__caioLogs = {}\n'
                'function LOG(msg) table.insert(__caioLogs, tostring(msg)) end')
    lua.execute(model + '\n' + hook)
    return lua


def lua_list(values):
    return [str(v) for v in values.values()]


class MapSelectHookTests(unittest.TestCase):
    """hook/lua/ui/dialogs/mapselect.lua against the stock model."""

    def pollute(self):
        return ('{'
                "{ title = 'Game Options', options = {"
                "{ key = 'CheatMult', label = 'Cheat Multiplier',"
                " values = { {key=1, text='x2'}, {key=2, text='x4'} } } } },"
                "{ title = 'AI Options', options = {"
                "{ key = 'CoopAttackPressureRevenge', label = REVENGE_LABEL, default = 1,"
                " values = { {key=0, text='0'}, {key=1, text='1'}, {key=2, text='2'} } },"
                "{ key = 'CoopAttackPressureRevenge', label = REVENGE_LABEL },"
                "{ key = 'CoopAttackPressureRevenge', label = REVENGE_LABEL },"
                "{ label = REVENGE_LABEL },"
                "{ key = 'CAIODifficulty', label = 'CAIO: Difficulty', default = 1,"
                " values = { {key=1, text='1'}, {key=2, text='2'} } },"
                "{ label = 'Foreign mod option', default = 1,"
                " values = { {key=1, text='a'}, {key=2, text='b'} } },"
                "{ key = 'CoopAttackPressureRevenge', label = REVENGE_LABEL }"
                "} }"
                '}')

    def setUp(self):
        self.lua = load_chunk(MAPSELECT_MODEL, MAPSELECT_HOOK)
        self.lua.execute('REVENGE_LABEL = ' + repr(REVENGE).replace("'", '"'))

    def test_draw_inside_the_stock_body_is_already_deduped(self):
        self.lua.eval('installSources')(self.lua.eval(self.pollute()))
        self.lua.eval('SetupOptionsPanel')()
        self.lua.eval('RefreshOptions')(False)
        # 4 keyed Revenge rows + 1 keyless stray + a foreign keyless row:
        # every label drawn exactly once, foreign keyless row kept.
        drawn = lua_list(self.lua.eval('drawnLabels')())
        self.assertEqual(sorted(drawn),
                         sorted(['Cheat Multiplier', REVENGE, 'CAIO: Difficulty',
                                 'Foreign mod option']))
        self.assertEqual(lua_list(self.lua.eval('currentOptionLabels')()), drawn)
        # 1 run from SetupOptionsPanel's RefreshOptions(true) + 1 hover
        self.assertEqual(int(self.lua.eval('stockBodyRuns')), 2)
        self.assertEqual(len(list(self.lua.eval('drawLog').values())), 1)
        logs = [str(m) for m in self.lua.globals()['__caioLogs'].values()]
        self.assertTrue(any('[CAIO_HOOK] mapselect: dup_removed=4' in m for m in logs), logs)

    def test_repeated_map_hovers_stay_clean(self):
        self.lua.eval('installSources')(self.lua.eval(self.pollute()))
        self.lua.eval('SetupOptionsPanel')()
        for _ in range(3):
            self.lua.eval('RefreshOptions')(False)
            drawn = lua_list(self.lua.eval('drawnLabels')())
            self.assertEqual(len(drawn), 4)
            self.assertEqual(drawn.count(REVENGE), 1)
        self.assertEqual(int(self.lua.eval('stockBodyRuns')), 4)

    def test_first_open_without_hover_keeps_the_list_clean(self):
        self.lua.eval('installSources')(self.lua.eval(self.pollute()))
        self.lua.eval('SetupOptionsPanel')()
        labels = lua_list(self.lua.eval('currentOptionLabels')())
        self.assertEqual(len(labels), 4)
        self.assertEqual(labels.count(REVENGE), 1)
        self.assertEqual(len(list(self.lua.eval('drawLog').values())), 0)

    def test_stock_errors_are_not_swallowed(self):
        self.lua.eval('SetupOptionsPanel')()
        self.lua.eval('breakSources')()
        with self.assertRaises(LuaError):
            self.lua.eval('function() RefreshOptions(false) end')()
        self.assertEqual(int(self.lua.eval('stockBodyRuns')), 2)

    def test_hook_alone_is_a_noop(self):
        lua = LuaRuntime()
        lua.execute(MAPSELECT_HOOK)
        self.assertTrue(lua.eval('RefreshOptions') is None)
        self.assertTrue(lua.eval('SetupOptionsPanel') is None)


class LobbyHookTests(unittest.TestCase):
    """hook/lua/ui/lobby/lobby.lua against the stock model."""

    def setUp(self):
        self.lua = load_chunk(LOBBY_MODEL, LOBBY_HOOK)
        self.lua.execute('REVENGE_LABEL = ' + repr(REVENGE).replace("'", '"'))
        self.lua.eval('createLobbyGUI')()
        # AIOpts: 4 keyed Revenge rows + 1 keyless stray + our difficulty
        self.lua.eval('setLobbySources')(
            self.lua.eval("{ { key = 'CheatMult', label = 'Cheat Multiplier' } }"),
            self.lua.eval('{}'),
            self.lua.eval('{'
                          "{ key = 'CoopAttackPressureRevenge', label = REVENGE_LABEL },"
                          "{ key = 'CoopAttackPressureRevenge', label = REVENGE_LABEL },"
                          "{ key = 'CoopAttackPressureRevenge', label = REVENGE_LABEL },"
                          "{ key = 'CoopAttackPressureRevenge', label = REVENGE_LABEL },"
                          "{ label = REVENGE_LABEL },"
                          "{ key = 'CAIODifficulty', label = 'CAIO: Difficulty' }"
                          '}'))
        # scenarioInfo.options adds another Revenge + difficulty copy
        self.scenario = self.lua.eval('{ options = {'
                                      "{ key = 'CoopAttackPressureRevenge', label = REVENGE_LABEL },"
                                      "{ key = 'CAIODifficulty', label = 'CAIO: Difficulty' }"
                                      '} }')

    def test_draw_inside_the_stock_body_is_already_deduped(self):
        self.lua.eval('RefreshOptionDisplayData')(self.scenario)
        # 6 formatted rows -> 3 unique texts; the recorded draw is clean
        # (the draw gate ran inside the stock body, before this readback)
        drawn = lua_list(self.lua.eval('drawnTexts')())
        self.assertEqual(sorted(drawn), sorted(['Cheat Multiplier', REVENGE, 'CAIO: Difficulty']))
        self.assertEqual(lua_list(self.lua.eval('currentFormattedTexts')()), drawn)
        self.assertEqual(lua_list(self.lua.eval('currentNonDefaultTexts')()), drawn)
        # the in-place source dedup removed the keyed duplicates only
        self.assertEqual(int(self.lua.eval('sourceKeyedRows')()), 2)
        self.assertEqual(int(self.lua.eval('sourceKeylessStrays')()), 1)
        # render level removed the remaining 3 label duplicates per list
        # (Revenge keyed + stray + CAIODiff copy; the other 3 keyed
        # duplicates were already removed by the source pre-dedup)
        logs = [str(m) for m in self.lua.globals()['__caioLogs'].values()]
        self.assertTrue(any('[CAIO_HOOK] lobby: dup_removed=6' in m for m in logs), logs)
        container = self.lua.eval('containerMarker')()
        self.assertTrue(bool(container))

    def test_repeated_refreshes_stay_clean(self):
        for _ in range(3):
            self.lua.eval('RefreshOptionDisplayData')(self.scenario)
            drawn = lua_list(self.lua.eval('drawnTexts')())
            self.assertEqual(len(drawn), 3)
            self.assertEqual(drawn.count(REVENGE), 1)

    def test_nil_scenario_and_destroyed_gui_are_tolerated(self):
        self.lua.eval('destroyLobbyGUI')()
        self.lua.eval('RefreshOptionDisplayData')()
        texts = lua_list(self.lua.eval('currentFormattedTexts')())
        self.assertEqual(sorted(texts), sorted(['Cheat Multiplier', REVENGE, 'CAIO: Difficulty']))
        self.assertEqual(len(list(self.lua.eval('drawLog').values())), 0)

    def test_stock_errors_are_not_swallowed(self):
        self.lua.eval('breakLobbySources')()
        with self.assertRaises(LuaError):
            self.lua.eval('function() RefreshOptionDisplayData(nil) end')()
        self.assertEqual(int(self.lua.eval('stockBodyRuns')), 1)

    def test_hook_alone_is_a_noop(self):
        lua = LuaRuntime()
        lua.execute(LOBBY_HOOK)
        self.assertTrue(lua.eval('RefreshOptionDisplayData') is None)


if __name__ == '__main__':
    unittest.main()
