"""Engineering/targeting source probes. No game engine or scheduling emulation."""
from pathlib import Path
import unittest
from lupa import LuaRuntime, LuaError
from test_source_probes import MOD, ROOT, adapt_loops, function_source


class EngineeringProbes(unittest.TestCase):
    def test_assist_without_optional_data_crashes_before_task_selection(self):
        lua = LuaRuntime()
        lua.execute('''
            CoopDiag={UnitEvent=function() end}
            local brain={BaseManagers={B={Position={0,0,0},Radius=80}}}
            platoon={PlatoonData={BaseName='B'},Stop=function() end,
                GetBrain=function() return brain end,
                GetPlatoonUnits=function() return {{}} end}
        ''')
        lua.execute(adapt_loops(function_source('AI/OpAI/BaseManagerPlatoonThreads.lua',
            'BaseManagerAssistThread', 'BaseManagerEngineerThread')))
        with self.assertRaises(LuaError) as ctx:
            lua.execute('BaseManagerAssistThread(platoon)')
        self.assertIn('assistData', str(ctx.exception))

    def test_sacu_has_no_conditional_build_dispatch(self):
        source = function_source('AI/OpAI/BaseManagerPlatoonThreads.lua',
            'BaseManagerSingleACUPlatoon', 'CanConditionalBuild')
        self.assertNotIn('DoConditionalBuild(', source)
        self.assertNotIn('AssistConditionalBuild(', source)
        self.assertIn('BaseManagerAssistThread(platoon)', source)

    def test_hunter_reissues_attack_to_unchanged_target(self):
        path = ROOT / '.cache/fa/lua/ScenarioPlatoonAI.lua'
        if not path.exists():
            self.skipTest('Requires FAF source checkout; see engineering audit for pinned commit')
        text = path.read_text()
        source = text[text.index('function CategoryHunterPlatoonAI('):text.index('function StartBaseEngineerThread(')]
        lua = LuaRuntime()
        lua.execute('''
            attacks=0; iterations=0
            local target={GetPosition=function() return {5,0,0} end}
            local enemy={GetListOfUnits=function() return {target} end}
            GetHumanEnemies=function() return {enemy} end
            table.shuffle=function(t) return t end
            table.empty=function(t) return #t==0 end
            VDist3=function() return 5 end
            Random=function() return 100 end
            WaitSeconds=function() iterations=iterations+1 end
            local brain={PlatoonExists=function() return iterations<2 end,GetArmyIndex=function() return 2 end}
            platoon={PlatoonData={CategoryList={'EXPERIMENTAL'}},
                GetBrain=function() return brain end,GetPlatoonUnits=function() return {} end,
                GetPlatoonPosition=function() return {0,0,0} end,Stop=function() end,
                AttackTarget=function() attacks=attacks+1 end}
        ''')
        lua.execute(adapt_loops(source))
        lua.execute('CategoryHunterPlatoonAI(platoon)')
        self.assertEqual(lua.eval('attacks'), 2)

    def test_hunter_without_category_target_uses_generic_aggressive_move(self):
        path = ROOT / '.cache/fa/lua/ScenarioPlatoonAI.lua'
        if not path.exists():
            self.skipTest('Requires FAF source checkout')
        text = path.read_text()
        source = text[text.index('function CategoryHunterPlatoonAI('):text.index('function StartBaseEngineerThread(')]
        lua = LuaRuntime()
        lua.execute('''
            moves=0; done=false
            local target={GetPosition=function() return {5,0,0} end}
            GetHumanEnemies=function() return {} end
            table.shuffle=function(t) return t end
            categories={ALLUNITS=2,WALL=1}
            Random=function() return 100 end
            WaitSeconds=function() done=true end
            local brain={PlatoonExists=function() return not done end,GetArmyIndex=function() return 2 end}
            platoon={PlatoonData={CategoryList={'EXPERIMENTAL'}},
                GetBrain=function() return brain end,GetPlatoonUnits=function() return {} end,
                GetPlatoonPosition=function() return {0,0,0} end,Stop=function() end,
                FindClosestUnit=function() return target end,
                AggressiveMoveToLocation=function() moves=moves+1 end}
        ''')
        lua.execute(adapt_loops(source))
        lua.execute('CategoryHunterPlatoonAI(platoon)')
        self.assertEqual(lua.eval('moves'), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
