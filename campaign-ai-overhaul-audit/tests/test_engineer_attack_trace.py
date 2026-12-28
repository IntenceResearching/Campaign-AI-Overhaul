"""Bounded optional attack tracing with stubbed Lua objects, not FAF sim."""
import unittest
import subprocess
import tempfile
import zipfile
from lupa import LuaRuntime
from test_source_probes import ROOT


class EngineerAttackTraceTests(unittest.TestCase):
    def runtime(self):
        lua=LuaRuntime()
        lua.execute('''
            unpack=table.unpack; table.getn=function(t) return #t end
            ScenarioInfo={Options={CAIOLogLevel=3,}}; now=0; logs={}; forks=0; waits=0
            repr=function(v) return tostring(v) end
            GetGameTimeSeconds=function() return now end
            LOG=function(s) table.insert(logs,s) end
            categories={ENGINEER=1}
            EntityCategoryContains=function(cat,u) return u.engineer end
            brain={GetArmyIndex=function() return 3 end}
            unit={engineer=true,Dead=false,EntityId=7,UnitId='xsl0105',
                GetPosition=function() return 'pos' end,
                IsUnitState=function(self,state) assert(state=='Attached'); return false end,
                IsIdleState=function() return true end,
                GetCommandQueue=function() return 'move' end}
            platoon={GetPlatoonUnits=function() return {unit} end}
            ForkThread=function(fn,...) forks=forks+1; fn(...) end
            WaitTicks=function(t) waits=waits+1; now=now+t/10 end
        ''')
        lua.execute((ROOT/'Campaign_AI_Overhaul/lua/CoopAIDiagnostics.lua').read_text())
        return lua

    def test_trace_disabled_no_fork_or_reads(self):
        lua=self.runtime()
        lua.execute("StartEngineerAttackTrace(brain,platoon,'EngineerAttack',{'x','LandAssaultWithTransports'})")
        lua.execute("ScenarioInfo.Options.CoopAIDiagnostics=2; StartEngineerAttackTrace(brain,platoon,'EngineerAttack',{'x','LandAssaultWithTransports'})")
        self.assertEqual(lua.eval('forks'),0)
        self.assertEqual(lua.eval('#logs'),0)

    def test_filters_and_three_trace_budget(self):
        lua=self.runtime()
        lua.execute("""
            ScenarioInfo.Options={CAIOLogLevel=3,CoopAIDiagnostics=2,CoopEngineerAttackTrace=2}
            StartEngineerAttackTrace(brain,platoon,'Other',{'x','LandAssaultWithTransports'})
            StartEngineerAttackTrace(brain,platoon,'EngineerAttack',{'x','Other'})
            for i=1,5 do StartEngineerAttackTrace(brain,platoon,'EngineerAttack',{'x','LandAssaultWithTransports'}) end
        """)
        self.assertEqual(lua.eval('forks'),3)
        self.assertEqual(lua.eval('#logs'),75)
        self.assertEqual(lua.eval('waits'),72)
        self.assertIn('entity=7 bp=xsl0105',lua.eval('logs[1]'))
        self.assertIn('attached=false idle=true queue=move',lua.eval('logs[1]'))
        self.assertIn('sample=25',lua.eval('logs[25]'))

    def test_at_most_four_units_and_errors_are_safe(self):
        lua=self.runtime()
        lua.execute("""
            ScenarioInfo.Options={CAIOLogLevel=3,CoopAIDiagnostics=2,CoopEngineerAttackTrace=2}
            unit.GetCommandQueue=function() error('unsupported') end
            platoon.GetPlatoonUnits=function() return {unit,unit,unit,unit,unit} end
            StartEngineerAttackTrace(brain,platoon,'EngineerAttack',{'x','LandAssaultWithTransports'})
        """)
        self.assertEqual(lua.eval('#logs'),100)
        self.assertIn('queue=read_error',lua.eval('logs[1]'))
        self.assertNotIn('slot=5',lua.eval('table.concat(logs)'))

    def test_lua50_parser_rejects_trace10_and_accepts_trace11(self):
        # Ordinary Lua 5.0 is a useful syntax gate, not an FAF LuaPlus runtime.
        binary=ROOT/'.cache/lua-762c7370376dbd13cd8aeb4d8c8da0bb153269c3/lua'
        if not binary.exists():
            self.skipTest('requires Lua 5.0 binary in .cache; see TRACE1.1-TEST.md')
        with zipfile.ZipFile(ROOT/'downloads/Campaign_AI_Overhaul-trace1.0-test.zip') as archive:
            old=archive.read('Coop_AI_Mod/lua/CoopAIDiagnostics.lua')
        with tempfile.NamedTemporaryFile(suffix='.lua') as f:
            f.write(old); f.flush()
            oldcheck="local f, err = loadfile(%r); if not f then error(err) end" % f.name
            newcheck="local f, err = loadfile(%r); if not f then error(err) end" % str(ROOT/'Campaign_AI_Overhaul/lua/CoopAIDiagnostics.lua')
            oldrun=subprocess.run([str(binary),'-e',oldcheck],capture_output=True,text=True)
            newrun=subprocess.run([str(binary),'-e',newcheck],capture_output=True,text=True)
        self.assertNotEqual(oldrun.returncode,0)
        self.assertIn("unexpected symbol near `...'",oldrun.stderr)
        self.assertEqual(newrun.returncode,0,newrun.stderr)

    def test_trace_module_runs_with_lua50_stubs(self):
        binary=ROOT/'.cache/lua-762c7370376dbd13cd8aeb4d8c8da0bb153269c3/lua'
        if not binary.exists():
            self.skipTest('requires Lua 5.0 binary in .cache; see TRACE1.1-TEST.md')
        script="""
            ScenarioInfo={Options={CAIOLogLevel=3,CoopAIDiagnostics=2,CoopEngineerAttackTrace=2}}
            local logs=0
            repr=tostring
            GetGameTimeSeconds=function() return 1 end
            LOG=function(s) logs=logs+1 end
            categories={ENGINEER=1}
            EntityCategoryContains=function() return true end
            local u={Dead=false,EntityId=1,UnitId='xsl0105',
                GetPosition=function() return 'pos' end,
                IsUnitState=function(self,state) assert(state=='Attached'); return false end,
                IsIdleState=function() return true end,
                GetCommandQueue=function() return 'queue' end}
            local b={GetArmyIndex=function() return 3 end}
            local p={GetPlatoonUnits=function() return {u} end}
            ForkThread=function(f,...) f(unpack(arg)) end
            WaitTicks=function(t) assert(t==50) end
            dofile(%r)
            StartEngineerAttackTrace(b,p,'EngineerAttack',{'x','LandAssaultWithTransports'})
            assert(logs==25)
        """ % str(ROOT/'Campaign_AI_Overhaul/lua/CoopAIDiagnostics.lua')
        run=subprocess.run([str(binary),'-e',script],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_trace_option_default_off(self):
        lua=LuaRuntime()
        lua.execute((ROOT/'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        self.assertEqual(lua.execute("for _,v in ipairs(AIOpts) do if v.key=='CoopEngineerAttackTrace' then return v.default end end"),1)


if __name__=='__main__':
    unittest.main(verbosity=2)
