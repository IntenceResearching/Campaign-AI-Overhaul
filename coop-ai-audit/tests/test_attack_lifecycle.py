"""Bounded observational trace; Lua stubs, not the FAF scheduler or engine."""
import unittest
from lupa import LuaRuntime
from test_source_probes import ROOT

class LifecycleTest(unittest.TestCase):
    def setup_runtime(self):
        lua=LuaRuntime()
        lua.execute('''
        table.getn=function(t) return #t end; math.mod=math.fmod
        ScenarioInfo={Options={CAIOLogLevel=3,}}; logs={}; threads={}; now=0; reads=0
        GetGameTimeSeconds=function() return now end
        LOG=function(s) table.insert(logs,s) end
        ForkThread=function(fn,...) local co=coroutine.create(fn); table.insert(threads,co); assert(coroutine.resume(co,...)); return co end
        WaitTicks=function(t) coroutine.yield(t) end
        advance=function() now=now+5; for _,c in ipairs(threads) do if coroutine.status(c)~='dead' then local ok,e=coroutine.resume(c); assert(ok,e) end end end
        u1={EntityId=1,UnitId='a',Dead=false}; u2={EntityId=2,UnitId='b',Dead=false}
        units={u1}; exists=true
        platoon={BuilderName='child',PlatoonData={LocationType='base'},GetPlatoonUnits=function() reads=reads+1; return units end}
        brain={AttackData={PlatoonCount={master=1}},PlatoonNameCounter={},PBM={Platoons={}},GetArmyIndex=function() return 2 end,PlatoonExists=function() return exists end}
        ''')
        lua.execute((ROOT/'Campaign_AI_Overhaul/lua/CoopAttackLifecycle.lua').read_text())
        return lua

    def test_disabled_no_reads_or_threads(self):
        l=self.setup_runtime(); l.execute("Start(brain,platoon,'master'); Snapshot(brain); PBMDestroyed(brain,platoon); Combine(brain,'master',{platoon})")
        self.assertEqual(l.eval('#threads + #logs + reads'),0)
        l.execute("ScenarioInfo.Options.CoopAttackLifecycle=2; Start(brain,platoon,'master')")
        self.assertEqual(l.eval('#threads'),0)

    def test_membership_death_and_absent_are_only_observations(self):
        l=self.setup_runtime();l.execute('ScenarioInfo.Options={CAIOLogLevel=3,CoopAttackLifecycle=2,CoopAIDiagnostics=2}; Start(brain,platoon,"master"); units={u2}; advance(); u1.Dead=true; exists=false; advance(); u2.Dead=true; advance()')
        s=l.eval("table.concat(logs,'\\n')")
        for part in ['member_seen','member_left','member_joined','unit_dead_observed','platoon_absent','observed_cohort_dead','coverage=sampled_only','platoon_loss=unproven','cause=unknown','reason=observed_cohort_dead']:
            self.assertIn(part,s)
        self.assertEqual(l.eval("coroutine.status(threads[1])"),'dead')

    def test_counters_absent_empty_and_callback(self):
        l=self.setup_runtime();l.execute('ScenarioInfo.Options={CAIOLogLevel=3,CoopAttackLifecycle=2,CoopAIDiagnostics=2}; Snapshot(brain); PBMDestroyed(brain,platoon)')
        s=l.eval("table.concat(logs,'\\n')")
        self.assertIn('field=PlatoonCount name=master value=1',s)
        self.assertIn('field=AMPlatoonCount status=absent',s)
        self.assertIn('reason=unknown before_handle_release=true',s)
        l.execute('brain.AttackData.AMPlatoonCount={}; now=30; Snapshot(brain)')
        self.assertIn('field=AMPlatoonCount status=present entries=0',l.eval("table.concat(logs,'\\n')"))

    def test_snapshot_is_throttled_per_army(self):
        l=self.setup_runtime();l.execute('ScenarioInfo.Options={CAIOLogLevel=3,CoopAttackLifecycle=2,CoopAIDiagnostics=2}; Snapshot(brain); Snapshot(brain)')
        n=l.eval('#logs')
        l.execute('now=29; Snapshot(brain)'); self.assertEqual(l.eval('#logs'),n)
        l.execute('now=30; Snapshot(brain)'); self.assertEqual(l.eval('#logs'),n*2)

    def test_limit_released_and_sampling_timeout(self):
        l=self.setup_runtime();l.execute('ScenarioInfo.Options={CAIOLogLevel=3,CoopAttackLifecycle=2,CoopAIDiagnostics=2}; for i=1,5 do Start(brain,platoon,"master") end')
        self.assertEqual(l.eval('#threads'),4)
        self.assertIn('reason=active_limit',l.eval("table.concat(logs)"))
        l.execute('for i=1,119 do advance() end; Start(brain,platoon,"master")')
        self.assertEqual(l.eval('#threads'),5)
        self.assertIn('reason=sample_limit loss=unknown',l.eval("table.concat(logs)"))

    def test_unit_cap_and_failed_reads(self):
        l=self.setup_runtime(); l.execute('''ScenarioInfo.Options={CAIOLogLevel=3,CoopAttackLifecycle=2,CoopAIDiagnostics=2}; units={}; for i=1,81 do units[i]={EntityId=i,Dead=false} end; Start(brain,platoon,'master'); platoon.GetPlatoonUnits=function() error('bad') end; advance()''')
        s=l.eval("table.concat(logs,'\\n')")
        self.assertIn('trace_truncated',s); self.assertIn('reason=members_read_error loss=unknown',s)
        self.assertEqual(l.eval("coroutine.status(threads[1])"),'dead')

    def test_combine_and_disband_with_survivor_are_not_loss(self):
        l=self.setup_runtime(); l.execute('''
            ScenarioInfo.Options={CAIOLogLevel=3,CoopAttackLifecycle=2,CoopAIDiagnostics=2}
            Start(brain,platoon,'master'); Combine(brain,'other',{platoon})
            PBMDestroyed(brain,platoon); PBMReleased(brain,platoon)
            exists=false; advance()
        ''')
        s=l.eval("table.concat(logs,'\\n')")
        for item in ('combine_child','pbm_destroy_callback','pbm_release_observed','platoon_absent','member_left'):
            self.assertIn(item,s)
        self.assertNotIn('observed_cohort_dead',s)
        self.assertFalse(l.eval('u1.Dead'))

    def test_release_and_lock_changes_do_not_imply_loss(self):
        l=self.setup_runtime(); l.execute('''
            ScenarioInfo.Options={CAIOLogLevel=3,CoopAttackLifecycle=2,CoopAIDiagnostics=2}
            ScenarioInfo.AMLockTable={master=true}
            platoon.PlatoonData.BuilderName='child'
            brain.PlatoonNameCounter.child=0
            brain.PBM.Platoons={Land={{PlatoonHandles={false}}}}
            Start(brain,platoon,'master'); PBMReleased(brain,platoon)
            ScenarioInfo.AMLockTable.master=false; advance()
        ''')
        s=l.eval("table.concat(logs,'\\n')")
        self.assertIn('pbm_release_observed',s)
        self.assertIn('remaining_matching_handles=0 named_count=0 reason=unknown',s)
        self.assertIn('lock_change_observed',s)
        self.assertIn('before=true after=false reason=unknown',s)
        self.assertNotIn('observed_cohort_dead',s)

    def test_diagnostic_counter_uses_actual_table_and_lifecycle_default(self):
        src=(ROOT/'Campaign_AI_Overhaul/lua/CoopAIDiagnostics.lua').read_text()
        self.assertIn('brain.AttackData.PlatoonCount or {}',src)
        l=LuaRuntime();l.execute((ROOT/'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        self.assertEqual(l.execute("for _,v in ipairs(AIOpts) do if v.key=='CoopAttackLifecycle' then return v.default end end"),1)

    def test_runtime_source_hooks_and_options(self):
        am=(ROOT/'Campaign_AI_Overhaul/hook/lua/AI/AttackManager.lua').read_text()
        pbm=(ROOT/'Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua').read_text()
        self.assertLess(am.index('CoopLife.Start('),am.index('tempPlatoon:ForkAIThread('))
        self.assertLess(pbm.index('CoopLife.PBMDestroyed('),pbm.index('self:PBMRemoveHandle(platoon)'))
        self.assertIn('CoopLife.Snapshot(self)',pbm)
        self.assertIn("key = 'CoopAttackLifecycle'",(ROOT/'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua').read_text())

if __name__=='__main__': unittest.main()
