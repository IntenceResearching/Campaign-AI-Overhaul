"""Source-level probes of the existing AM machinery, not FAF simulation tests."""
from pathlib import Path
import unittest
from lupa import LuaRuntime
from test_source_probes import ROOT, MOD, adapt_loops

class AttackManagerRecon(unittest.TestCase):
    def test_child_and_master_threshold_is_one_shared_group_size(self):
        text=(MOD/'AI/OpAI/AirAttacks_EditorFunctions.lua').read_text()
        text=text[text.index('function AirAttackChildCountDifficulty'):]
        lua=LuaRuntime();lua.execute('ScenarioFramework={AMPlatoonCounter=function(brain,name) return brain.count end}; ScenarioInfo={Options={CAIOLogLevel=3,Difficulty=3},OSPlatoonCounter={}}; b={count=2}')
        lua.execute(text)
        self.assertTrue(lua.eval("AirAttackChildCountDifficulty(b,'x')"))
        self.assertFalse(lua.eval("AirAttackMasterCountDifficulty(b,'x')"))
        lua.execute('b.count=3')
        self.assertFalse(lua.eval("AirAttackChildCountDifficulty(b,'x')"))
        self.assertTrue(lua.eval("AirAttackMasterCountDifficulty(b,'x')"))
        lua.execute("ScenarioInfo.OSPlatoonCounter.x_D3=4")
        self.assertTrue(lua.eval("AirAttackChildCountDifficulty(b,'x')"))
        self.assertFalse(lua.eval("AirAttackMasterCountDifficulty(b,'x')"))

    def test_ratio_unlock_is_strict_and_only_once(self):
        text=(MOD/'AI/OpAI/BaseManagerPlatoonThreads.lua').read_text()
        src=text[text.index('function AMUnlockRatio('):text.index('function AMUnlockRatioTimer(')]
        l=LuaRuntime();l.execute('''ScenarioInfo={AMLockTable={P=true}}; TriggerFile={CreateUnitDestroyedTrigger=function(cb,u) u.callback=cb end}; units={}; for i=1,4 do units[i]={Dead=false} end; p={PlatoonData={Ratio=0.5,PlatoonName='P'},GetPlatoonUnits=function() return units end}''')
        l.execute(adapt_loops(src));l.execute('AMUnlockRatio(p); units[1].callback(units[1]); units[2].callback(units[2])')
        self.assertTrue(l.eval('ScenarioInfo.AMLockTable.P'))
        l.execute('units[3].callback(units[3])')
        self.assertTrue(l.eval('not ScenarioInfo.AMLockTable.P and not p.Locked and p.LivingUnits==1'))
        l.execute('ScenarioInfo.AMLockTable.P=true; units[4].callback(units[4])')
        self.assertTrue(l.eval('ScenarioInfo.AMLockTable.P'))

    def test_different_attack_count_fields_in_hook_and_faf(self):
        source=(MOD/'editor/PlatoonCountBuildConditions.lua').read_text()
        self.assertIn('aiBrain.AttackData.AMPlatoonCount[name]',source)
        faf=ROOT/'.cache/fa/lua/ScenarioFramework.lua'
        if not faf.exists(): self.skipTest('requires pinned FAF source')
        text=faf.read_text();f=text[text.index('function AMPlatoonCounter('):text.index('\nend',text.index('function AMPlatoonCounter('))]
        self.assertIn('aiBrain.AttackData.PlatoonCount',f)

if __name__=='__main__': unittest.main()
