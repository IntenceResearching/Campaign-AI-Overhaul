"""Regression probes with the exact FAF ConditionalBuildManager; not an in-game test."""
import unittest
from pathlib import Path
from lupa import LuaRuntime
from test_source_probes import MOD, ROOT, adapt_loops

FAF = ROOT / '.cache/audit/fa-f643861f1a37c4f7d72d66582d7cd495c442a515'

class ConditionalBuildFix(unittest.TestCase):
    def setUp(self):
        manager = FAF/'lua/AI/OpAI/ConditionalBuildManager.lua'
        if not manager.exists(): self.skipTest('exact FAF source snapshot required')
        self.lua=LuaRuntime()
        self.lua.execute('''
        ClassSimple=function(t) return function() local obj=setmetatable({}, {__index=t}); obj:__init(); return obj end end
        table.foreachi=function(t,f) for i,v in ipairs(t) do f(i,v) end end
        TableEmpty=function(t) return next(t)==nil end; TableInsert=table.insert; TableRemove=table.remove
        TableRandom=function(t) return t[1] end
        ScenarioInfo={Options={CAIOLogLevel=3,}, UnitNames={[1]={}}}; Scenario={Armies={A={Units={}}}}
        ScenarioUtils={FindUnit=function(name) if name=='missing' then return nil end return {type='bp',Position={1,0,2}} end}
        triggers={}; TriggerFile={CreateUnitDestroyedTrigger=function(cb,u) triggers[u]=cb end, RemoveUnitTrigger=function(u,cb) triggers[u]=nil end}
        WaitTicks=function() end; WaitSeconds=function() end
        ForkThread=function(f) pending=f end
        IssueToUnitClearCommands=function() end; IssueRepair=function(us,target) repaired=target end
        ConditionalBuilderDead=function(u) manager.ConditionalBuildManager:DecrementAssisting() end
        brain={Name='A', BaseManagers={},GetArmyIndex=function() return 1 end,
          PlatoonExists=function() return true end, BuildStructure=function(self,u,bp,pos) ordered=bp end,
          MakePlatoon=function() return {StopAI=function() end,SetPlatoonData=function() end,
           ForkThread=function(self,f) callbacks=(callbacks or 0)+1 end,
           ForkAIThread=function(self,f) plans=(plans or 0)+1 end} end,
          AssignUnitsToPlatoon=function() end}
        engineer={Brain=brain,Dead=false, GetGuardedUnit=function() return nil end,
          CanBuild=function(self,bp) return true end, IsIdleState=function() return true end}
        platoon={PlatoonData={BaseName='B'}, GetBrain=function() return brain end,GetPlatoonUnits=function() return {engineer} end}
        product={Brain=brain,Dead=false,BeenDestroyed=function(self) return self.Dead end,
          AddUnitCallback=function(self,cb,event) self.done=cb end}
        manager={ConditionalBuildManager=ConditionalBuildManager, ConditionalBuildTable={}}
        ''')
        self.lua.execute(manager.read_text())
        self.lua.execute("manager.ConditionalBuildManager=ConditionalBuildManager(); brain.BaseManagers.B=manager")
        source=(MOD/'AI/OpAI/BaseManagerPlatoonThreads.lua').read_text()
        start=source.index('function EngineerOnStartBuild(');end=source.index('function EngineerOnFailedToBuild(',start)
        self.lua.execute(adapt_loops(source[start:end]))
        start=source.index('function CanConditionalBuild(');end=source.index('function PermanentFactoryAssist(',start)
        self.lua.execute(adapt_loops(source[start:end]))

    def test_request_started_assist_success_keepalive_and_lock(self):
        l=self.lua
        l.execute('''manager.ConditionalBuildTable={{name='experiment',data={Amount=1,KeepAlive=true,MaxAssist=2,WaitSecondsAfterDeath=8,FormCallbacks={function() end},PlatoonAIFunction=function() end,PlatoonData={}}}}''')
        self.assertTrue(l.eval('CanConditionalBuild(platoon)'))
        l.execute('DoConditionalBuild(platoon)')
        self.assertTrue(l.eval('ordered=="bp" and manager.ConditionalBuildManager.IsInitiated and manager.ConditionalBuildManager.MainBuilder==engineer'))
        l.execute('EngineerOnStartBuild(engineer,product)')
        self.assertTrue(l.eval('manager.ConditionalBuildManager.IsBuilding and not manager.ConditionalBuildManager.IsInitiated and manager.ConditionalBuildManager.Unit==product and product.ConditionalBuildManager==manager.ConditionalBuildManager'))
        self.assertTrue(l.eval('manager.ConditionalBuildManager:NeedsMoreBuilders()'))
        l.execute('AssistConditionalBuild(platoon)')
        self.assertTrue(l.eval('repaired==product and manager.ConditionalBuildManager.NumAssisting==2'))
        l.execute('product.done(product)')
        self.assertTrue(l.eval('#manager.ConditionalBuildTable==0 and not manager.ConditionalBuildManager.IsBuilding and callbacks==1 and plans==1 and ScenarioInfo.ConditionalBuildLocks.experiment'))
        l.execute('ConditionalBuildDied(product); triggers[product](product); pending()')
        self.assertTrue(l.eval('#manager.ConditionalBuildTable==1 and manager.ConditionalBuildTable[1].data.KeepAlive and not ScenarioInfo.ConditionalBuildLocks.experiment'))

    def test_retry_dead_and_unavailable_conditions(self):
        l=self.lua
        l.execute("manager.ConditionalBuildTable={{name='experiment',data={Retry=true,BuildCondition=function() return true end}}}; cb=manager.ConditionalBuildManager; cb.IsBuilding=true; cb.Unit=product; cb.Index=1; product.Dead=true")
        self.assertTrue(l.eval('CanConditionalBuild(platoon)'))
        self.assertTrue(l.eval('#manager.ConditionalBuildTable==1 and not cb.IsBuilding and cb.Index==1'))
        l.execute('cb.IsInitiated=true; cb.MainBuilder=engineer')
        self.assertFalse(l.eval('CanConditionalBuild(platoon)'))
        l.execute("cb.IsInitiated=false; ScenarioInfo.ConditionalBuildLocks={experiment=true}")
        self.assertFalse(l.eval('CanConditionalBuild(platoon)'))

    def test_no_retry_removes_dead_and_empty_list_does_not_error(self):
        l=self.lua
        l.execute("manager.ConditionalBuildTable={{name='experiment',data={Retry=false}}}; cb=manager.ConditionalBuildManager; cb.IsBuilding=true; cb.Unit=product; cb.Index=1; product.Dead=true")
        self.assertFalse(l.eval('CanConditionalBuild(platoon)'))
        self.assertTrue(l.eval('#manager.ConditionalBuildTable==0 and cb.Index==0'))

    def test_engineer_death_callback_uses_same_faf_manager(self):
        text=(FAF/'lua/AI/OpAI/BaseManagerPlatoonThreads.lua').read_text()
        start=text.index('function ConditionalBuilderDead(')
        end=text.index('function ConditionalBuildDied(',start)
        self.lua.execute(text[start:end])
        self.lua.execute('engineer.BaseName="B"; engineer.GetAIBrain=function() return brain end; manager.ConditionalBuildManager.NumAssisting=2; ConditionalBuilderDead(engineer)')
        self.assertEqual(self.lua.eval('manager.ConditionalBuildManager.NumAssisting'),1)

    def test_success_decrements_amount_without_discarding_next_build(self):
        l=self.lua
        l.execute("manager.ConditionalBuildTable={{name='experiment',data={Amount=2,PlatoonData={}}}}; CanConditionalBuild(platoon); DoConditionalBuild(platoon); EngineerOnStartBuild(engineer,product); product.done(product)")
        self.assertTrue(l.eval('#manager.ConditionalBuildTable==1 and manager.ConditionalBuildTable[1].data.Amount==1 and not manager.ConditionalBuildManager.IsBuilding'))
        self.assertTrue(l.eval('CanConditionalBuild(platoon)'))

    def test_no_legacy_manager_reference(self):
        source=(MOD/'AI/OpAI/BaseManagerPlatoonThreads.lua').read_text()
        self.assertNotIn('bManager.ConditionalBuildData',source)

if __name__=='__main__': unittest.main()
