"""Isolated Lua probes, NOT an FAF integration/desync test.
Run with Python + lupa installed. Only FAF's generic table loops are adapted.
"""
from pathlib import Path
import re
import unittest
from lupa import LuaRuntime, LuaError
ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul/hook/lua'


def function_source(path, name, next_name):
    text = (MOD / path).read_text()
    start = text.index('local function LogTransportDemand(') if name == 'NeedTransports' else text.index('function ' + name + '(')
    return text[start:text.index('function ' + next_name + '(')]


def adapt_loops(text):
    return re.sub(r'(for\s+\w+,\s*\w+\s+in\s+)([^\n]+?)(\s+do)', r'\1ipairs(\2)\3', text)


class SourceProbes(unittest.TestCase):
    def test_missing_pool_requests_transports_even_when_target_zero(self):
        lua = LuaRuntime()
        lua.execute('ScenarioInfo={Options={CAIOLogLevel=3,}}')
        lua.execute(adapt_loops(function_source('editor/BaseManagerBuildConditions.lua', 'NeedTransports', 'BaseActive')))
        self.assertTrue(lua.execute('''
            local brain = {BaseManagers={B={TransportsNeeded=0}},
                GetPlatoonUniquelyNamed=function() return nil end}
            return NeedTransports(brain, 'B')
        '''))

    def test_present_empty_pool_respects_target_zero(self):
        lua = LuaRuntime()
        lua.execute('ScenarioInfo={Options={CAIOLogLevel=3,}}')
        lua.execute(adapt_loops(function_source('editor/BaseManagerBuildConditions.lua', 'NeedTransports', 'BaseActive')))
        self.assertFalse(lua.execute('''
            local pool = {GetPlatoonUnits=function() return {} end}
            local brain = {BaseManagers={B={TransportsNeeded=0}},
                GetPlatoonUniquelyNamed=function() return pool end}
            return NeedTransports(brain, 'B')
        '''))

    def test_invalid_transport_class_warning_uses_actual_unit_id(self):
        lua = LuaRuntime()
        lua.execute('''
            GetTransportsThread=function() return 1 end
            TableInsert=table.insert
            EntityCategoryContains=function() return false end
            categories={TRANSPORTATION={}}
            WARN=function(message) error("WARNING_PROBE:" .. message) end
            local unit={UnitId='probe_unit',Blueprint={Transport={TransportClass=0}}}
            probePlatoon={Stop=function() end,GetBrain=function() return {} end,
                GetSquadUnits=function() return {} end,
                GetPlatoonUnits=function() return {unit} end}
        ''')
        lua.execute(adapt_loops(function_source('ScenarioPlatoonAI.lua', 'GetLoadTransports', 'SortUnitsOnTransports')))
        with self.assertRaises(LuaError) as ctx:
            lua.execute('return GetLoadTransports(probePlatoon)')
        self.assertIn('WARNING_PROBE:', str(ctx.exception))
        self.assertIn('probe_unit', str(ctx.exception))

    def test_pbm_missing_handles_warns_and_returns_false(self):
        lua = LuaRuntime()
        text = (MOD / 'aibrains/campaign-ai.lua').read_text()
        start = text.index('PBMHandleAvailable = function(')
        end = text.index('PBMSetHandleBuilding = function(', start)
        source = text[start:end].rsplit('end,', 1)[0] + 'end'
        lua.execute('WARN=function(message) lastWarning=message end; repr=tostring')
        lua.execute(adapt_loops(source))
        self.assertFalse(lua.execute("return PBMHandleAvailable({}, {BuilderName='probe_builder'})"))

    def test_transport_diagnostics_opt_in_and_throttle(self):
        lua = LuaRuntime()
        lua.execute(adapt_loops(function_source('editor/BaseManagerBuildConditions.lua', 'NeedTransports', 'BaseActive')))
        lua.execute("""
            now=0; logs={}; scans=0
            ScenarioInfo={Options={CAIOLogLevel=3,}}
            categories={TRANSPORTATION={}}
            GetGameTimeSeconds=function() return now end
            LOG=function(message) table.insert(logs, message) end
            local alive={BeenDestroyed=function() return false end}
            brain={BaseManagers={B={TransportsNeeded=0}},
                GetPlatoonUniquelyNamed=function() return nil end,
                GetArmyIndex=function() return 2 end,
                GetListOfUnits=function() scans=scans+1; return {alive} end,
                PBM={Platoons={Air={{BuilderName='BaseManager_TransportPlatoon_BUEF1',
                    LocationType='B',PlatoonHandles={'BUILDING',false,{}}}}}}}
            NeedTransports(brain, 'B')
        """)
        self.assertEqual(lua.eval('scans'), 0)
        lua.execute("""
            ScenarioInfo.Options.CampaignTransportDebug=2
            NeedTransports(brain, 'B'); NeedTransports(brain, 'B')
            now=9; NeedTransports(brain, 'B')
        """)
        self.assertEqual(lua.eval('#logs'), 1)
        self.assertIn('handles_building=1 handles_occupied=1 handles_free=1', lua.eval('logs[1]'))
        self.assertIn('army_alive=1', lua.eval('logs[1]'))
        lua.execute("now=10; NeedTransports(brain, 'B')")
        self.assertEqual(lua.eval('#logs'), 2)

    def test_announcement_hook_requires_unprovided_global(self):
        lua = LuaRuntime()
        lua.execute('AbstractAnnouncement = {}')
        lua.execute((MOD / 'ui/game/announcement/AbstractAnnouncement.lua').read_text())
        with self.assertRaises(LuaError) as ctx:
            lua.execute('return AbstractAnnouncement.SetupBackgroundAnimation({Background={},ContentArea={}}, {})')
        self.assertIn('CreateLazyVar', str(ctx.exception))


if __name__ == '__main__':
    unittest.main(verbosity=2)
