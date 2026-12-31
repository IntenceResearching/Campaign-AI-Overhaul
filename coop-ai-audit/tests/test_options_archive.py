"""OPTIONS1.0 v37: lobby families, difficulty resolution, log gates, archive build."""
import hashlib
import importlib.util
import io
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'
V36 = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v36.zip'
V37 = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v37.zip'

EXPECTED_V36_SHA = '707a813bf6213185ade147aa6b002ea76bc69bf9e7c0da90217dfe68a9b69b1f'


def menu():
    lua = LuaRuntime()
    lua.execute((MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
    return {o.key: o for o in lua.globals().AIOpts.values()}


def resolve_module():
    lua = LuaRuntime()
    lua.execute('ScenarioInfo={Options={}}')
    resolve = lua.execute((MOD / 'lua/CAIOResolve.lua').read_text())
    lua.globals().resolve = resolve
    return lua, resolve


def builder():
    path = ROOT / 'coop-ai-audit/tools/build_options_archive.py'
    spec = importlib.util.spec_from_file_location('options_builder', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MenuTests(unittest.TestCase):
    def test_families_and_unique_keys(self):
        lua = LuaRuntime()
        lua.execute((MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        labels = [str(o.label) for o in lua.globals().AIOpts.values()]
        keys = [str(o.key) for o in lua.globals().AIOpts.values()]
        self.assertEqual(len(keys), len(set(keys)))
        for prefix in ('CAIO Difficulty', 'CAIO:LOG', 'CAIO:DEBUG', 'CAIO:OPT'):
            self.assertTrue(any(l.startswith(prefix) for l in labels), prefix)
        self.assertEqual(labels[0], 'CAIO Difficulty')
        # every non-difficulty option belongs to exactly one family
        for label in labels[1:]:
            self.assertTrue(
                label.startswith(('CAIO:LOG', 'CAIO:DEBUG', 'CAIO:OPT')), label)

    def test_standard_behavior_defaults(self):
        opts = menu()
        # lobby `default` is a 1-based index into values; runtime reads keys.
        self.assertEqual(opts['CoopEngineerMinimum'].default, 5)
        self.assertEqual(opts['CoopEngineerMinimum']['values'][5].key, 6)
        self.assertEqual(opts['CoopFactoryEngineerAssist'].default, 3)
        self.assertEqual(opts['CoopFactoryEngineerAssist']['values'][3].key, 2)
        self.assertEqual(opts['CoopStructureAutoUpgrade'].default, 2)
        self.assertEqual(opts['CoopStructureAutoUpgrade']['values'][2].key, 2)
        self.assertEqual(opts['CoopFactoryAutoUpgrade'].default, 2)
        self.assertEqual(opts['CoopFactoryAutoUpgrade']['values'][2].key, 2)

    def test_log_and_difficulty_defaults(self):
        opts = menu()
        self.assertEqual(opts['CAIODifficulty'].default, 1)
        self.assertEqual(opts['CAIODifficulty']['values'][1].key, 1)  # Custom
        self.assertEqual(opts['CAIOLogLevel'].default, 2)
        self.assertEqual(opts['CAIOLogLevel']['values'][2].key, 2)  # Compact
        self.assertEqual(opts['CAIOLogLevel']['values'][3].key, 3)  # Full
        self.assertEqual(opts['CAIOTraceMode'].default, 1)  # traces off by default
        self.assertEqual([int(v.key) for v in opts['CAIOTraceMode']['values'].values()], [1, 2, 3])

    def test_revenge_batches_option_range(self):
        opts = menu()
        opt = opts['CoopAttackPressureRevenge']
        keys = [int(v.key) for v in opt['values'].values()]
        self.assertEqual(keys, list(range(0, 11)))
        # default is a 1-based index into values; index 1 -> key 0.
        self.assertEqual(int(opt['values'][opt.default].key), 0)

    def test_options_register_once_per_session(self):
        # FAF imports LobbyOptions.lua once per installed mod copy; with
        # several copies in the mods folder a collector without key-dedup
        # would list every CAIO option once per copy (screenshot bug).
        # The file must register the full list on first import in the VM
        # and an empty list on re-import (shared lobbyOptions env marker).
        lua = LuaRuntime()
        lua.execute('''
            __env = {}
            import = function(path) return __env end
        ''')
        src = (MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text()
        lua.execute(src)
        firstCount = lua.eval('#AIOpts')
        lua.execute(src)
        self.assertGreater(firstCount, 0)
        self.assertEqual(lua.eval('#AIOpts'), 0)

    def test_options_skip_when_keys_already_merged_in_stock_list(self):
        # Legacy collector merges mod options into the stock
        # lobbyOptions.AIOpts table; a later import (another copy or a
        # lobby refresh re-merge) must see the CAIO keys already there
        # and contribute nothing, even with no marker anywhere.
        lua = LuaRuntime()
        lua.execute('''
            __env = {AIOpts = {{key = 'CoopAttackPressureRevenge'}}}
            import = function(path) return __env end
        ''')
        src = (MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text()
        lua.execute(src)
        self.assertEqual(lua.eval('#AIOpts'), 0)

    def test_options_guard_never_breaks_import(self):
        # Regression (v59 black screen): writes to foreign tables must
        # never abort this file before AIOpts is assigned. Simulate a
        # frozen stock module (assignment raises) and a frozen
        # ScenarioInfo; the import must still yield the full list.
        lua = LuaRuntime()
        lua.execute('''
            __frozen = setmetatable({}, {__newindex = function() error('frozen') end})
            __env = setmetatable({AIOpts = {}}, {__newindex = function(t, k, v) error('frozen') end})
            ScenarioInfo = __frozen
            import = function(path) return __env end
        ''')
        src = (MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text()
        lua.execute(src)
        self.assertGreater(lua.eval('#AIOpts'), 0)

    def test_options_module_marker_survives_global_reset(self):
        # Marker on the stock module tables (both path spellings) must
        # dedup even if the plain-global fallback is cleared.
        lua = LuaRuntime()
        lua.execute('''
            __envs = {}
            import = function(path)
                __envs[path] = __envs[path] or {}
                return __envs[path]
            end
        ''')
        src = (MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text()
        lua.execute(src)
        self.assertGreater(lua.eval('#AIOpts'), 0)
        lua.execute('CampaignAIOverhaulOptsImported = nil')
        lua.execute(src)
        self.assertEqual(lua.eval('#AIOpts'), 0)

    def test_difficulty_preset_help_mentions_override(self):
        opts = menu()
        self.assertIn('Custom', opts['CAIODifficulty'].help)
        self.assertIn('Ultrahard', opts['CAIODifficulty'].help)


class RegistrationContractTests(unittest.TestCase):
    """v61: registration is idempotent by data, not by session markers.

    The owner's screenshots show the Revenge option repeated because the
    v54-v60 register-once guard relied on state shared between imports.
    The file now merges into the stock AIOpts list itself and returns an
    empty list, so no collector can append a second copy of the options.
    """
    def test_options_merge_into_stock_list_once(self):
        lua = LuaRuntime()
        lua.execute('''
            __stock = {AIOpts = {{key = 'CheatMult'}}}
            import = function(path) return __stock end
        ''')
        lua.execute((MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        self.assertEqual(lua.eval('#AIOpts'), 0)
        keys = [str(o['key']) for o in lua.eval('__stock.AIOpts').values()]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1)
        self.assertGreater(len(keys), 10)

    def test_options_reimport_does_not_grow_stock_list(self):
        lua = LuaRuntime()
        lua.execute('''
            __stock = {AIOpts = {}}
            import = function(path) return __stock end
        ''')
        src = (MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text()
        lua.execute(src)
        first = lua.eval('#__stock.AIOpts')
        lua.execute('CampaignAIOverhaulOptsImported = nil')
        for _ in range(4):
            lua.execute(src)
            self.assertEqual(lua.eval('#__stock.AIOpts'), first)
            self.assertEqual(lua.eval('#AIOpts'), 0)
        self.assertGreater(first, 0)

    def test_options_frozen_stock_module_falls_back_to_full_list(self):
        # v59 regression: a frozen foreign table must neither abort this
        # file nor hide the only copy of the option list (black screen).
        lua = LuaRuntime()
        lua.execute('''
            __env = setmetatable({AIOpts = {}},
                {__newindex = function(t, k, v) error('frozen') end})
            ScenarioInfo = setmetatable({},
                {__newindex = function() error('frozen') end})
            import = function(path) return __env end
        ''')
        lua.execute((MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        self.assertGreater(lua.eval('#AIOpts'), 0)
        keys = [str(o['key']) for o in lua.globals().AIOpts.values()]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(keys.count('CoopAttackPressureRevenge'), 1)


class ResolveTests(unittest.TestCase):
    def test_custom_is_noop(self):
        lua, resolve = resolve_module()
        lua.execute('ScenarioInfo.Options={CAIODifficulty=1,CoopEngineerMinimum=4,CoopFactoryEngineerAssist=7}')
        lua.execute('resolve.Apply()')
        self.assertEqual(lua.eval('ScenarioInfo.Options.CoopEngineerMinimum'), 4)
        self.assertEqual(lua.eval('ScenarioInfo.Options.CoopFactoryEngineerAssist'), 7)
        self.assertEqual(lua.eval('resolve.Boost()'), 0)
        # Custom revenge count comes from the lobby option (default 0 above).
        lua.execute('ScenarioInfo.Options.CoopAttackPressureRevenge=10')
        self.assertEqual(lua.eval('resolve.Boost()'), 10)
        lua.execute('ScenarioInfo.Options.CoopAttackPressureRevenge=0')
        self.assertEqual(lua.eval('resolve.Boost()'), 0)

    def test_preset_override_table(self):
        expectations = {
            2: dict(CoopEngineerMinimum=2, CoopFactoryEngineerAssist=0,
                    CoopStructureAutoUpgrade=1, CoopFactoryAutoUpgrade=1,
                    CoopAttackPressure=1, CoopAttackPressureRevenge=0),
            3: dict(CoopEngineerMinimum=4, CoopFactoryEngineerAssist=1,
                    CoopStructureAutoUpgrade=2, CoopFactoryAutoUpgrade=1,
                    CoopAttackPressure=3, CoopAttackPressureRevenge=1),
            4: dict(CoopEngineerMinimum=6, CoopFactoryEngineerAssist=3,
                    CoopStructureAutoUpgrade=2, CoopFactoryAutoUpgrade=2,
                    CoopAttackPressure=3, CoopAttackPressureRevenge=2),
            5: dict(CoopEngineerMinimum=6, CoopFactoryEngineerAssist=8,
                    CoopStructureAutoUpgrade=2, CoopFactoryAutoUpgrade=2,
                    CoopAttackPressure=3, CoopAttackPressureRevenge=3),
        }
        for preset, want in expectations.items():
            lua, resolve = resolve_module()
            lua.execute(
                'ScenarioInfo.Options={CAIODifficulty=%d,CoopEngineerMinimum=0,CoopFactoryEngineerAssist=0,'
                'CoopStructureAutoUpgrade=2,CoopFactoryAutoUpgrade=2,CoopAttackPressure=4}' % preset)
            lua.execute('resolve.Apply()')
            for key, value in want.items():
                self.assertEqual(lua.eval('ScenarioInfo.Options.' + key), value, (preset, key))
            # unified single source: no dead side-channel field any more
            self.assertIsNone(lua.eval('ScenarioInfo.CoopAttackPressureBoost'))
            # idempotent
            lua.execute('resolve.Apply()')
            self.assertEqual(lua.eval('resolve.Boost()'), want['CoopAttackPressureRevenge'])

    def test_preset_arms_enemy_aggression(self):
        # Medium/Hard/Ultrahard arm the scope (mode 3) so their revenge
        # counts (1/2/3) can trigger; Easy stays disabled with count 0.
        for preset, boost in ((3, 1), (4, 2), (5, 3)):
            lua, resolve = resolve_module()
            lua.execute('ScenarioInfo.Options={CAIODifficulty=%d}' % preset)
            self.assertEqual(lua.eval('resolve.Boost()'), boost)
            self.assertEqual(lua.eval('ScenarioInfo.Options.CoopAttackPressure'), 3)


class LogLevelTests(unittest.TestCase):
    def test_levels(self):
        lua, resolve = resolve_module()
        for raw, level, events, full in ((None, 2, True, False),
                                         (1, 1, False, False),
                                         (2, 2, True, False),
                                         (3, 3, True, True)):
            lua.execute('ScenarioInfo.Options={CAIOLogLevel=%s}' % ('nil' if raw is None else raw))
            self.assertEqual(lua.eval('resolve.LogLevel()'), level, raw)
            self.assertEqual(lua.eval('resolve.EventsEnabled()'), events, raw)
            self.assertEqual(lua.eval('resolve.FullEnabled()'), full, raw)
        lua.execute('ScenarioInfo.Options={CAIOLogLevel=3}')
        self.assertEqual(lua.eval('resolve.DebugEnabled(2)'), True)
        self.assertEqual(lua.eval('resolve.DebugEnabled(1)'), False)

    def test_debug_modules_follow_trace_mode(self):
        lua = LuaRuntime()
        lua.execute('''
            math.mod=math.fmod; table.getn=function(t) return #t end
            ScenarioInfo={Options={}}; logs={}; now=0
            GetGameTimeSeconds=function() return now end
            LOG=function(s) table.insert(logs,s) end
        ''')
        lua.execute((MOD / 'lua/CoopAIDiagnostics.lua').read_text())
        lua.execute('ScenarioInfo.Options={CAIOTraceMode=1,CAIOLogLevel=3}')
        self.assertEqual(lua.eval('Enabled()'), False)
        lua.execute('ScenarioInfo.Options={CAIOTraceMode=2,CAIOLogLevel=3}')
        self.assertEqual(lua.eval('Enabled()'), False)  # AI diagnostics is in the Full set
        lua.execute('ScenarioInfo.Options={CAIOTraceMode=3,CAIOLogLevel=2}')
        self.assertEqual(lua.eval('Enabled()'), True)   # Full traces also write at Compact
        lua.execute('ScenarioInfo.Options={CAIOTraceMode=3,CAIOLogLevel=1}')
        self.assertEqual(lua.eval('Enabled()'), False)  # Disabled log level silences traces

    def test_operational_events_respect_disabled_level(self):
        lua = LuaRuntime()
        lua.execute('''
            math.mod=math.fmod; table.getn=function(t) return #t end
            ScenarioInfo={Options={CAIOLogLevel=1,CoopStructureAutoUpgrade=2},UnitNames={[3]={}}}
            GetGameTimeSeconds=function() return 0 end
            logs={}; LOG=function(s) table.insert(logs,s) end
            WARN=function(s) end
        ''')
        resolve = lua.execute((MOD / 'lua/CAIOResolve.lua').read_text())
        lua.globals().resolve = resolve
        replacement = lua.execute((MOD / 'lua/CoopUnitReplacement.lua').read_text())
        lua.globals().replacement = replacement
        lua.execute("import=function(p) if p=='/mods/test/lua/CoopUnitReplacement.lua' then return replacement end; return resolve end")
        lua.execute('__active_mods={{uid="campaign_ai_overhaul",location="/mods/test"}}')
        lua.execute('''
            old={EntityId=1,UnitId='old',CoopReplacementObservers={}}; new={EntityId=2,UnitId='new'}
            replacement.NotifyUpgradeComplete(old,new)
        ''')
        self.assertEqual(lua.eval('#logs'), 0)
        lua.execute('ScenarioInfo.Options.CAIOLogLevel=2')
        lua.execute('''
            old2={EntityId=3,UnitId='old2',CoopReplacementObservers={}}; new2={EntityId=4,UnitId='new2'}
            replacement.NotifyUpgradeComplete(old2,new2)
        ''')
        self.assertEqual(lua.eval('#logs'), 1)


class ArchiveBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = builder()
        cls.sha, cls.changed = cls.module.build()

    def test_baseline_guard(self):
        module = builder()
        with self.assertRaises(SystemExit):
            module.EXPECTED_BASE_SHA = '0' * 64
            module.build()

    def test_output_is_v37_zip(self):
        data = V37.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), self.sha)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            self.assertIn('Campaign_AI_Overhaul/lua/CAIOResolve.lua', names)
            meta = z.read('Campaign_AI_Overhaul/mod_info.lua').decode()
            self.assertIn('version = 37', meta)
            self.assertIn('author = "MacJoystick"', meta)
            self.assertIn('Fork of the original Coop AI Adjustments by Dhomie42.', meta)
            self.assertIn('campaign_ai_overhaul_v34', meta)
            changelog = z.read('Campaign_AI_Overhaul/Changelog.md').decode()
            self.assertIn('#OPTIONS1.0 TEST (v37)', changelog)

    def test_changed_scope_and_unchanged_rest(self):
        with zipfile.ZipFile(V36) as old, zipfile.ZipFile(V37) as new:
            self.assertEqual(sorted(old.namelist() + ['Campaign_AI_Overhaul/lua/CAIOResolve.lua']),
                             sorted(new.namelist()))
            changed = sorted(n.split('/', 1)[1] for n in new.namelist()
                             if n in old.namelist() and new.read(n) != old.read(n))
            changed += ['lua/CAIOResolve.lua']
            self.assertEqual(sorted(self.changed), sorted(changed))
            # published v36 stays immutable
            self.assertEqual(hashlib.sha256(V36.read_bytes()).hexdigest(), EXPECTED_V36_SHA)

    def test_parity_with_frozen_inputs(self):
        fixture_dir = ROOT / 'coop-ai-audit' / 'tests' / 'fixtures' / 'releases' / 'v37'
        # v37 is immutable, so every input is compared with its frozen fixture:
        # later releases rewrote the metadata, the module and the UID that all of
        # these files carry.
        with zipfile.ZipFile(V37) as new:
            for rel in self.changed:
                expected = (fixture_dir / Path(rel).name).read_bytes()
                self.assertEqual(new.read('Campaign_AI_Overhaul/' + rel), expected, rel)


if __name__ == '__main__':
    unittest.main()
