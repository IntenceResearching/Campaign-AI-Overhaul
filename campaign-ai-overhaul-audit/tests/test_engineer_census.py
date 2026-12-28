"""Engineer census read-only behavior in Lua stubs; not an engine test."""
import unittest
from lupa import LuaRuntime
from test_source_probes import ROOT

MODULE = (ROOT / 'Campaign_AI_Overhaul/lua/CoopEngineerCensus.lua').read_text()


class EngineerCensusTests(unittest.TestCase):
    def runtime(self):
        lua = LuaRuntime()
        lua.execute('''
            table.getn=function(t) return #t end
            ScenarioInfo={Options={CAIOLogLevel=3,}}; logs={}; now=0; scans=0; orders=0
            categories={ENGINEER=1,SUBCOMMANDER=2}
            EntityCategoryContains=function(c,u) return u.isEngineer ~= false end
            LOG=function(s) table.insert(logs,s) end
            GetGameTimeSeconds=function() return now end
            pool={}; other={}; guard={EntityId=99}; units={}
            brain={BaseManagers={B={Position={0,0,0},Radius=100,CurrentEngineerCount=1,
                EngineerQuantity=3,EngineersBuilding=1,ConstructionEngineers={},PermanentAssisters={}}},
                GetArmyIndex=function() return 5 end,
                GetListOfUnits=function() scans=scans+1; return units end,
                GetPlatoonUniquelyNamed=function() return pool end}
            function makeunit(id)
                return {EntityId=id, UnitId='xsl0309', BaseName='B', PlatoonHandle=other,
                  GetArmy=function() return 5 end, GetPosition=function() return {30,2,40} end,
                  IsIdleState=function() return true end,
                  IsUnitState=function() return false end,
                  GetGuardedUnit=function() return guard end,
                  GetCommandQueue=function() return {{commandType='Guard'}} end}
            end
            units[1]=makeunit(1); brain.BaseManagers.B.ConstructionEngineers={units[1]}
            brain.BaseManagers.B.PermanentAssisters[units[1]]=true
        ''')
        lua.execute(MODULE)
        return lua

    def test_disabled_does_not_scan(self):
        lua = self.runtime()
        lua.execute('Snapshot(brain)')
        self.assertEqual(lua.eval('scans'), 0)
        self.assertEqual(lua.eval('#logs'), 0)

    def test_sample_and_rate_and_no_changes(self):
        lua = self.runtime()
        lua.execute('ScenarioInfo.Options.CoopEngineerCensus=2; Snapshot(brain); Snapshot(brain)')
        self.assertEqual(lua.eval('scans'), 1)
        text = lua.eval("table.concat(logs,'\\n')")
        for s in ('total=1 emitted=1', 'entity=1', 'owner=5', 'pos=30.0,2.0,40.0',
                  'nearest_distance=50.0', 'assigned_inside=true', 'army_pool=false',
                  'idle=true', 'guarded=99', 'queue_count=1', 'queue_first_type=Guard',
                  'permanent_registry=true', 'construction_leader=true', 'base_building=1'):
            self.assertIn(s, text)
        lua.execute('now=29; Snapshot(brain); now=30; Snapshot(brain)')
        self.assertEqual(lua.eval('scans'), 2)
        self.assertEqual(lua.eval('orders'), 0)
        self.assertEqual(lua.eval('units[1].PlatoonHandle==other'), True)
        self.assertEqual(lua.eval('brain.BaseManagers.B.CurrentEngineerCount'), 1)

    def test_rotation_and_cap(self):
        lua = self.runtime()
        lua.execute('''ScenarioInfo.Options.CoopEngineerCensus=2
          for i=2,70 do units[i]=makeunit(i) end
          Snapshot(brain); now=30; Snapshot(brain); now=60; Snapshot(brain)''')
        text = lua.eval("table.concat(logs,'\\n')")
        self.assertEqual(lua.eval('#logs'), 3 * 33)
        self.assertIn('sample=1 total=70 emitted=32 start=1', text)
        self.assertIn('sample=2 total=70 emitted=32 start=33', text)
        self.assertIn('sample=3 total=70 emitted=32 start=65', text)
        self.assertIn('sample=3 source=query entity=70', text)
        self.assertIn('sample=3 source=query entity=1', text)

    def test_missing_reads_and_failure_are_safe(self):
        lua = self.runtime()
        lua.execute('''ScenarioInfo.Options.CoopEngineerCensus=2
          units[1].GetPosition=function() error('bad position') end
          units[1].GetGuardedUnit=function() error('bad guard') end
          units[1].GetCommandQueue=nil; units[1].PlatoonHandle=nil
          Snapshot(brain)''')
        text = lua.eval("table.concat(logs,'\\n')")
        for s in ('pos=read_error', 'guarded=read_error', 'queue_count=absent', 'army_pool=unknown'):
            self.assertIn(s, text)
        lua.execute("now=30; brain.GetListOfUnits=function() error('bad scan') end; Snapshot(brain); now=60; Snapshot(brain)")
        self.assertIn('query=read_error', lua.eval("table.concat(logs,'\\n')"))

    def test_pool_lookup_missing_is_unknown(self):
        lua = self.runtime()
        lua.execute('ScenarioInfo.Options.CoopEngineerCensus=2; brain.GetPlatoonUniquelyNamed=nil; Snapshot(brain)')
        text = lua.eval("table.concat(logs,'\\n')")
        self.assertIn('pool_read=absent', text)
        self.assertIn('army_pool=unknown', text)

    def test_zero_query_falls_back_to_registries_pool_and_platoons(self):
        lua = self.runtime()
        lua.execute('''ScenarioInfo.Options.CoopEngineerCensus=2
          local leader=units[1]; units={}; local poolunit=makeunit(2); poolunit.PlatoonHandle=pool
          local platoonunit=makeunit(3); local foreign=makeunit(4)
          foreign.GetArmy=function() return 6 end
          local nonengineer=makeunit(5); nonengineer.isEngineer=false
          pool.GetPlatoonUnits=function() return {poolunit,foreign,nonengineer} end
          brain.GetPlatoonsList=function() return {pool,{GetPlatoonUnits=function() return {platoonunit,leader} end}} end
          Snapshot(brain)''')
        text = lua.eval("table.concat(logs,'\\n')")
        for item in ('query=ok raw=0', 'fallback=true', 'registry_seen=2', 'fallback_added=3',
                     'fallback_rejected=2', 'total=3 emitted=3', 'source=registry entity=1',
                     'source=pool entity=2', 'source=platoon entity=3'):
            self.assertIn(item, text)
        self.assertNotIn('entity=4', text)
        self.assertNotIn('entity=5', text)

    def test_string_and_method_ids_not_silently_discarded(self):
        lua = self.runtime()
        lua.execute('''ScenarioInfo.Options.CoopEngineerCensus=2
          units[1].EntityId='7'; units[2]=makeunit(2); units[2].EntityId=nil
          units[2].GetEntityId=function() return 8 end; Snapshot(brain)''')
        text = lua.eval("table.concat(logs,'\\n')")
        self.assertIn('total=2 emitted=2', text)
        self.assertIn('source=query entity=7', text)
        self.assertIn('source=query entity=8', text)

    def test_bad_id_and_failure_are_counted_with_registry_fallback(self):
        lua = self.runtime()
        lua.execute('''ScenarioInfo.Options.CoopEngineerCensus=2
          units[1]=makeunit(2); units[1].EntityId=nil
          brain.BaseManagers.B.ConstructionEngineers={makeunit(3)}
          brain.BaseManagers.B.PermanentAssisters={}
          Snapshot(brain)''')
        text = lua.eval("table.concat(logs,'\\n')")
        self.assertIn('raw=1 raw_dead=0 raw_no_id=1', text)
        self.assertIn('source=registry entity=3', text)

    def test_fallback_scan_is_bounded(self):
        lua = self.runtime()
        lua.execute('''ScenarioInfo.Options.CoopEngineerCensus=2; units={}
          brain.BaseManagers.B.ConstructionEngineers={}; brain.BaseManagers.B.PermanentAssisters={}
          local members={}; for i=1,1100 do members[i]=makeunit(i) end
          pool.GetPlatoonUnits=function() return members end
          brain.GetPlatoonsList=function() return {} end; Snapshot(brain)''')
        text = lua.eval("table.concat(logs,'\\n')")
        self.assertIn('total=1024 emitted=32', text)
        self.assertIn('fallback_seen=1024', text)
        self.assertIn('fallback_truncated=true', text)
        self.assertEqual(lua.eval('#logs'), 33)

    def test_lobby_and_hook(self):
        lua = LuaRuntime()
        lua.execute((ROOT / 'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        for key in ('CoopEngineerCensus', 'CoopAIDiagnostics', 'CoopAssistDiagnostics'):
            self.assertEqual(lua.execute("for _,v in ipairs(AIOpts) do if v.key==... then return v.default end end", key), 1)
        hook = (ROOT / 'Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua').read_text()
        self.assertIn('CoopCensus.Snapshot(self)', hook)
        self.assertIn('/lua/CoopEngineerCensus.lua', hook)


if __name__ == '__main__':
    unittest.main()
