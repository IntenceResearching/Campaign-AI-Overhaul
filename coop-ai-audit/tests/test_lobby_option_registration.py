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
        # The audit lines go through LOG(); capture them for assertions.
        self.lua.execute('__caioLogs = {}\n'
                         'function LOG(msg) table.insert(__caioLogs, tostring(msg)) end')

    def stock_keys(self, index=0):
        return [str(o['key']) for o in self.stock_modules[index].AIOpts.values()]

    def logs(self):
        return self.lua.globals()['__caioLogs']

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
    def test_shared_cheats_survive_faf_launch_filter(self):
        # f643861: display dedup and owner collection are independent. A
        # disabled ancestor may report the same keys before OR after CAO.
        keys = {'CampaignAICheat': 2, 'CampaignCheatMult': '8.0', 'CampaignBuildMult': '1.5'}
        for order in [('old', 'cao'), ('cao', 'old')]:
            f = Fixture()
            owners = {}
            for uid in order:
                if uid == 'cao':
                    rows = f.import_mod('/mods/cao/lobbyoptions.lua').AIOpts.values()
                else:
                    rows = [{'key': key} for key in keys]
                for row in rows:
                    key = row['key']
                    if key not in f.stock_keys():
                        f.stock_modules[0].AIOpts[len(f.stock_keys())+1] = f.lua.table_from({'key': key})
                    owners.setdefault(key, set()).add(uid)
            for key in keys:
                self.assertEqual(f.stock_keys().count(key), 1)
            launched = {k:v for k,v in keys.items() if 'cao' in owners[k]}
            self.assertEqual(launched, keys)
            # Execute the shipped consumer of ScenarioInfo.Options with a
            # stub Buff.ApplyBuff; check values on entry, not UI labels.
            f.lua.globals().ScenarioInfo = f.lua.table_from({'Options': f.lua.table_from(launched)})
            f.lua.execute("Buffs={CheatBuildRate={Affects={BuildRate={}}}, CheatIncome={Affects={EnergyProduction={},MassProduction={}}}}; Buff={ApplyBuff=function() end}; brain={GetPlatoonUniquelyNamed=function() return {GetPlatoonUnits=function() return next,{},nil end} end}")
            f.lua.execute((ROOT / 'Campaign_AI_Overhaul/hook/lua/AI/aiutilities.lua').read_text())
            f.lua.execute('if ScenarioInfo.Options.CampaignAICheat == 2 then SetupCampaignCheat(brain,true) end')
            self.assertTrue(f.lua.eval('brain.CampaignCheatEnabled'))
            self.assertEqual(f.lua.eval('Buffs.CheatIncome.Affects.EnergyProduction.Mult'), 8)
            self.assertEqual(f.lua.eval('Buffs.CheatBuildRate.Affects.BuildRate.Mult'), 1.5)

    def test_multiple_copies_and_refreshes_add_no_duplicates(self):
        f = Fixture()
        for refresh in range(3):
            for copy in range(1, 8):
                path = '/mods/copy%d/lua/AI/LobbyOptions/lobbyoptions.lua' % copy
                # each mod copy declares ownership independently
                self.assertEqual(f.contributed(f.import_mod(path)), 16)
            keys = f.stock_keys()
            self.assertEqual(len(keys), len(set(keys)))
            self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1, refresh)
            self.assertIn('CAIOLogLevel', keys)
            self.assertEqual(len(keys), 18)  # 2 stock + 16 CAIO options

    def test_fresh_environments_per_collector_call_still_dedup(self):
        # Models a collector that runs doscript into a new environment each
        # time: the session markers cannot be shared, but the stock list is.
        f = Fixture()
        for i in range(6):
            env = f.import_mod('/mods/copy/lua/AI/LobbyOptions/lobbyoptions.lua',
                               fresh_env=True)
            self.assertEqual(f.contributed(env), 16)
        keys = f.stock_keys()
        self.assertEqual(len(keys), 18)
        self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1)

    def test_both_lobbyoptions_path_spellings_get_one_copy_each(self):
        f = Fixture(case_sensitive_cache=True)
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        for index in range(2):
            keys = f.stock_keys(index)
            self.assertEqual(len(keys), len(set(keys)), index)
            self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1, index)

    def test_existing_keys_are_not_replaced_or_duplicated(self):
        f = Fixture(stock_keys=['CheatMult', 'CoopFactoryEngineerAssist'])
        before_other = dict(f.stock_modules[0].AIOpts[1])
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        keys = f.stock_keys()
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1)
        # Foreign keys stay untouched...
        self.assertEqual(dict(f.stock_modules[0].AIOpts[1]), before_other)
        # ...but a bare-key row under OUR key (no values/label/default)
        # cannot render in the dialog; v61 kept it untouched (the blank
        # row bug), the repair now restores the canonical definition in
        # place - same slot, still exactly one row.
        assist = f.stock_modules[0].AIOpts[2]
        self.assertEqual(str(assist['label']),
                         'CAIO:OPT Bonus factory engineers per factory')
        self.assertEqual(int(assist['default']), 3)
        self.assertEqual(len(assist['values']), 9)
        self.assertEqual(int(assist['values'][1]['key']), 0)

    def test_assist_option_definition_survives_in_the_stock_list(self):
        f = Fixture()
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        opts = {str(o['key']): o for o in f.stock_modules[0].AIOpts.values()}
        assist = opts['CoopFactoryEngineerAssist']
        self.assertEqual(str(assist['label']),
                         'CAIO:OPT Bonus factory engineers per factory')
        self.assertEqual(int(assist['default']), 3)
        self.assertEqual(int(assist['values'][1]['key']), 0)
        self.assertEqual(len(assist['values']), 9)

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
        self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1)
        self.assertEqual(len(keys), len(set(keys)))

    def test_no_stock_list_at_all_still_yields_a_valid_list(self):
        # Plain VM (e.g. static tests / an unusual lobby build): no import()
        # and no stock module. The fail-safe full list must be returned.
        lua = LuaRuntime()
        lua.execute(SRC)
        self.assertGreater(lua.eval('#AIOpts'), 0)
        keys = [str(o['key']) for o in lua.globals().AIOpts.values()]
        self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1)


