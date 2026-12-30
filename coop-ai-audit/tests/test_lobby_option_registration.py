"""Lobby option registration: no duplicate rows, ever (v61 fix).

Simulates the FAF `import()` module cache (`__modules`, lowercased paths,
module environments with `__index = _G`) and the two known option
collectors:

* legacy `lobby.lua: ImportModAIOptions` merges each mod copy's
  `lobbyoptions.lua` `AIOpts` into the stock `lobbyOptions.AIOpts` list;
  `RefreshOptionDisplayData` re-reads that list (possibly under the other
  path spelling);

* the custom lobby's `optionutil.LoadModOptions` reads each selected mod's
  `AIOpts`, while `GetLobbyOptions` reads the stock list.

The owner's screenshots (`evidence/lobby-duplicate-revenge-*.png`) show one
CAIO option repeated 4-7 times with empty values. The tests below keep the
stock list free of duplicate keys under multiple copies, repeated refreshes
and both path spellings, while preserving the v60 fail-safe property.
"""
import unittest
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
SRC = (ROOT / 'Campaign_AI_Overhaul' / 'lua' / 'AI' / 'LobbyOptions' /
       'LobbyOptions.lua').read_text(encoding='utf-8')

IMPORT_MODEL = '''
__modules = {}
__module_metatable = {__index = _G}
function import(name)
    name = string.lower(name)
    if __modules[name] then return __modules[name] end
    local m = setmetatable({import = import}, __module_metatable)
    __modules[name] = m
    return m
end
'''


class Fixture:
    """One Lua VM with an import cache and a stock lobbyOptions module."""

    def __init__(self, case_sensitive_cache=False, stock_keys=None):
        self.lua = LuaRuntime()
        if case_sensitive_cache:
            self.lua.execute('''
                __mods = {}
                function import(name)
                    if __mods[name] then return __mods[name] end
                    local m = setmetatable({import = import}, {__index = _G})
                    __mods[name] = m
                    return m
                end
            ''')
        else:
            self.lua.execute(IMPORT_MODEL)
        self.stock_paths = (['/lua/ui/lobby/lobbyOptions.lua']
                            if not case_sensitive_cache else
                            ['/lua/ui/lobby/lobbyOptions.lua',
                             '/lua/ui/lobby/lobbyoptions.lua'])
        self.stock_modules = [self.lua.eval("import('%s')" % p) for p in self.stock_paths]
        keys = stock_keys or ['CheatMult', 'BuildMult']
        for i, module in enumerate(self.stock_modules):
            module.AIOpts = self.lua.eval('{%s}' % ','.join(
                '{key="%s"}' % k for k in (keys if i == 0 else keys[:1])))
        self.load = self.lua.eval('load')
        self.length = self.lua.eval('function(t) return #t end')

    def stock_keys(self, index=0):
        return [str(o['key']) for o in self.stock_modules[index].AIOpts.values()]

    def import_mod(self, path, fresh_env=False):
        """Load the mod options file as `import()` would for one mod copy."""
        if fresh_env:
            env = self.lua.eval('setmetatable({import = import}, {__index = _G})')
        else:
            env = self.lua.eval("import('%s')" % path)
        self.load(SRC, path, 't', env)()
        return env

    def contributed(self, env):
        return self.length(env.AIOpts)


class RegistrationTests(unittest.TestCase):
    def test_multiple_copies_and_refreshes_add_no_duplicates(self):
        f = Fixture()
        for refresh in range(3):
            for copy in range(1, 8):
                path = '/mods/copy%d/lua/AI/LobbyOptions/lobbyoptions.lua' % copy
                # even a collector with no key dedup appends nothing
                self.assertEqual(f.contributed(f.import_mod(path)), 0)
            keys = f.stock_keys()
            self.assertEqual(len(keys), len(set(keys)))
            self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1, refresh)
            self.assertIn('CAIOLogLevel', keys)
            self.assertEqual(len(keys), 20)  # 2 stock + 18 CAIO options

    def test_fresh_environments_per_collector_call_still_dedup(self):
        # Models a collector that runs doscript into a new environment each
        # time: the session markers cannot be shared, but the stock list is.
        f = Fixture()
        for i in range(6):
            env = f.import_mod('/mods/copy/lua/AI/LobbyOptions/lobbyoptions.lua',
                               fresh_env=True)
            self.assertEqual(f.contributed(env), 0)
        keys = f.stock_keys()
        self.assertEqual(len(keys), 20)
        self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1)

    def test_both_lobbyoptions_path_spellings_get_one_copy_each(self):
        f = Fixture(case_sensitive_cache=True)
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        for index in range(2):
            keys = f.stock_keys(index)
            self.assertEqual(len(keys), len(set(keys)), index)
            self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1, index)

    def test_existing_keys_are_not_replaced_or_duplicated(self):
        f = Fixture(stock_keys=['CheatMult', 'CoopAttackPressureRevenge'])
        before = dict(f.stock_modules[0].AIOpts[2])
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        keys = f.stock_keys()
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1)
        # first wins: the collector's own entry stays untouched
        self.assertEqual(dict(f.stock_modules[0].AIOpts[2]), before)

    def test_revenge_option_definition_survives_in_the_stock_list(self):
        f = Fixture()
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        opts = {str(o['key']): o for o in f.stock_modules[0].AIOpts.values()}
        revenge = opts['CoopAttackPressureRevenge']
        self.assertEqual(str(revenge['label']),
                         'CAIO:OPT Revenge batches per lost attack squad')
        self.assertEqual(int(revenge['default']), 1)
        self.assertEqual(int(revenge['values'][1]['key']), 0)
        self.assertEqual(len(revenge['values']), 11)

    def test_frozen_stock_module_keeps_the_full_fail_safe_list(self):
        # v59 black-screen regression: foreign frozen tables may never abort
        # the options file nor hide the only copy of the option list.
        lua = LuaRuntime()
        lua.execute('''
            __frozen = setmetatable({}, {__newindex = function() error('frozen') end})
            __env = setmetatable({AIOpts = {}},
                {__newindex = function(t, k, v) error('frozen') end})
            ScenarioInfo = __frozen
            import = function(path) return __env end
        ''')
        lua.execute(SRC)
        self.assertGreater(lua.eval('#AIOpts'), 0)
        keys = [str(o['key']) for o in lua.globals().AIOpts.values()]
        self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1)
        self.assertEqual(len(keys), len(set(keys)))

    def test_no_stock_list_at_all_still_yields_a_valid_list(self):
        # Plain VM (e.g. static tests / an unusual lobby build): no import()
        # and no stock module. The fail-safe full list must be returned.
        lua = LuaRuntime()
        lua.execute(SRC)
        self.assertGreater(lua.eval('#AIOpts'), 0)
        keys = [str(o['key']) for o in lua.globals().AIOpts.values()]
        self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1)


