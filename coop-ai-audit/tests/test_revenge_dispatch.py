"""Revenge batches in the existing pressure queue: enqueue, limit, global cap, consume.

Pure Lua logic with stubs (no engine). The engine-side orders are NOT verified here.
"""
from pathlib import Path
import unittest
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'Campaign_AI_Overhaul' / 'lua' / 'CoopAttackPressure.lua'

STUBS = r'''
__active_mods = {{uid = 'campaign_ai_overhaul_70', version = 70, location = '/mods/campaign_ai_overhaul'}}
function import(path)
    -- Engine-like import for the one module the pressure code resolves
    -- lazily: CAIOResolve (preset source of truth for the revenge limit).
    local env = setmetatable({}, {__index = _G})
    local fn = assert(load(CAIORESOLVE_SRC, 'CAIOResolve', 't', env))
    fn()
    return env
end
table.getn = function(t) local n = 0 for _ in pairs(t) do n = n + 1 end return n end
ScenarioInfo = {Options = {CAIODifficulty = 4}}
function GetGameTimeSeconds() return 0 end
function LOG(_) end
function ForkThread(_) end
function WaitTicks(_) end
local function FakeBrain(army) return { GetArmyIndex = function() return army end } end
function NewState()
    return { jobs = {}, armed = false, lossSerial = 0, batchSerial = 0 }
end
'''


def runtime(preset=4):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().CAIORESOLVE_SRC = (
        ROOT / 'Campaign_AI_Overhaul' / 'lua' / 'CAIOResolve.lua').read_text(encoding='utf-8')
    lua.execute(STUBS)
    lua.execute('ScenarioInfo.Options.CAIODifficulty = %d' % preset)
    lua.execute(SRC.read_text(encoding='utf-8'))
    return lua


