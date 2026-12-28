"""Diagnostic module and real hook snippets with stubs; not a FAF engine test."""
import unittest
from lupa import LuaRuntime
from test_source_probes import ROOT
import test_assist_handoff

MODULE=(ROOT/'Campaign_AI_Overhaul/lua/CoopAssistDiagnostics.lua').read_text()

class AssistDiagnosticsTests(unittest.TestCase):
    def runtime(self):
        l=LuaRuntime();l.execute('''
        table.getn=function(t) return #t end; ScenarioInfo={Options={CAIOLogLevel=3,}}; logs={}; now=0
        LOG=function(s) table.insert(logs,s) end; GetGameTimeSeconds=function() return now end
        target={EntityId=8,UnitId='target',Dead=false,GetGuards=function() return {} end,
           IsUnitState=function() return true end,GetFractionComplete=function() return 0.5 end}
        unit={EntityId=7,UnitId='engineer',BaseName='B',Dead=false,
           GetGuardedUnit=function() return target end,IsIdleState=function() return false end,
           IsUnitState=function(self,s) return s=='Building' end}
        brain={GetArmyIndex=function() return 3 end}; unit.Brain=brain
        manager={ConstructionEngineers={target},PermanentAssisters={},ConstructionAssistBool=true,
           CoopConstructionAssistReservations={[unit]={leader=target}}}
        ''');l.execute(MODULE);return l

    def test_disabled_and_two_opt_in_options(self):
        l=self.runtime();l.execute("Decision(brain,unit,manager,'x'); Order(brain,unit,manager,target,'guard','generic'); Snapshot(brain)")
        self.assertEqual(l.eval('#logs'),0)
        l.execute("ScenarioInfo.Options.CoopAssistDiagnostics=2; Order(brain,unit,manager,target,'guard','generic')")
        self.assertEqual(l.eval('#logs'),0)

    def test_selection_order_snapshot_and_completion_are_observations(self):
        l=self.runtime();l.execute('''ScenarioInfo.Options={CAIOLogLevel=3,CoopAIDiagnostics=2,CoopAssistDiagnostics=2,CoopAssistHandoffLimit=2}
        Decision(brain,unit,manager,'generic_assist_selected'); Decision(brain,unit,manager,'generic_assist_selected')
        Order(brain,unit,manager,target,'guard','generic'); Snapshot(brain); Snapshot(brain)''')
        s=l.eval("table.concat(logs,'\\n')")
        for x in ['reason=generic_assist_selected','limit_option=2','target=8','target_guards=0','raw_reservations=1','guarded=8','target_progress=0.5']:
            self.assertIn(x,s)
        self.assertEqual(l.eval('#logs'),3)
        l.execute('now=120; Snapshot(brain)')
        self.assertIn('reason=timeout outcome=unknown',l.eval("table.concat(logs,'\\n')"))

    def test_missing_methods_and_errors_are_contained(self):
        l=self.runtime();l.execute('''ScenarioInfo.Options={CAIOLogLevel=3,CoopAIDiagnostics=2,CoopAssistDiagnostics=2}
        target.GetGuards=function() error('bad') end; unit.GetGuardedUnit=function() error('bad') end
        Order(brain,unit,manager,target,'repair','conditional'); Snapshot(brain)''')
        s=l.eval("table.concat(logs,'\\n')")
        self.assertIn('target_guards=read_error',s);self.assertIn('guarded=read_error',s)
        l.execute("unit.Brain=nil; unit.GetAIBrain=function() error('bad') end; Slot(unit,manager,target,'capacity',2,2)")

    def test_capacity_and_event_budget(self):
        l=self.runtime();l.execute('''ScenarioInfo.Options={CAIOLogLevel=3,CoopAIDiagnostics=2,CoopAssistDiagnostics=2}
        for i=1,65 do local u={EntityId=i,Dead=false}; Order(brain,u,manager,target,'guard','generic') end
        for i=1,1500 do Decision(brain,unit,manager,'r'..i) end''')
        s=l.eval("table.concat(logs,'\\n')")
        self.assertIn('watch_skipped',s); self.assertIn('event_limit',s)
        self.assertEqual(l.eval('#logs'),1201)

    def test_slot_records_actual_capacity_count(self):
        l=self.runtime();l.execute("ScenarioInfo.Options={CAIOLogLevel=3,CoopAIDiagnostics=2,CoopAssistDiagnostics=2}; Slot(unit,manager,target,'capacity',2,2); Slot(unit,manager,target,'capacity',2,2)")
        self.assertEqual(l.eval('#logs'),1)
        self.assertIn('leader=8 guards_plus_pending=2 limit=2',l.eval('logs[1]'))

    def test_real_handoff_hook_same_orders_with_diagnostics_enabled(self):
        outputs=[]
        for enabled in (False,True):
            l=test_assist_handoff.AssistHandoffTests().runtime()
            l.execute('''table.getn=function(t) return #t end; logs={}; LOG=function(s) table.insert(logs,s) end
            brain.GetArmyIndex=function() return 2 end; unit.Brain=brain; unit.EntityId=7; unit.UnitId='e'; unit.BaseName='B'
            a.EntityId=8; b.EntityId=9; factory.EntityId=10
            ScenarioInfo.Options={CAIOLogLevel=3,CoopAssistHandoffLimit=2}
            ''')
            l.execute(MODULE+'\nCoopAssist={Order=Order,Decision=Decision,Slot=Slot}')
            if enabled:l.execute('ScenarioInfo.Options.CoopAIDiagnostics=2; ScenarioInfo.Options.CoopAssistDiagnostics=2')
            l.execute('guarded=factory; BaseManagerAssistThread(platoon)')
            outputs.append((l.eval('orders'),l.eval('lastTarget==b'),l.eval('stopCalls')))
            if enabled:self.assertIn('path=factory_handoff',l.eval("table.concat(logs,'\\n')"))
        self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0][0],1)

    def test_hook_points_and_default(self):
        p=(ROOT/'Campaign_AI_Overhaul/hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua').read_text()
        for part in ['"conditional"','"permanent_factory"','"factory_handoff"','"generic"','"group_engineer"','"generic_no_candidate"','"factory_assist_delegated"']:
            self.assertIn(part,p)
        l=LuaRuntime();l.execute((ROOT/'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        self.assertEqual(l.execute("for _,v in ipairs(AIOpts) do if v.key=='CoopAssistDiagnostics' then return v.default end end"),1)

if __name__=='__main__':unittest.main()
