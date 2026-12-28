"""Safety fallback: isolated execution of mod hooks, not an FAF simulation."""
import unittest
from lupa import LuaRuntime
from test_source_probes import MOD, adapt_loops


class EngineerSafetyTests(unittest.TestCase):
    def runtime(self):
        lua = LuaRuntime()
        lua.execute('''
            table.deepcopy=function(t) local c={} for k,v in pairs(t) do c[k]=v end return c end
            forks=0; kills=0; orders=0; checks=0
            unit={Dead=false, EngineerData={BaseName='old'},
                ForkThread=function() forks=forks+1 end,
                Kill=function() kills=kills+1 end}
            platoon={PlatoonData={BaseName='new'},GetPlatoonUnits=function() return {unit} end}
            BMBC={HighestFactoryLevelGreater=function() checks=checks+1; return true end}
            IssueGuard=function() orders=orders+1 end
            WaitTicks=function() error('unexpected waiting') end
        ''')
        text = (MOD / 'AI/OpAI/BaseManagerPlatoonThreads.lua').read_text()
        lua.execute(adapt_loops(text[text.index('function EngineerUpgradeBehavior(platoon)'):]))
        return lua

    def test_hook_does_not_fork_kill_or_order(self):
        # The fallback never examines factory, cap or production state. This
        # checks the no-op itself, not actual ordering/cancellation in FAF.
        lua = self.runtime()
        lua.execute('EngineerUpgradeBehavior(platoon); EngineerUpgradeThread(unit)')
        self.assertEqual(lua.eval('kills'), 0)
        self.assertEqual(lua.eval('forks'), 0)
        self.assertEqual(lua.eval('orders'), 0)
        self.assertEqual(lua.eval('checks'), 0)
        self.assertEqual(lua.eval('unit.EngineerData.BaseName'), 'new')

    def test_dead_unit_metadata_is_not_changed(self):
        lua = self.runtime()
        lua.execute('unit.Dead=true; EngineerUpgradeBehavior(platoon); EngineerUpgradeThread(unit)')
        self.assertEqual(lua.eval('unit.EngineerData.BaseName'), 'old')
        self.assertEqual(lua.eval('kills'), 0)

    def test_not_a_new_scheduler_or_production_policy(self):
        lua = self.runtime()
        lua.execute('''
            unit.UpgradeThread='old-handle'
            platoon.PlatoonData={BaseName='B'}
            EngineerUpgradeBehavior(platoon)
            EngineerUpgradeThread(unit)
        ''')
        self.assertEqual(lua.eval('unit.UpgradeThread'), 'old-handle')
        self.assertEqual(lua.eval('forks'), 0)
        self.assertEqual(lua.eval('kills'), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