class RevengeDispatchTests(unittest.TestCase):
    def test_limit_by_preset(self):
        for preset, want in ((2, 0), (3, 1), (4, 2), (5, 3)):
            lua = runtime(preset)
            self.assertEqual(lua.eval('RevengeLimitForPreset()'), want, preset)

    def test_custom_limit_from_option(self):
        # Custom (preset 1): no option -> 0; option value clamped to 0-10.
        lua = runtime(1)
        self.assertEqual(lua.eval('RevengeLimitForPreset()'), 0)
        for raw, want in ((0, 0), (1, 1), (7, 7), (10, 10), (99, 10), (-3, 0)):
            lua = runtime(1)
            lua.execute('ScenarioInfo.Options.CoopAttackPressureRevenge = %d' % raw)
            self.assertEqual(lua.eval('RevengeLimitForPreset()'), want, raw)
        # presets ignore the option
        lua = runtime(5)
        lua.execute('ScenarioInfo.Options.CoopAttackPressureRevenge = 10')
        self.assertEqual(lua.eval('RevengeLimitForPreset()'), 3)

    def test_enqueue_adds_revenge_jobs_with_target(self):
        lua = runtime(4)
        lua.execute('brain = {GetArmyIndex = function() return 3 end}; st = NewState()')
        lua.execute("added, reason = EnqueueRevenge(brain, st, 1, {10, 0, 20})")
        self.assertEqual(lua.eval('added'), 2)
        self.assertEqual(lua.eval('reason'), 'ok')
        self.assertEqual(lua.eval("st.jobs[1].kind"), 'revenge')
        self.assertEqual(lua.eval("st.jobs[1].target[1]"), 10)
        self.assertEqual(lua.eval("ScenarioInfo.CoopRevengeQueued[3]"), 2)

    def test_no_target_or_zero_limit_adds_nothing(self):
        lua = runtime(4)
        lua.execute('brain = {GetArmyIndex = function() return 3 end}; st = NewState()')
        lua.execute('added, reason = EnqueueRevenge(brain, st, 1, nil)')
        self.assertEqual(lua.eval('added'), 0)
        self.assertEqual(lua.eval('reason'), 'no_target_point')
        lua = runtime(2)
        lua.execute('brain = {GetArmyIndex = function() return 3 end}; st = NewState()')
        lua.execute('added, reason = EnqueueRevenge(brain, st, 1, {1, 0, 1})')
        self.assertEqual(lua.eval('added'), 0)
        self.assertEqual(lua.eval('reason'), 'limit_zero')

    def test_global_cap_100_per_army(self):
        lua = runtime(5)
        lua.execute('brain = {GetArmyIndex = function() return 3 end}; st = NewState()')
        lua.execute('ScenarioInfo.CoopRevengeSent = {[3] = 99}; ScenarioInfo.CoopRevengeQueued = {}')
        lua.execute("added, reason = EnqueueRevenge(brain, st, 1, {1, 0, 1})")
        self.assertEqual(lua.eval('added'), 1)
        self.assertEqual(lua.eval('reason'), 'global_cap')
        # another army is not affected by army 3's cap
        lua.execute('brain2 = {GetArmyIndex = function() return 4 end}; st2 = NewState()')
        lua.execute("a2, r2 = EnqueueRevenge(brain2, st2, 1, {1, 0, 1})")
        self.assertEqual(lua.eval('a2'), 3)
        self.assertEqual(lua.eval('r2'), 'ok')

    def test_formed_revenge_batch_moves_queued_to_sent(self):
        lua = runtime(4)
        lua.execute('brain = {GetArmyIndex = function() return 3 end}; st = NewState()')
        lua.execute("EnqueueRevenge(brain, st, 1, {1, 0, 1})")
        lua.execute("ScenarioInfo.CoopAttackPressureState = {['3:OSB'] = st}")
        lua.execute("tok = {key = '3:OSB', serial = 0, kind = 'revenge', jobId = st.jobs[1].id, selectedUnits = 0}")
        lua.execute("st.batchSerial = 0")
        lua.execute("BatchFormed(brain, tok, nil)")
        self.assertEqual(lua.eval("ScenarioInfo.CoopRevengeQueued[3]"), 1)
        self.assertEqual(lua.eval("ScenarioInfo.CoopRevengeSent[3]"), 1)

    def test_enqueue_stores_tier(self):
        lua = runtime(4)
        lua.execute('brain = {GetArmyIndex = function() return 3 end}; st = NewState()')
        lua.execute("added, reason = EnqueueRevenge(brain, st, 7, {1, 0, 1}, 3)")
        self.assertEqual(lua.eval('added'), 2)
        self.assertEqual(lua.eval("st.jobs[1].id"), '7:revenge1')
        self.assertEqual(lua.eval("st.jobs[1].tier"), 3)

    def _prepare_runtime(self, jobs):
        lua = runtime(4)
        # Custom difficulty: the real CAIOResolve.Apply() (loaded via the
        # import stub) must not overwrite the manually set scope below.
        lua.execute('ScenarioInfo.Options.CAIODifficulty = 1')
        lua.execute('ScenarioInfo.Options.CoopAttackPressure = 4')
        lua.execute('ArmyIsCivilian = function() return false end')
        lua.execute('math.random = function(n) return 1 end')
        lua.execute(r'''
            function Child(bp, n)
                local units = {}
                for i = 1, n do
                    table.insert(units, {Dead = false, GetBlueprintId = function() return bp end})
                end
                return {GetPlatoonUnits = function() return units end}
            end
            brain = {GetArmyIndex = function() return 3 end}
            st = NewState(); st.armed = true; st.jobs = %JOBS%
            ScenarioInfo.CoopAttackPressureState = {['3:BasicLandAttack'] = st}
        '''.replace('%JOBS%', jobs))
        return lua

    def test_prepare_revenge_random_same_tier(self):
        lua = self._prepare_runtime("{{id='1:revenge1', kind='revenge', target={1,0,1}, tier=2}}")
        lua.execute(r'''
            children = {Child('uel0201',5), Child('uel0103',5), Child('uel0201',5), Child('uel0303',5), Child('uel0201',5)}
            selected, token, handled = PrepareBatch(brain, 'BasicLandAttack', children, 2)
            sameTier = true
            for i = 1, 2 do
                if selected[i]:GetPlatoonUnits()[1]:GetBlueprintId() ~= 'uel0201' then sameTier = false end
            end
            stockOrder = selected[1] == children[1] and selected[2] == children[2]
        ''')
        self.assertTrue(lua.eval('handled'))
        self.assertEqual(lua.eval('token.kind'), 'revenge')
        self.assertEqual(lua.eval('token.tier'), 2)
        self.assertEqual(lua.eval('#selected'), 2)
        self.assertEqual(lua.eval('token.selectedUnits'), 10)
        self.assertTrue(lua.eval('sameTier'))
        self.assertFalse(lua.eval('stockOrder'))

    def test_prepare_revenge_shuffle_uses_synced_random(self):
        # The tier shuffle decides real platoons in sim: it must draw
        # from the synchronized engine Random(), never math.random.
        lua = self._prepare_runtime("{{id='1:revenge1', kind='revenge', target={1,0,1}, tier=2}}")
        lua.execute(r'''
            randomCalls = 0
            Random = function(lo, hi) randomCalls = randomCalls + 1; return 1 end
            math.random = function() error('unsynced math.random used') end
            children = {Child('uel0201',5), Child('uel0103',5), Child('uel0201',5), Child('uel0303',5), Child('uel0201',5)}
            selected, token, handled = PrepareBatch(brain, 'BasicLandAttack', children, 2)
        ''')
        self.assertTrue(lua.eval('handled'))
        self.assertEqual(lua.eval('token.kind'), 'revenge')
        self.assertGreater(lua.eval('randomCalls'), 0)

    def test_prepare_revenge_tier_fallback_fills_batch(self):
        lua = self._prepare_runtime("{{id='1:revenge1', kind='revenge', target={1,0,1}, tier=2}}")
        lua.execute(r'''
            children = {Child('uel0103',5), Child('uel0201',5), Child('uel0103',5)}
            selected, token, handled = PrepareBatch(brain, 'BasicLandAttack', children, 2)
            hasT2, hasOther = false, false
            for i = 1, 2 do
                local bp = selected[i]:GetPlatoonUnits()[1]:GetBlueprintId()
                if bp == 'uel0201' then hasT2 = true else hasOther = true end
            end
        ''')
        self.assertTrue(lua.eval('handled'))
        self.assertEqual(lua.eval('#selected'), 2)
        self.assertTrue(lua.eval('hasT2'))
        self.assertTrue(lua.eval('hasOther'))

    def test_prepare_stock_keeps_list_order(self):
        lua = self._prepare_runtime("{}")
        lua.execute(r'''
            children = {Child('uel0103',5), Child('uel0103',5), Child('uel0103',5)}
            selected, token, handled = PrepareBatch(brain, 'BasicLandAttack', children, 2)
            stockOrder = selected[1] == children[1] and selected[2] == children[2]
        ''')
        self.assertTrue(lua.eval('handled'))
        self.assertEqual(lua.eval('token.kind'), 'stock')
        self.assertTrue(lua.eval('stockOrder'))

    def test_unit_tier_and_majority(self):
        lua = runtime(4)
        lua.execute("__blueprints = {uel0303 = {Categories = {TECH3 = true}}, uex9999 = {Categories = {EXPERIMENTAL = true}}}")
        for bp, want in (('uel0303', 3), ('uex9999', 4), ('uel0201', 2), ('uel0103', 1)):
            lua.execute("u = {GetBlueprintId = function() return '%s' end}" % bp)
            self.assertEqual(lua.eval('UnitTier(u)'), want, bp)
        lua.execute("u = {GetBlueprintId = function() return 'zzz' end}")
        self.assertIsNone(lua.eval('UnitTier(u)'))
        self.assertEqual(lua.eval('MajorityTier({[1]=5,[3]=2})'), 1)
        self.assertEqual(lua.eval('MajorityTier({[1]=3,[2]=3})'), 2)
        self.assertIsNone(lua.eval('MajorityTier({})'))


if __name__ == '__main__':
    unittest.main()
