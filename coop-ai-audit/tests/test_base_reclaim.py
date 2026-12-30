"""Base reclaim watcher: episode timing, ally/enemy rules, seed transfer.

Pure Lua logic via lupa with stubbed brains/BaseManagers; engine-side
PBM/BaseManager behaviour is NOT proven here (in-game check still needed).
"""
import unittest
from pathlib import Path
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'Campaign_AI_Overhaul' / 'lua' / 'CoopBaseReclaim.lua'

ENV = r'''
ScenarioInfo = { Options = { CoopBaseReclaim = 2 }, HumanPlayers = { Player1 = 1 } }
nowVal = 1000
GetGameTimeSeconds = function() return nowVal end
local catMT = {__mul = function(a, b) return {} end}
categories = { FACTORY = setmetatable({id = 'F'}, catMT), STRUCTURE = setmetatable({id = 'S'}, catMT) }
__active_mods = { { uid = 'campaign_ai_overhaul_54', location = '/mod' } }
borrowCalls = 0
releaseCalls = 0
forkCount = 0
buildCalls = 0
clearCalls = 0
moveCalls = 0
helperUnit = {
    Dead = false,
    Blueprint = { Physics = { MaxSpeed = 1.9 } },
    GetArmy = function() return 2 end,
    GetPosition = function() return helperPos end,
}
helperPlatoon = { stub = 'platoon' }
tuCalls = 0
tuOk = true
helperPos = {10, 0, 10}
factoryUnit = {
    Dead = false,
    GetArmy = function() return 2 end,
    GetPosition = function() return {100, 0, 100} end,
}
allyStruct = {
    Dead = false,
    GetArmy = function() return 1 end,
    GetPosition = function() return {100, 0, 100} end,
}
builtHp = 10
builtFactory = {
    Dead = false,
    GetHealth = function() return builtHp end,
    GetMaxHealth = function() return 100 end,
}
BonusFake = {
    BorrowSeedHelper = function(brain, excludeBase, nearPos)
        borrowCalls = borrowCalls + 1
        return helperUnit, helperPlatoon
    end,
    ReleaseSeedHelper = function(brain, unit)
        releaseCalls = releaseCalls + 1
        return true
    end,
}
FakeTU = {
    SendPlatoonWithTransports = function(aiBrain, platoon, dest, attempts, skip)
        tuCalls = tuCalls + 1
        if tuOk then helperPos = {dest[1], 0, dest[3]} end
        return tuOk
    end,
}
import = function(path)
    if string.find(path, 'Transportutilities', 1, true) then return FakeTU end
    return BonusFake
end
ParseEntityCategory = function(s) return { expr = s } end
IssueToUnitClearCommands = function(u) clearCalls = clearCalls + 1 end
IssueToUnitStop = function(u) end
IssueMove = function(units, pos) moveCalls = moveCalls + 1 end
factoriesList = {}
structuresList = {}
bm = {
    Initialized = true,
    Active = true,
    Position = {100, 0, 100},
    Radius = 70,
    CurrentEngineerCount = 0,
    GetCurrentEngineerCount = function(self) return self.CurrentEngineerCount end,
    BaseActive = function(self, status) self.Active = status end,
}
brain = {
    BaseManagers = { North = bm },
    GetArmyIndex = function() return 2 end,
    GetFactionIndex = function() return 0 end,
    GetUnitsAroundPoint = function(self, cat, pos, rad)
        if cat == categories.FACTORY then return factoriesList end
        return structuresList
    end,
    ForkThread = function(self, fn, ...) forkCount = forkCount + 1 end,
    CanBuildStructureAt = function(self, cat, spot) return true end,
    BuildStructure = function(self, unit, cat, spot, assist)
        buildCalls = buildCalls + 1
        return builtFactory
    end,
}
function epField(name)
    local pa = ScenarioInfo.CoopBaseReclaim and ScenarioInfo.CoopBaseReclaim[2]
    local e = pa and pa.episodes and pa.episodes.North
    if not e then return 'none' end
    return e[name] or 'none'
end
function seedStep()
    local pa = ScenarioInfo.CoopBaseReclaim[2]
    return SeedStep(brain, pa, pa.episodes.North)
end
'''


def runtime(relation):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('table.getn = function(t) local n = 0 for _ in pairs(t) do n = n + 1 end return n end')
    lua.execute('math.mod = math.fmod')
    lua.execute(SRC.read_text(encoding='utf-8'))
    lua.execute(ENV)
    if relation == 'enemy':
        lua.execute('IsAlly = function(a, b) return false end; IsEnemy = function(a, b) return true end')
    elif relation == 'ally':
        lua.execute('IsAlly = function(a, b) return true end; IsEnemy = function(a, b) return false end')
    else:
        lua.execute('IsAlly = function(a, b) return false end; IsEnemy = function(a, b) return false end')
    return lua


def raze(lua):
    """Watch a living base, then raze it (episode starts at nowVal)."""
    lua.execute('factoriesList = {factoryUnit}')
    lua.eval('TickBrain(brain)')
    lua.execute('factoriesList = {}')
    lua.eval('TickBrain(brain)')


