"""Exercise the real assist-thread handoff with stubbed FAF sim objects.
Not an engine scheduler, pathing, or save/load test.
"""
import unittest
from lupa import LuaRuntime
from test_source_probes import MOD, adapt_loops


class AssistHandoffTests(unittest.TestCase):
    def runtime(self):
        lua = LuaRuntime()
        lua.execute('''
            TableGetn=function(t) return #t end
            TableInsert=table.insert; TableEmpty=function(t) return #t==0 end
            categories={FACTORY=2, EXTERNALFACTORYUNIT=1, CONSTRUCTION=3}
            EntityCategoryContains=function(cat,u) return u.factory or false end
            CoopDiag={UnitEvent=function() end,Enabled=function() return false end}
            BMBC={GetOwnUnitsAroundPosition=function() return {} end}
            ParseEntityCategory=function(x) return x end
            AIUtils={}
            ScenarioInfo={Options={CAIOLogLevel=3,}}
            now=0; orders=0; stopCalls=0; guarded=nil
            GetGameTimeSeconds=function() return now/10 end
            factory={factory=true,Dead=false,building=true,IsUnitState=function(self,s) return self.building end}
            function mkleader(n, alive, building)
                local guards={}; for i=1,n do guards[i]={} end
                return {Dead=not alive, building=building, GetGuards=function() return guards end,
                        IsUnitState=function(self,s) return self.building end}
            end
            a=mkleader(2,true,true); b=mkleader(0,true,true)
            unit={Dead=false,GetGuardedUnit=function() return guarded end}
            manager={Position={},Radius=80,ConstructionEngineers={a,b}, PermanentAssisters={},enabled=true,
                ConstructionNeedsAssister=function(self) return self.enabled end,
                IsConstructionUnit=function(self,u) for _,v in ipairs(self.ConstructionEngineers) do if v==u then return true end end return false end}
            brain={BaseManagers={B=manager},PlatoonExists=function() return true end}
            platoon={PlatoonData={BaseName='B',Assist={Time=150}},GetBrain=function() return brain end,
                GetPlatoonUnits=function() return {unit} end,Stop=function() stopCalls=stopCalls+1 end}
            IssueGuard=function(units,target) orders=orders+1; guarded=target; lastTarget=target end
            WaitTicks=function() now=now+50; if onWait then onWait() end end
        ''')
        text = (MOD / 'AI/OpAI/BaseManagerPlatoonThreads.lua').read_text()
        start = text.index('local function ConstructionAssistLimit')
        end = text.index('function BaseManagerEngineerThread(platoon)', start)
        lua.execute(adapt_loops(text[start:end]).replace('ipairs(pairs(registry))', 'pairs(registry)') + '\nSlots=ConstructionAssistSlots')
        return lua

    def test_factory_busy_and_idle_switch_once_to_least_guarded_leader(self):
        for busy in (True, False):
            with self.subTest(busy=busy):
                lua=self.runtime(); lua.globals().busy=busy
                lua.execute('factory.building=busy; guarded=factory; BaseManagerAssistThread(platoon)')
                self.assertTrue(lua.eval('lastTarget==b'))
                self.assertEqual(lua.eval('orders'), 1)

    def test_disabled_assist_keeps_working_factory_guard(self):
        lua=self.runtime()
        lua.execute('manager.enabled=false; guarded=factory; BaseManagerAssistThread(platoon)')
        self.assertEqual(lua.eval('orders'),0)
        self.assertTrue(lua.eval('guarded==factory'))

    def test_permanent_guard_not_preempted(self):
        lua=self.runtime()
        lua.execute('manager.PermanentAssisters[unit]=true; guarded=factory; BaseManagerAssistThread(platoon)')
        self.assertEqual(lua.eval('orders'),0)
        self.assertTrue(lua.eval('manager.PermanentAssisters[unit]'))

    def test_avoids_dead_idle_and_self_leaders(self):
        lua=self.runtime()
        lua.execute('''
            a.Dead=true; b.building=false; unit.IsUnitState=function() return true end
            manager.ConstructionEngineers={a,b,unit}
            guarded=factory; BaseManagerAssistThread(platoon)
        ''')
        self.assertEqual(lua.eval('orders'),0)
        self.assertTrue(lua.eval('guarded==factory'))

    def test_existing_active_project_guard_is_not_interrupted(self):
        lua=self.runtime()
        lua.execute('guarded=a; BaseManagerAssistThread(platoon)')
        self.assertEqual(lua.eval('orders'),0)
        self.assertTrue(lua.eval('guarded==a'))

    def test_opt_in_limit_skips_saturated_leader(self):
        lua=self.runtime()
        lua.execute("ScenarioInfo.Options.CoopAssistHandoffLimit=2; a=mkleader(2,true,true); b=mkleader(2,true,true); manager.ConstructionEngineers={a,b}; guarded=factory; BaseManagerAssistThread(platoon)")
        self.assertEqual(lua.eval('orders'),0)
        self.assertTrue(lua.eval('guarded==factory'))

    def test_opt_in_limit_chooses_unsaturated_project(self):
        lua=self.runtime()
        lua.execute("ScenarioInfo.Options.CoopAssistHandoffLimit=2; a=mkleader(2,true,true); b=mkleader(1,true,true); manager.ConstructionEngineers={a,b}; guarded=factory; BaseManagerAssistThread(platoon)")
        self.assertEqual(lua.eval('orders'),1)
        self.assertTrue(lua.eval('lastTarget==b'))

    def test_limit_does_not_revoke_existing_or_permanent_guard(self):
        lua=self.runtime()
        lua.execute("ScenarioInfo.Options.CoopAssistHandoffLimit=2; guarded=a; BaseManagerAssistThread(platoon)")
        self.assertTrue(lua.eval('guarded==a and orders==0'))
        lua=self.runtime()
        lua.execute("ScenarioInfo.Options.CoopAssistHandoffLimit=2; manager.PermanentAssisters[unit]=true; guarded=factory; BaseManagerAssistThread(platoon)")
        self.assertTrue(lua.eval('guarded==factory and orders==0'))

    def test_disabled_or_invalid_limit_keeps_existing_handoff(self):
        for setting in [1, 5, '2']:
            lua=self.runtime(); lua.globals().setting=setting
            lua.execute("ScenarioInfo.Options.CoopAssistHandoffLimit=setting; a=mkleader(2,true,true); manager.ConstructionEngineers={a}; guarded=factory; BaseManagerAssistThread(platoon)")
            self.assertTrue(lua.eval('guarded==a and orders==1'))

    def test_same_tick_reservation_prevents_overbooking_and_releases_on_death(self):
        lua=self.runtime()
        lua.execute("""
            ScenarioInfo.Options.CoopAssistHandoffLimit=2
            a=mkleader(0,true,true)
            u1={Dead=false,GetGuardedUnit=function() return nil end}
            u2={Dead=false,GetGuardedUnit=function() return nil end}
            u3={Dead=false,GetGuardedUnit=function() return nil end}
            r1=Slots(manager,a,u1,true); r2=Slots(manager,a,u2,true)
            blocked=Slots(manager,a,u3,true); u1.Dead=true
            released=Slots(manager,a,u3,true)
        """)
        self.assertTrue(lua.eval('r1 and r2 and not blocked and released'))

    def test_reservation_expiry_and_completed_leader(self):
        lua=self.runtime()
        lua.execute("""
            ScenarioInfo.Options.CoopAssistHandoffLimit=2
            a=mkleader(1,true,true)
            u1={Dead=false,GetGuardedUnit=function() return nil end}
            u2={Dead=false,GetGuardedUnit=function() return nil end}
            r1=Slots(manager,a,u1,true); blocked=Slots(manager,a,u2,false)
            now=301; released=Slots(manager,a,u2,true)
            a.building=false; inactive=Slots(manager,a,u1,false)
        """)
        self.assertTrue(lua.eval('r1 and not blocked and released and not inactive'))

    def test_generic_idle_assist_respects_registered_leader_limit(self):
        lua=self.runtime()
        lua.execute("""
            ScenarioInfo.Options.CoopAssistHandoffLimit=2
            a=mkleader(2,true,true); b=mkleader(2,true,true)
            manager.ConstructionEngineers={a,b}; guarded=nil
            BaseManagerAssistThread(platoon)
        """)
        self.assertEqual(lua.eval('orders'),0)

    def test_lobby_option_defaults_to_disabled(self):
        from test_source_probes import ROOT
        lua=LuaRuntime()
        lua.execute((ROOT/'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        self.assertEqual(lua.execute("for _,v in ipairs(AIOpts) do if v.key=='CoopAssistHandoffLimit' then return v.default end end"),1)

    def test_late_project_is_detected_in_existing_loop(self):
        lua=self.runtime()
        lua.execute('''
            a.building=false; b.building=false; guarded=factory
            onWait=function() if now==50 then b.building=true end end
            BaseManagerAssistThread(platoon)
        ''')
        self.assertEqual(lua.eval('orders'),1)
        self.assertTrue(lua.eval('lastTarget==b'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
