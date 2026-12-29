"""Revenge batches in the existing pressure queue: enqueue, limit, global cap, consume.

Pure Lua logic with stubs (no engine). The engine-side orders are NOT verified here.
"""
from pathlib import Path
import unittest
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'Campaign_AI_Overhaul' / 'lua' / 'CoopAttackPressure.lua'

STUBS = r'''
__active_mods = {}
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
    lua.execute(STUBS)
    lua.execute('ScenarioInfo.Options.CAIODifficulty = %d' % preset)
    lua.execute(SRC.read_text(encoding='utf-8'))
    return lua


class RevengeDispatchTests(unittest.TestCase):
    def test_limit_by_preset(self):
        for preset, want in ((2, 0), (3, 0), (4, 2), (5, 3), (1, 0)):
            lua = runtime(preset)
            self.assertEqual(lua.eval('RevengeLimitForPreset()'), want, preset)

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


if __name__ == '__main__':
    unittest.main()