class BaseReclaimTests(unittest.TestCase):
    def test_enemy_reclaim_with_seed(self):
        lua = runtime('enemy')
        raze(lua)
        self.assertEqual(lua.eval("epField('state')"), 'wait')
        # Before the enemy delay: nothing happens.
        lua.execute('nowVal = 1000 + 179')
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('state')"), 'wait')
        self.assertEqual(lua.eval('forkCount'), 0)
        # At +180: dispatch, seed thread forked.
        lua.execute('nowVal = 1000 + 180')
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('state')"), 'dispatch')
        self.assertEqual(lua.eval("epField('seedState')"), 'starting')
        self.assertEqual(lua.eval('forkCount'), 1)
        # Seed: borrow + travel (helper still far away).
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval("epField('seedState')"), 'travel')
        self.assertEqual(lua.eval('borrowCalls'), 1)
        self.assertEqual(lua.eval('moveCalls'), 1)
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval("epField('seedState')"), 'travel')
        # Helper arrives: build order issued.
        lua.execute('helperPos = {100, 0, 102}')
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval("epField('seedState')"), 'build')
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval("epField('seedState')"), 'waiting_build')
        self.assertEqual(lua.eval('buildCalls'), 1)
        # Factory completes: helper released back to the bonus pool.
        lua.execute('builtHp = 100; factoriesList = {factoryUnit}')
        self.assertTrue(lua.eval('seedStep()'))
        self.assertEqual(lua.eval("epField('seedState')"), 'done')
        self.assertEqual(lua.eval('releaseCalls'), 1)
        # Watcher sees the factory: base restored, episode closed.
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('state')"), 'none')
        self.assertTrue(lua.eval('bm.Active'))

    def test_ally_abort_during_dispatch(self):
        lua = runtime('ally')
        raze(lua)
        self.assertEqual(lua.eval("epField('state')"), 'wait')
        lua.execute('nowVal = 1000 + 600')
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('state')"), 'dispatch')
        # Seed borrowed and travelling.
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval("epField('seedState')"), 'travel')
        # Ally builds in the area mid-transfer: watcher aborts.
        lua.execute('structuresList = {allyStruct}')
        lua.eval('TickBrain(brain)')
        self.assertTrue(lua.eval("ScenarioInfo.CoopBaseReclaim[2].episodes.North.abort"))
        # Seed thread recalls the helper.
        self.assertTrue(lua.eval('seedStep()'))
        self.assertEqual(lua.eval("epField('seedState')"), 'aborted')
        self.assertEqual(lua.eval('releaseCalls'), 1)
        # Watcher finalizes: base switched off again, episode closed...
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('state')"), 'none')
        self.assertFalse(lua.eval('bm.Active'))
        # ...and a fresh wait episode begins for the still-dead base.
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('state')"), 'wait')

    def test_ally_claim_blocks_dispatch(self):
        lua = runtime('ally')
        raze(lua)
        lua.execute('structuresList = {allyStruct}; nowVal = 1000 + 600')
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('state')"), 'wait')
        self.assertEqual(lua.eval('forkCount'), 0)
        # Player structures vanish; after another full window we dispatch.
        lua.execute('structuresList = {}; nowVal = 1000 + 600 + 600')
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('state')"), 'dispatch')

    def test_intact_disabled_base_left_alone(self):
        lua = runtime('enemy')
        lua.execute('bm.Active = false; factoriesList = {factoryUnit}')
        lua.eval('TickBrain(brain)')
        lua.execute('nowVal = 1000 + 5000')
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('state')"), 'none')
        self.assertFalse(lua.eval('bm.Active'))
        self.assertEqual(lua.eval('forkCount'), 0)

    def test_no_donor_waits(self):
        lua = runtime('enemy')
        lua.execute('BonusFake.BorrowSeedHelper = function() borrowCalls = borrowCalls + 1; return nil end')
        raze(lua)
        lua.execute('nowVal = 1000 + 180')
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('seedState')"), 'starting')
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval("epField('seedState')"), 'waiting_donor')
        self.assertEqual(lua.eval('borrowCalls'), 1)
        # Throttled retry inside the donor window.
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval('borrowCalls'), 1)
        lua.execute('nowVal = nowVal + 31')
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval('borrowCalls'), 2)


    def test_transport_when_far(self):
        lua = runtime('enemy')
        raze(lua)
        lua.execute('nowVal = 1000 + 180')
        lua.eval('TickBrain(brain)')
        self.assertEqual(lua.eval("epField('seedState')"), 'starting')
        # Helper is ~424 units away at speed 1.9 -> ETA ~279s > 120s.
        lua.execute('helperPos = {-200, 0, -200}')
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval('tuCalls'), 1)
        self.assertEqual(lua.eval('moveCalls'), 0)  # no walking order
        self.assertEqual(lua.eval("epField('seedState')"), 'travel')
        self.assertTrue(lua.eval("ScenarioInfo.CoopBaseReclaim[2].episodes.North.viaTransport"))
        # Delivered at the centre by the fake transport: straight to build.
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval("epField('seedState')"), 'build')

    def test_transport_fallback_walks(self):
        lua = runtime('enemy')
        raze(lua)
        lua.execute('nowVal = 1000 + 180')
        lua.eval('TickBrain(brain)')
        lua.execute('helperPos = {-200, 0, -200}; tuOk = false')
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval('tuCalls'), 1)
        # Transport unavailable: falls back to the walking order.
        self.assertEqual(lua.eval('moveCalls'), 1)
        self.assertEqual(lua.eval("epField('seedState')"), 'travel')
        self.assertFalse(lua.eval("ScenarioInfo.CoopBaseReclaim[2].episodes.North.viaTransport or false"))

    def test_near_trip_walks_without_transport(self):
        lua = runtime('enemy')
        raze(lua)
        lua.execute('nowVal = 1000 + 180')
        lua.eval('TickBrain(brain)')
        # Default helperPos is ~127 units away: ETA ~83s, under threshold.
        self.assertFalse(lua.eval('seedStep()'))
        self.assertEqual(lua.eval('tuCalls'), 0)
        self.assertEqual(lua.eval('moveCalls'), 1)


if __name__ == '__main__':
    unittest.main()
