"""T8: CoopRandom is the single engine-RNG entry point with a draw counter.

Mock RNG with the same sequence over the same array gives the same pick;
reordering the array legitimately changes the picked element (the source
array order is fixed separately, TZ Z6f); ``draws`` equals the number of
Int/OfArray calls within one tick and resets on the next tick; OfArray of
an empty array returns nil without touching the RNG (TZ section 5, T8).

The module is loaded the way the engine loads it: the chunk runs in a
fresh module environment (`__index = _G`) and its return value is
discarded (PSG E-2). The previous harness executed the chunk in _G and
used the returned table - which hid the shipped defect where the module
exported only a local table (`local CoopRandom = {}` + `return`), invisible
to engine `import()` callers (logs 28349583/28349901: OfArray missing,
PBM threads dead, AI bases idle).
"""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
COOP_RANDOM = (ROOT / 'Campaign_AI_Overhaul' / 'lua' / 'CoopRandom.lua').read_text(encoding='utf-8')


class CoopRandomTests(unittest.TestCase):
    def runtime(self, tick=42, rng_sequence=(2, 1, 3)):
        lua = LuaRuntime()
        self.lua = lua
        lua.execute(r'''
            logs = {}
            rngCalls = 0
            rngSequence = {%s}
            rngIndex = 0
            tick = %d
            function GetGameTick() return tick end
            function LOG(message) table.insert(logs, tostring(message)) end
            function WARN(message) table.insert(logs, tostring(message)) end
            function Random(lo, hi)
                rngCalls = rngCalls + 1
                local value = rngSequence[(rngIndex %% #rngSequence) + 1]
                rngIndex = rngIndex + 1
                if value < lo then return lo end
                if value > hi then return hi end
                return value
            end
        ''' % (', '.join(str(v) for v in rng_sequence), tick))
        # Engine-faithful load (E-2): fresh env, chunk return discarded.
        # Lua 5.1 has no load-with-env, so loadstring + setfenv - which
        # is also exactly what the engine's doscript step does.
        self.module = lua.eval('setmetatable({}, {__index = _G})')
        lua.eval('function(src, env) local fn = loadstring(src) '
                 'setfenv(fn, env) return fn end')(COOP_RANDOM, self.module)()
        return self.module

    def pick(self, array):
        return self.module['OfArray'](array)

    def test_engine_env_exports_visible_without_return_value(self):
        # Regression pin for the v65 defect: the chunk returns nothing;
        # Int/OfArray/Report/Debug must be reachable on the module
        # environment alone, exactly what engine import() hands callers.
        self.runtime()
        for name in ('Int', 'OfArray', 'Report'):
            self.assertIsNotNone(self.module[name], name)
        self.assertFalse(bool(self.module['Debug']))

    def test_t8_same_sequence_over_same_array_picks_the_same_element(self):
        first = self.runtime()
        array = self.lua.eval('{"a", "b", "c"}')
        picks = [self.pick(array), self.pick(array), self.pick(array)]
        self.assertEqual([str(p) for p in picks], ['b', 'a', 'c'])
        # A fresh module (same file, same mock sequence) repeats the picks.
        second = self.runtime()
        array2 = self.lua.eval('{"a", "b", "c"}')
        picks2 = [second['OfArray'](array2), second['OfArray'](array2),
                  second['OfArray'](array2)]
        self.assertEqual([str(p) for p in picks2], ['b', 'a', 'c'])

    def test_t8_array_reorder_legitimately_changes_the_pick(self):
        self.runtime()
        self.assertEqual(str(self.pick(self.lua.eval('{"a", "b", "c"}'))), 'b')
        # A fresh module repeats the same mock pick (sequence position 2)
        # over the reordered array: index 2 is a different element now.
        self.runtime()
        self.assertEqual(str(self.pick(self.lua.eval('{"c", "a", "b"}'))), 'a')

    def test_t8_draws_counter_matches_int_calls_and_resets_per_tick(self):
        self.runtime(tick=42)
        module = self.module
        module['Debug'] = True  # TZ: the draw line is logged in a debug build
        module['Int'](1, 10)
        module['Int'](1, 10)
        module['OfArray'](self.lua.eval('{"x", "y", "z"}'))
        module['Report'](1)
        self.assertIn('[COOP_RNG] tick=42 army=1 draws=3', self.log_text())
        # The next tick resets the counter: one draw -> draws=1.
        self.lua.execute('tick = 43')
        module['Int'](1, 10)
        module['Report'](1)
        self.assertIn('[COOP_RNG] tick=43 army=1 draws=1', self.log_text())

    def test_t8_report_is_silent_while_debug_is_off(self):
        self.runtime()
        self.module['Int'](1, 10)
        self.module['Report'](1)
        self.assertEqual(self.log_text(), '')

    def test_t8_of_array_empty_returns_nil_without_touching_the_rng(self):
        self.runtime()
        before = int(self.lua.eval('rngCalls'))
        self.assertTrue(self.pick(self.lua.eval('{}')) is None)
        self.assertEqual(int(self.lua.eval('rngCalls')), before)

    def test_report_is_not_yet_wired(self):
        """Pins the honest TODO state: Report has NO call sites in the shipped
        tree. CAO has no existing per-tick AI-brain point (grep WaitTicks(1):
        the only hit is inside the 10 s PBM loop), so the TZ criterion
        'exactly one [COOP_RNG] line per tick per army' is NOT met by this
        package. Wiring Report is an owner decision (a new per-army tick
        thread or an engine callback) - when it happens, update this test
        together with the per-tick-once discipline."""
        root = ROOT / 'Campaign_AI_Overhaul'
        callers = []
        for path in list((root / 'hook' / 'lua').rglob('*.lua')) + list((root / 'lua').rglob('*.lua')):
            if path.name == 'CoopRandom.lua':
                continue
            text = path.read_text(encoding='utf-8', errors='replace')
            for number, line in enumerate(text.splitlines(), start=1):
                if 'CoopRandom.Report(' in line and not line.strip().startswith('--'):
                    callers.append(f'{path.relative_to(root)}:{number}')
        self.assertEqual(callers, [])

    def log_text(self):
        return '\n'.join(str(line) for line in self.lua.eval('logs').values())


if __name__ == '__main__':
    unittest.main()