class StockDedupeTests(unittest.TestCase):
    """v63: remove duplicate rows already sitting in the stock list.

    v61/v62 only avoided ADDING a key: a stock list polluted earlier in
    the same UI session (7 Revenge rows on the owner screenshot) passed
    allKeysPresent(), the file returned {} and the dialog kept rendering
    every copy.
    """

    def pollute(self, fixture, index=0, rows=5):
        parts = ["{key='CheatMult'}",
                 "{key='CoopAttackPressureRevenge', label='EXISTING'}"]
        parts += ["{key='CoopAttackPressureRevenge'}"] * (rows - 1)
        fixture.stock_modules[index].AIOpts = fixture.lua.eval('{' + ','.join(parts) + '}')

    def test_screenshot_pattern_is_cleaned_first_entry_wins(self):
        f = Fixture()
        self.pollute(f)
        self.assertEqual(f.stock_keys().count('CoopAttackPressureRevenge'), 5)
        env = f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        keys = f.stock_keys()
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1)
        self.assertEqual(len(keys), 19)  # 1 stock + 18 CAIO options
        self.assertIn('CAIOTraceMode', keys)
        self.assertEqual(f.contributed(env), 0)
        self.assertEqual(str(f.stock_modules[0].AIOpts[2]['label']), 'EXISTING')

    def test_both_path_spellings_are_cleaned(self):
        f = Fixture(case_sensitive_cache=True)
        self.pollute(f, 0)
        self.pollute(f, 1, rows=4)
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        for index in range(2):
            keys = f.stock_keys(index)
            self.assertEqual(len(keys), len(set(keys)), index)
            self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1, index)

    def test_repeated_copies_and_refreshes_stay_clean(self):
        f = Fixture()
        self.pollute(f, rows=7)
        for refresh in range(3):
            for copy in range(1, 5):
                path = '/mods/copy%d/lua/AI/LobbyOptions/lobbyoptions.lua' % copy
                self.assertEqual(f.contributed(f.import_mod(path)), 0)
            keys = f.stock_keys()
            self.assertEqual(len(keys), len(set(keys)), refresh)
            self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1, refresh)
            self.assertEqual(len(keys), 19, refresh)

    def test_frozen_module_never_breaks_or_repeats_rows(self):
        lua = LuaRuntime()
        lua.execute(r"""
            __frozen = setmetatable({}, {__newindex = function() error('frozen') end})
            __opts = {{key='CheatMult'}, {key='CoopAttackPressureRevenge'},
                      {key='CoopAttackPressureRevenge'}, {key='CoopAttackPressureRevenge'}}
            __locked = setmetatable({},
                {__index = function(t, k) if k == 'AIOpts' then return __opts end end,
                 __newindex = function() error('frozen module') end})
            import = function(path) return __locked end
            ScenarioInfo = __frozen
        """)
        previous = None
        for _ in range(3):
            lua.execute(SRC)
            keys = [str(o['key']) for o in lua.globals().AIOpts.values()]
            self.assertEqual(len(keys), len(set(keys)))
            self.assertLessEqual(keys.count('CoopAttackPressureRevenge'), 1)
            if previous is None:
                self.assertGreater(len(keys), 0)  # fail-safe full list
            previous = keys
        stock = [str(o['key']) for o in lua.eval('__opts').values()]
        self.assertEqual(len(stock), len(set(stock)))
        self.assertEqual(stock.count('CoopAttackPressureRevenge'), 1)

    def test_shipped_file_normalizes_before_deciding(self):
        self.assertIn('local function dedupeStockOpts(', SRC)
        self.assertIn('local function noDuplicateKeys(', SRC)
        self.assertIn('pcall(dedupeStockOpts, stockOpts)', SRC)
        self.assertIn('and noDuplicateKeys(stockOpts) then', SRC)


if __name__ == '__main__':
    unittest.main()
