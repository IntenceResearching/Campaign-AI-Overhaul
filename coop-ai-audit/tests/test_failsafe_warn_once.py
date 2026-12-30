"""BM Failsafe no-upgrade WARN fires once per unit, not every 10-second loop.

Extracts the real BaseManagerUpgrade from hook/lua/AI/OpAI/BaseManager.lua and
runs it against stubs (mock, Lua 5.x via lupa). No logic change is asserted
beyond the log dedupe: an upgradable unit still reaches the failsafe order.
"""
import unittest

from test_structure_auto_upgrade import runtime, MOD
from test_mission_objective_upgrade import adapt


def failsafe_runtime():
    lua = runtime(live=True)
    source = (MOD / 'hook/lua/AI/OpAI/BaseManager.lua').read_text(encoding='utf-8')
    a = source.index('BaseManagerUpgrade = function(self, unit, unitName)')
    b = source.index('\n    end,', a) + len('\n    end,')
    lua.execute(adapt(source[a:b].rstrip(',')))
    lua.execute('''
        UpgradeTemplates={StructureUpgradeTemplates={[1]={}}}
        FailSafeUpgradeBaseManagerStructure=function(u, id) failsafeOrders=(failsafeOrders or 0)+1 end
        brain.GetFactionIndex=function() return 1 end
        brain.FindUpgradeBP=function(self,id) return nil end
        manager={AIBrain=brain, BaseName='Base'}
        manager.BaseManagerUpgrade=BaseManagerUpgrade
        function NewBlocked(id)
            return {UnitId=id, BaseName='Base', Dead=false, SetToUpgrade=false,
                IsUnitState=function() return false end,
                GetNumBuildOrders=function() return 0 end}
        end
    ''')
    return lua


class FailsafeWarnOnceTests(unittest.TestCase):
    def test_repeated_miss_warns_once_per_unit(self):
        lua = failsafe_runtime()
        lua.execute('''
            local u=NewBlocked('ueb0302')
            for i=1,30 do manager:BaseManagerUpgrade(u,'UNIT_9074') end
            assert(#warnings==1, 'expected 1 WARN, got '..#warnings)
            assert(string.find(warnings[1],'UNIT_9074',1,true))
            assert(u.CoopFailsafeNoUpgradeWarned==true)
        ''')

    def test_second_unit_gets_its_own_warning(self):
        lua = failsafe_runtime()
        lua.execute('''
            local a=NewBlocked('ueb0302'); local b=NewBlocked('ueb0302')
            for i=1,5 do manager:BaseManagerUpgrade(a,'UNIT_A'); manager:BaseManagerUpgrade(b,'UNIT_B') end
            assert(#warnings==2, 'expected 2 WARN, got '..#warnings)
        ''')

    def test_found_upgrade_still_orders_and_never_warns(self):
        lua = failsafe_runtime()
        lua.execute('''
            brain.FindUpgradeBP=function(self,id) return 'ueb0302' end
            local u=NewBlocked('ueb0202')
            manager:BaseManagerUpgrade(u,'UNIT_9074')
            assert(failsafeOrders==1 and #warnings==0)
            assert(u.CoopFailsafeNoUpgradeWarned==nil)
        ''')


if __name__ == '__main__':
    unittest.main()
