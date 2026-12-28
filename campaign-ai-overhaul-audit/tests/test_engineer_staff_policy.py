"""Staffing/pool-first behavior on Lua stubs; not a FAF engine test."""
import unittest
from lupa import LuaRuntime
from test_source_probes import ROOT, MOD, adapt_loops

POLICY = (ROOT / 'Campaign_AI_Overhaul/lua/CoopEngineerStaffPolicy.lua').read_text()


class EngineerStaffPolicyTests(unittest.TestCase):
    def runtime(self):
        lua = LuaRuntime()
        lua.execute('''
          table.getn=function(t) return #t end
          ScenarioInfo={Options={CAIOLogLevel=3,}}; logs={}; now=0; attempts=0; checks=0; form=true
          LOG=function(s) table.insert(logs,s) end; GetGameTimeSeconds=function() return now end
          pool={CanFormPlatoon=function(self,template,size,loc,radius)
             attempts=attempts+1; assert(size==1 and loc[1]==10 and radius==40); return form end}
          work={BuilderName='T2BaseManaqer_EngineersWork_B',LocationType='B',
              Priority=1200,RequiresConstruction=false,PlatoonHandles={false},
              BuildConditions={{'/lua/editor/basemanagerbuildconditions.lua','BaseManagerNeedsEngineers',{'B'}},
                               {'/lua/editor/basemanagerbuildconditions.lua','BaseActive',{'B'}}},
              PlatoonTemplate={'EngineerThing','NoPlan',{'ual0208',1,5,'Support','None'}}}
          brain={BaseManagers={B={Active=true,CurrentEngineerCount=1,EngineerQuantity=3,
                     GetEngineersBuilding=function() return 0 end}},
             PBM={Locations={{LocationType='B',Location={10,0,0},Radius=40}},Platoons={Land={work}}},
             GetArmyIndex=function() return 4 end,
             GetPersonality=function() return {GetPlatoonSize=function() return 1 end} end,
             GetPlatoonUniquelyNamed=function() return pool end,
             PBMHandleAvailable=function(self,b) return b.PlatoonHandles[1]==false end,
             PBMCheckBuildConditions=function(self,b) checks=checks+1; return true end}
        ''')
        lua.execute(POLICY)
        return lua

    def test_disabled_does_not_check_pool(self):
        l=self.runtime(); self.assertFalse(l.eval("PreferExistingPool(brain,'B')"))
        self.assertEqual(l.eval('attempts'),0)

    def test_real_work_builder_blocks_only_when_formable(self):
        l=self.runtime();l.execute('ScenarioInfo.Options.CoopEngineerPoolFirst=2')
        self.assertTrue(l.eval("PreferExistingPool(brain,'B')"))
        self.assertEqual(l.eval('work.PlatoonTemplate[3][2]'),1)
        l.execute('form=false')
        self.assertFalse(l.eval("PreferExistingPool(brain,'B')"))

    def test_inactive_full_handle_and_conditions_fail_open(self):
        l=self.runtime();l.execute('ScenarioInfo.Options.CoopEngineerPoolFirst=2')
        for modification in (
            'brain.BaseManagers.B.Active=false',
            'brain.BaseManagers.B.CurrentEngineerCount=3',
            'work.PlatoonHandles[1]={}',
            'work.Priority=0',
            "work.LocationType='Other'",
            'brain.PBMCheckBuildConditions=function() return false end',
        ):
            x=self.runtime();x.execute('ScenarioInfo.Options.CoopEngineerPoolFirst=2; '+modification)
            self.assertFalse(x.eval("PreferExistingPool(brain,'B')"),modification)

    def test_missing_or_exception_fails_open(self):
        for modification in (
            'brain.PBM=nil',
            'brain.PBM.Locations={}',
            'brain.GetPlatoonUniquelyNamed=function() return nil end',
            'pool.CanFormPlatoon=function() error("engine unavailable") end',
            'work.PlatoonTemplate[3][2]=-1',
            'work.PlatoonTemplate[4]={"bad",0,0}',
            "work.BuildConditions[1][3][1]='default_brain'",
            "work.BuildConditions[3]={'custom','Check',{'B'}}",
        ):
            l=self.runtime();l.execute('ScenarioInfo.Options.CoopEngineerPoolFirst=2; '+modification)
            self.assertFalse(l.eval("PreferExistingPool(brain,'B')"),modification)

    def test_bounded_log_does_not_affect_result(self):
        l=self.runtime();l.execute('ScenarioInfo.Options={CAIOLogLevel=3,CoopEngineerPoolFirst=2,CoopAIDiagnostics=2}')
        l.execute("PreferExistingPool(brain,'B'); PreferExistingPool(brain,'B')")
        self.assertEqual(l.eval('#logs'),1)
        self.assertIn('production_deferred',l.eval('logs[1]'))
        l.execute("now=30; PreferExistingPool(brain,'B')")
        self.assertEqual(l.eval('#logs'),2)

    def test_real_factory_condition_keeps_original_or_defers(self):
        l=self.runtime()
        l.execute('''CoopStaff={PreferExistingPool=PreferExistingPool}
           categories={AIR=1,LAND=2,NAVAL=3}; ParseEntityCategory=function() return 0 end
           GetOwnUnitsAroundPosition=function() return {{cat=1}} end
           EntityCategoryContains=function(cat,u) return cat==u.cat end
        ''')
        src=(MOD/'editor/BaseManagerBuildConditions.lua').read_text()
        start=src.index('function FactoryCountAndNeed(');end=src.index('function GateCountAndNeed(',start)
        l.execute(adapt_loops(src[start:end]))
        self.assertTrue(l.eval("FactoryCountAndNeed(brain,2,1,'Air','B')"))
        l.execute('ScenarioInfo.Options.CoopEngineerPoolFirst=2')
        self.assertFalse(l.eval("FactoryCountAndNeed(brain,2,1,'Air','B')"))
        l.execute('form=false')
        self.assertTrue(l.eval("FactoryCountAndNeed(brain,2,1,'Air','B')"))
        l.execute('brain.BaseManagers.B.CurrentEngineerCount=3')
        self.assertFalse(l.eval("FactoryCountAndNeed(brain,2,1,'Air','B')"))

    def test_quota_minimum_preserves_zero_higher_and_scenario_var(self):
        l=LuaRuntime();l.execute('''ScenarioInfo={Options={CAIOLogLevel=3,},VarTable={}}
          BaseManagerTemplate={SetTotalEngineerCount=function(self,n)
             self.EngineerQuantity=n; ScenarioInfo.VarTable[self.BaseName..'_EngineerNumber']=n end}
          manager={BaseName='B'}''')
        src=(MOD/'AI/OpAI/BaseManager.lua').read_text()
        start=src.index('    SetTotalEngineerCount = function(self, num)')
        end=src.index('\n    end,',start)+len('\n    end')
        snippet=src[start:end].replace('    SetTotalEngineerCount = function(self, num)','function TestSet(self, num)',1)
        l.execute(snippet)
        l.execute('TestSet(manager,1)');self.assertEqual(l.eval('manager.EngineerQuantity'),1)
        l.execute('ScenarioInfo.Options.CoopEngineerMinimum=3; TestSet(manager,1)')
        self.assertEqual(l.eval('manager.EngineerQuantity'),3)
        self.assertEqual(l.eval("ScenarioInfo.VarTable['B_EngineerNumber']"),3)
        l.execute('TestSet(manager,0)');self.assertEqual(l.eval('manager.EngineerQuantity'),0)
        l.execute('TestSet(manager,8)');self.assertEqual(l.eval('manager.EngineerQuantity'),8)
        l.execute('ScenarioInfo.Options.CoopEngineerMinimum=100; TestSet(manager,1)')
        self.assertEqual(l.eval('manager.EngineerQuantity'),1)

    def test_options_default_disabled_and_hook_registered(self):
        l=LuaRuntime();l.execute((ROOT/'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        expectations={'CoopEngineerMinimum':5,'CoopEngineerPoolFirst':1}
        for key, expected in expectations.items():
            self.assertEqual(l.execute('for _,v in ipairs(AIOpts) do if v.key==... then return v.default end end',key),expected)
        src=(MOD/'editor/BaseManagerBuildConditions.lua').read_text()
        self.assertIn("/lua/CoopEngineerStaffPolicy.lua",src)
        self.assertIn('CoopStaff.PreferExistingPool(aiBrain, baseName)',src)


if __name__ == '__main__':
    unittest.main()