class StockDedupeTests(unittest.TestCase):
    """v63: remove duplicate rows already sitting in the stock list.

    v61/v62 only avoided ADDING a key: a stock list polluted earlier in
    the same UI session (7 Revenge rows on the owner screenshot) passed
    allKeysPresent(), the file returned {} and the dialog kept rendering
    every copy.
    """

    def pollute(self, fixture, index=0, rows=5):
        parts = ["{key='CheatMult'}",
                 "{key='CoopFactoryEngineerAssist', label='EXISTING'}"]
        parts += ["{key='CoopFactoryEngineerAssist'}"] * (rows - 1)
        fixture.stock_modules[index].AIOpts = fixture.lua.eval('{' + ','.join(parts) + '}')

    def test_screenshot_pattern_is_cleaned_first_entry_wins(self):
        f = Fixture()
        self.pollute(f)
        self.assertEqual(f.stock_keys().count('CoopFactoryEngineerAssist'), 5)
        env = f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        keys = f.stock_keys()
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1)
        self.assertEqual(len(keys), 17)  # 1 stock + 16 CAIO options
        self.assertIn('CAIOTraceMode', keys)
        self.assertEqual(f.contributed(env), 16)
        self.assertEqual(str(f.stock_modules[0].AIOpts[2]['label']), 'EXISTING')

    def test_both_path_spellings_are_cleaned(self):
        f = Fixture(case_sensitive_cache=True)
        self.pollute(f, 0)
        self.pollute(f, 1, rows=4)
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        for index in range(2):
            keys = f.stock_keys(index)
            self.assertEqual(len(keys), len(set(keys)), index)
            self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1, index)

    def test_repeated_copies_and_refreshes_stay_clean(self):
        f = Fixture()
        self.pollute(f, rows=7)
        for refresh in range(3):
            for copy in range(1, 5):
                path = '/mods/copy%d/lua/AI/LobbyOptions/lobbyoptions.lua' % copy
                self.assertEqual(f.contributed(f.import_mod(path)), 16)
            keys = f.stock_keys()
            self.assertEqual(len(keys), len(set(keys)), refresh)
            self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1, refresh)
            self.assertEqual(len(keys), 17, refresh)

    def test_frozen_module_never_breaks_or_repeats_rows(self):
        lua = LuaRuntime()
        lua.execute(r"""
            __frozen = setmetatable({}, {__newindex = function() error('frozen') end})
            __opts = {{key='CheatMult'}, {key='CoopFactoryEngineerAssist'},
                      {key='CoopFactoryEngineerAssist'}, {key='CoopFactoryEngineerAssist'}}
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
            self.assertLessEqual(keys.count('CoopFactoryEngineerAssist'), 1)
            if previous is None:
                self.assertGreater(len(keys), 0)  # fail-safe full list
            previous = keys
        stock = [str(o['key']) for o in lua.eval('__opts').values()]
        self.assertEqual(len(stock), len(set(stock)))
        self.assertEqual(stock.count('CoopFactoryEngineerAssist'), 1)

    def test_shipped_file_normalizes_before_deciding(self):
        self.assertIn('local function dedupeStockOpts(', SRC)
        self.assertIn('local function noDuplicateKeys(', SRC)
        self.assertIn('pcall(dedupeStockOpts, stockOpts)', SRC)
        self.assertIn('and noDuplicateKeys(stockOpts) then', SRC)
        # v64: identity for any non-nil key, stray label-only copies of
        # our own options removed, bounded audit lines through LOG().
        self.assertIn('local function optionIdentity(', SRC)
        self.assertIn('registeredLabels[option.label] = true', SRC)
        self.assertIn("LOG('[CAIO_LOBBY] ' .. message)", SRC)
        self.assertIn("registeredCount .. '/' .. registeredCount", SRC)
        # Foreign-row repair: canonical map, renderability shape check,
        # and the extended audit line.
        self.assertIn('local function rowValuesUsable(', SRC)
        self.assertIn('canonicalByIdentity[identity]', SRC)
        self.assertIn("', invalid_first_replaced='", SRC)
        self.assertIn("', values_repaired='", SRC)
        # Dialog-time re-clean installed on the map-select render entry.
        self.assertIn('local function installMapselectCleaner(', SRC)
        self.assertIn("import('/lua/ui/dialogs/mapselect.lua')", SRC)
        self.assertIn('CAIODedupeInstalled', SRC)
        self.assertIn('dialog-time normalized stock list:', SRC)


class SourceNormalizationTests(unittest.TestCase):
    """v64: the normalizer covers every key type and stray label copies.

    v63 compared only `type(option.key) == 'string'`, so a stock list
    polluted with repeated numeric-key rows passed noDuplicateKeys() and
    kept rendering, and keyless stray copies of our labels (the empty
    combo rows on the owner's screenshots) were never touched.
    """

    def test_numeric_key_duplicates_are_removed_string_and_number_distinct(self):
        f = Fixture()
        f.stock_modules[0].AIOpts = f.lua.eval(
            "{ {key='CheatMult'}, {key=1}, {key=1}, {key='1'}, {key=2}, {key=2} }")
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        dup, keys = f.lua.eval('''
            function(t)
                local seen, dup, ids = {}, 0, {}
                for _, o in ipairs(t) do
                    if type(o) == 'table' and o.key ~= nil then
                        local id = type(o.key) .. ':' .. tostring(o.key)
                        if seen[id] then dup = dup + 1 else seen[id] = true end
                        table.insert(ids, id)
                    end
                end
                return dup, ids
            end
        ''')(f.stock_modules[0].AIOpts)
        self.assertEqual(int(dup), 0)
        ids = [str(k) for k in keys.values()]
        # first entry wins; the string '1' and the number 1 stay distinct
        self.assertEqual(ids.count('number:1'), 1)
        self.assertEqual(ids.count('string:1'), 1)
        self.assertEqual(ids.count('number:2'), 1)

    def test_keyless_stray_copies_of_our_labels_are_removed_foreign_kept(self):
        f = Fixture()
        parts = ["{key='CheatMult'}",
                 "{label='CAIO:OPT Bonus factory engineers per factory'}",
                 "{label='Foreign mod option'}"]
        f.stock_modules[0].AIOpts = f.lua.eval('{' + ','.join(parts) + '}')
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        keys = f.stock_keys()
        self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1)
        n, keylessOurs = f.lua.eval('''
            function(t)
                local n, keylessOurs = 0, 0
                for _, o in ipairs(t) do
                    n = n + 1
                    if type(o) == 'table' and o.key == nil
                        and o.label == 'CAIO:OPT Bonus factory engineers per factory' then
                        keylessOurs = keylessOurs + 1
                    end
                end
                return n, keylessOurs
            end
        ''')(f.stock_modules[0].AIOpts)
        self.assertEqual(int(keylessOurs), 0)   # stray label-only copy removed
        self.assertEqual(int(n), 18)            # CheatMult + foreign keyless + 16 CAIO

    def test_first_wins_keeps_the_full_assist_definition(self):
        f = Fixture()
        parts = ["{key='CoopFactoryEngineerAssist', "
                 "label='CAIO:OPT Bonus factory engineers per factory', default=1, "
                 "values={ {key=0, text='0'}, {key=1, text='1'}, {key=2, text='2'} }}"]
        parts += ["{key='CoopFactoryEngineerAssist'}"] * 2
        f.stock_modules[0].AIOpts = f.lua.eval('{' + ','.join(parts) + '}')
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        keys = f.stock_keys()
        self.assertEqual(keys.count('CoopFactoryEngineerAssist'), 1)
        assist = f.lua.eval('''
            function(t)
                for _, o in ipairs(t) do
                    if type(o) == 'table' and o.key == 'CoopFactoryEngineerAssist' then
                        return o
                    end
                end
                return nil
            end
        ''')(f.stock_modules[0].AIOpts)
        # the degraded later copies never overwrite the first definition
        self.assertEqual(str(assist['label']),
                         'CAIO:OPT Bonus factory engineers per factory')
        self.assertEqual(int(assist['default']), 1)
        self.assertEqual(len(assist['values']), 3)

    def test_audit_log_reports_registration_and_removals(self):
        f = Fixture()
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        logs = [str(m) for m in f.logs().values()]
        self.assertTrue(any('registered: caio_keys=16/16' in m for m in logs), logs)

        polluted = Fixture()
        # 5 Revenge rows: 4 duplicates of the first (screenshot pattern)
        polluted.stock_modules[0].AIOpts = polluted.lua.eval('{'
            + "{key='CheatMult'}, {key='CoopFactoryEngineerAssist', label='EXISTING'},"
            + "{key='CoopFactoryEngineerAssist'}," * 4 + '}')
        polluted.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        logs = [str(m) for m in polluted.logs().values()]
        self.assertTrue(any('[CAIO_LOBBY]' in m and 'dup_removed=4' in m for m in logs), logs)
        self.assertTrue(any('caio_keys=16/16' in m for m in logs), logs)


class ForeignRowRepairTests(unittest.TestCase):
    """Unusable foreign rows under CAIO keys: prefer usable, else repair.

    The stock collector imports LobbyOptions.lua from EVERY mod on disk
    (map order, selected or not). A foreign chunk can therefore leave a
    row under a CAIO key in the stock list before this file runs: bare
    key only, textless values, or an out-of-range default. v63/v64
    dedupe kept such a row (first wins) and deleted the canonical copy
    as a duplicate - the dialog then renders a blank row whose combo
    opens on nothing. Now a later usable copy wins the slot, and a lone
    unusable survivor is repaired from the canonical definition.
    """

    ASSIST = 'CoopFactoryEngineerAssist'
    CANONICAL_LABEL = 'CAIO:OPT Bonus factory engineers per factory'

    def assist_row(self, f):
        return f.lua.eval('''
            function(t)
                for _, o in ipairs(t) do
                    if type(o) == 'table' and o.key == 'CoopFactoryEngineerAssist' then
                        return o
                    end
                end
                return nil
            end
        ''')(f.stock_modules[0].AIOpts)

    def usable_foreign_def(self, label='FOREIGN FULL'):
        values = ', '.join("{key=%d, text='%d'}" % (i, i) for i in range(9))
        return ("{key='CoopFactoryEngineerAssist', label='" + label
                + "', default=1, values={" + values + "}}")

    def test_broken_first_row_loses_to_later_usable_copy(self):
        f = Fixture()
        f.stock_modules[0].AIOpts = f.lua.eval(
            "{ {key='CheatMult'}, {key='CoopFactoryEngineerAssist'}, "
            + self.usable_foreign_def() + " }")
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        keys = f.stock_keys()
        self.assertEqual(keys.count(self.ASSIST), 1)
        self.assertEqual(len(keys), 17)  # 1 stock + 16 CAIO options
        row = self.assist_row(f)
        self.assertEqual(str(row['label']), 'FOREIGN FULL')
        self.assertEqual(len(row['values']), 9)
        logs = [str(m) for m in f.logs().values()]
        self.assertTrue(any('invalid_first_replaced=1' in m for m in logs), logs)

    def test_broken_only_row_is_repaired_from_canonical(self):
        f = Fixture()
        f.stock_modules[0].AIOpts = f.lua.eval(
            "{ {key='CheatMult'}, {key='CoopFactoryEngineerAssist'} }")
        env = f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        keys = f.stock_keys()
        self.assertEqual(keys.count(self.ASSIST), 1)
        self.assertEqual(len(keys), 17)
        row = self.assist_row(f)
        self.assertEqual(str(row['label']), self.CANONICAL_LABEL)
        self.assertEqual(int(row['default']), 3)
        self.assertEqual(len(row['values']), 9)
        self.assertEqual(int(row['values'][1]['key']), 0)
        self.assertEqual(str(row['values'][1]['text']), 'Disabled (0)')
        self.assertEqual(f.contributed(env), 16)
        logs = [str(m) for m in f.logs().values()]
        self.assertTrue(any('values_repaired=1' in m for m in logs), logs)

    def test_textless_values_are_repaired(self):
        f = Fixture()
        values = ', '.join('{key=%d}' % i for i in range(9))
        f.stock_modules[0].AIOpts = f.lua.eval(
            "{ {key='CoopFactoryEngineerAssist', label='"
            + self.CANONICAL_LABEL + "', default=1, values={"
            + values + "}} }")
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        row = self.assist_row(f)
        self.assertEqual(len(row['values']), 9)
        self.assertEqual(str(row['values'][2]['text']), '1 per factory')
        logs = [str(m) for m in f.logs().values()]
        self.assertTrue(any('values_repaired=1' in m for m in logs), logs)

    def test_out_of_range_default_is_repaired(self):
        f = Fixture()
        values = ', '.join("{key=%d, text='%d'}" % (i, i) for i in range(9))
        f.stock_modules[0].AIOpts = f.lua.eval(
            "{ {key='CoopFactoryEngineerAssist', default=99, values={"
            + values + "}} }")
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        row = self.assist_row(f)
        self.assertEqual(int(row['default']), 3)
        self.assertEqual(len(row['values']), 9)
        logs = [str(m) for m in f.logs().values()]
        self.assertTrue(any('values_repaired=1' in m for m in logs), logs)

    def test_usable_foreign_row_is_never_rewritten(self):
        # A shape-valid foreign definition (even a shorter one) is the
        # owner's lobby to keep: repair must not clobber usable rows.
        f = Fixture()
        f.stock_modules[0].AIOpts = f.lua.eval(
            "{ {key='CoopFactoryEngineerAssist', label='FOREIGN SHORT', "
            "default=2, values={ {key=0, text='0'}, {key=1, text='1'} }} }")
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        row = self.assist_row(f)
        self.assertEqual(str(row['label']), 'FOREIGN SHORT')
        self.assertEqual(int(row['default']), 2)
        self.assertEqual(len(row['values']), 2)
        logs = [str(m) for m in f.logs().values()]
        self.assertFalse(any('values_repaired' in m for m in logs), logs)


class MapselectCleanerTests(unittest.TestCase):
    """v67: rows appended AFTER our chunk are cleaned at draw time.

    Owner log 28349901 on v66: clean 16/16 registration (no
    `normalized` line) yet seven blank Revenge rows in the dialog. A
    LobbyOptions chunk executing after ours in the collector's map
    order appends rows to the shared stock list directly; the one-shot
    layer-A normalization cannot see them. The fix installs the same
    normalization on mapselect.RefreshOptions from this chunk (layer-B
    UI hooks do not mount for a game mod): every redraw re-normalizes
    before the stock body builds its rows.
    """

    ASSIST = 'CoopFactoryEngineerAssist'

    def make_fixture_with_mapselect(self):
        f = Fixture()
        ms = f.lua.eval("import('/lua/ui/dialogs/mapselect.lua')")
        # Structural model of the stock RefreshOptions: rebuild the
        # Revenge rows from the shared stock list and report their count.
        f.lua.eval('''
            function(ms)
                ms.Rows = {}
                ms.RefreshOptions = function(skipRefresh)
                    local src = import('/lua/ui/lobby/lobbyoptions.lua').AIOpts
                    local rows = {}
                    for _, o in ipairs(src) do
                        if o.key == 'CoopFactoryEngineerAssist' then
                            table.insert(rows, o)
                        end
                    end
                    ms.Rows = rows
                    return #rows
                end
            end
        ''')(ms)
        return f, ms

    def pollute_after_registration(self, f):
        f.lua.eval('''
            function(t)
                for i = 1, 3 do
                    table.insert(t, {key='CoopFactoryEngineerAssist',
                        label='CAIO:OPT Bonus factory engineers per factory',
                        default=1,
                        values={{key=0}, {key=1}, {key=2}}})
                end
            end
        ''')(f.stock_modules[0].AIOpts)

    def test_post_registration_pollution_is_cleaned_at_draw_time(self):
        f, ms = self.make_fixture_with_mapselect()
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        self.assertTrue(bool(f.lua.eval("import('/lua/ui/dialogs/mapselect.lua')"
                                        ".CAIODedupeInstalled")))
        self.pollute_after_registration(f)
        self.assertEqual(f.stock_keys().count(self.ASSIST), 4)
        drawn = f.lua.eval("import('/lua/ui/dialogs/mapselect.lua')"
                           ".RefreshOptions(true)")
        self.assertEqual(int(drawn), 1)
        self.assertEqual(f.stock_keys().count(self.ASSIST), 1)
        self.assertEqual(len(f.stock_keys()), 18)
        row = f.lua.eval('''
            function(t)
                for _, o in ipairs(t) do
                    if type(o) == 'table' and o.key == 'CoopFactoryEngineerAssist' then
                        return o
                    end
                end
                return nil
            end
        ''')(f.stock_modules[0].AIOpts)
        self.assertEqual(len(row['values']), 9)
        logs = [str(m) for m in f.logs().values()]
        self.assertTrue(any('dialog-time normalized stock list:' in m for m in logs), logs)
        # a second draw stays clean and does not re-log a normalization
        drawn = f.lua.eval("import('/lua/ui/dialogs/mapselect.lua')"
                           ".RefreshOptions(false)")
        self.assertEqual(int(drawn), 1)

    def test_foreign_key_textless_pollution_is_cleaned_by_label(self):
        # Owner log 28349970 (v69): clean 16/16 registration, dialog
        # still drew seven Revenge rows and mapselect SetTextLine
        # failed 70x on LOCF(nil) - the polluter copies carry our
        # label under FOREIGN keys with textless values, so key dedupe
        # cannot see them. The label pass must remove the unusable
        # ones; a usable foreign-key row stays untouched.
        f, ms = self.make_fixture_with_mapselect()
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        f.lua.eval('''
            function(t)
                for i = 1, 3 do
                    table.insert(t, {key='ForeignAssist' .. i,
                        label='CAIO:OPT Bonus factory engineers per factory',
                        default=1,
                        values={{key=0}, {key=1}}})
                end
                table.insert(t, {key='ForeignUsableAssist',
                    label='CAIO:OPT Bonus factory engineers per factory',
                    default=1,
                    values={{key=0, text='0'}, {key=1, text='1'}}})
            end
        ''')(f.stock_modules[0].AIOpts)
        f.lua.eval("import('/lua/ui/dialogs/mapselect.lua').RefreshOptions(true)")
        keys = f.stock_keys()
        self.assertEqual(keys.count(self.ASSIST), 1)
        for i in (1, 2, 3):
            self.assertNotIn('ForeignAssist%d' % i, keys)
        self.assertIn('ForeignUsableAssist', keys)
        logs = [str(m) for m in f.logs().values()]
        self.assertTrue(any('mapselect cleaner installed' in m for m in logs), logs)
        self.assertTrue(any('label_dup_removed=3' in m for m in logs), logs)

    def test_cleaner_installs_once_across_reimports(self):
        f, ms = self.make_fixture_with_mapselect()
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        f.lua.execute("__wrapped = import('/lua/ui/dialogs/mapselect.lua')"
                      ".RefreshOptions")
        f.import_mod('/mods/campaign_ai_overhaul/lua/AI/LobbyOptions/lobbyoptions.lua')
        # identity compared inside Lua (lupa proxies differ per access)
        same = f.lua.eval("import('/lua/ui/dialogs/mapselect.lua')"
                          ".RefreshOptions == __wrapped")
        self.assertTrue(bool(same))


if __name__ == '__main__':
    unittest.main()
