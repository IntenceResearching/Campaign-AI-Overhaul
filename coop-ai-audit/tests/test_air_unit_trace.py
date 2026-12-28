"""AIRTRACE1.0: the opt-in air-unit trace, in Lua stubs. Not an engine test."""
import unittest

from lupa import LuaRuntime

from test_source_probes import ROOT

MODULE = (ROOT / 'Campaign_AI_Overhaul/lua/CoopAirUnitTrace.lua').read_text()
HOOK = ROOT / 'Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua'


class AirUnitTraceTests(unittest.TestCase):
    def runtime(self):
        lua = LuaRuntime()
        lua.execute('''
            table.getn = function(t) return #t end
            ScenarioInfo = {Options = {CAIOLogLevel = 3}}
            logs = {}; now = 0; orders = 0; moved = 0
            GetGameTimeSeconds = function() return now end
            LOG = function(s) table.insert(logs, s) end
            local function mkunit(id, army, bp)
                return {
                    EntityId = id, UnitId = bp, Army = army, Dead = false, platoon = nil,
                    GetEntityId = function(self) return self.EntityId end,
                    GetPosition = function(self) return {10 * id, 0, 20} end,
                    IsDead = function(self) return self.Dead end,
                    IsIdleState = function(self) return not self.platoon end,
                    GetCommandQueue = function(self) return self.queue or {} end,
                    GetPlatoon = function(self) return self.platoon end,
                }
            end
            u1 = mkunit(11, 2, 'xsa0303'); u2 = mkunit(12, 2, 'xsa0303'); u3 = mkunit(13, 3, 'xsa0303')
            poolUnits = {u1, u2, u3}
            pool = {GetPlatoonUnits = function() return poolUnits end}
            formedUnits = {u1, u2}
            formed = {GetPlatoonUnits = function() return formedUnits end}
            brain = {
                GetArmyIndex = function() return 2 end,
                GetPlatoonUniquelyNamed = function(self, name) return pool end,
            }
        ''')
        lua.execute(MODULE)
        return lua

    def enable(self, lua, diagnostics=2, trace=2, level=3):
        lua.execute('ScenarioInfo.Options.CoopAIDiagnostics = %d' % diagnostics)
        lua.execute('ScenarioInfo.Options.CoopAirUnitTrace = %d' % trace)
        lua.execute('ScenarioInfo.Options.CAIOLogLevel = %d' % level)

    def test_disabled_by_default_and_by_each_gate(self):
        lua = self.runtime()
        lua.execute("OnOrder(brain,'Bomber','Air',{1,2,{'xsa0303',3,'attack'}},1,pool)")
        lua.execute("OnFormed(brain,'Bomber',formed)")
        lua.execute("Beat(brain)")
        self.assertEqual(lua.eval('#logs'), 0)
        self.assertEqual(lua.eval('State().tracked'), 0)
        # Every gate on its own must keep it silent.
        for diag, trace, level in ((1, 2, 3), (2, 1, 3), (2, 2, 2), (None, 2, 3)):
            lua = self.runtime()
            lua.execute('ScenarioInfo.Options.CoopAIDiagnostics = %s' % (diag if diag else 'nil'))
            lua.execute('ScenarioInfo.Options.CoopAirUnitTrace = %d' % trace)
            lua.execute('ScenarioInfo.Options.CAIOLogLevel = %d' % level)
            lua.execute("OnOrder(brain,'Bomber','Air',{1,2,{'xsa0303',3,'attack'}},1,pool)")
            self.assertEqual(lua.eval('#logs'), 0, (diag, trace, level))

    def test_only_air_orders_are_traced(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute("OnOrder(brain,'Tank','Land',{1,2,3,{'x',3,'attack'}},1,pool)")
        self.assertEqual(lua.eval('#logs'), 0)
        self.assertEqual(lua.eval('State().orders'), 0)

    def test_order_records_template_and_seeds_pool_of_own_army(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute("OnOrder(brain,'Bomber','Air',"
                    "{'land','Land',{'xsa0303',3,'attack'},{'xsa0303',3,'attack'}},5,pool)")
        text = lua.eval("table.concat(logs,'\\n')")
        self.assertIn('[COOP_AIR_TRACE] t=0.0 army=2 order builder=Bomber location=5', text)
        # The whole squad block is reported, one row per squad, header dropped.
        self.assertIn('rows=4 template=xsa0303:3:attack|xsa0303:3:attack', text)
        # Both aircraft of this army are seeded; the other army's is not.
        self.assertIn('source=pool_at_order', text)
        # The other army's aircraft is reported as foreign, never as this army's.
        self.assertIn('foreign builder=Bomber pool_army=3', text)
        self.assertEqual(lua.eval('State().tracked'), 2)
        self.assertEqual(lua.eval('State().orders'), 1)

    def test_formed_units_are_tracked_with_idle_queue_platoon_and_position(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute("OnOrder(brain,'Bomber','Air',{1,2,{'xsa0303',3,'attack'}},1,pool)")
        lua.execute('u1.platoon = formed; u1.queue = {1, 2}')
        lua.execute("OnFormed(brain,'Bomber',formed)")
        lua.execute('now = 10; Beat(brain)')
        text = lua.eval("table.concat(logs,'\\n')")
        self.assertIn('formed builder=Bomber units=2', text)
        self.assertIn('entity=11 bp=xsa0303 dead=false idle=false queue=2', text)
        self.assertIn('platoon=', text)
        self.assertIn('pos=110,0,20', text)
        self.assertIn('idle=true queue=0', text)  # u2 is idle with an empty queue
        self.assertIn('beat orders=1 pool=3 tracked=2 lost=0', text)

    def test_beat_is_rate_limited_to_ten_seconds(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute("OnOrder(brain,'Bomber','Air',{1,2,{'xsa0303',3,'attack'}},1,pool)")
        before = lua.eval('#logs')
        lua.execute('now = 10; Beat(brain)')
        self.assertIn('beat orders=1', lua.eval('logs[%d]' % (before + 1)))
        after_first = lua.eval('#logs')
        # Inside the same 10 s window nothing more is emitted.
        lua.execute('now = 15; Beat(brain); now = 19; Beat(brain)')
        self.assertEqual(lua.eval('#logs'), after_first)
        lua.execute('now = 20; Beat(brain)')
        self.assertGreater(lua.eval('#logs'), after_first)

    def test_dead_units_are_reported_as_lost_not_dropped(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute("OnOrder(brain,'Bomber','Air',{1,2,{'xsa0303',3,'attack'}},1,pool)")
        lua.execute('u1.Dead = true; now = 10; Beat(brain)')
        text = lua.eval("table.concat(logs,'\\n')")
        self.assertIn('tracked=1 lost=1', text)
        self.assertIn('entity=11 bp=xsa0303 dead=true', text)

    def test_read_errors_are_named_not_raised(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute('''
            u1.GetCommandQueue = function() error('unsupported') end
            u1.IsIdleState = nil
            u1.GetPosition = function() return nil end
            OnOrder(brain,'Bomber','Air',{1,2,{'xsa0303',3,'attack'}},1,pool)
            now = 10; Beat(brain)
        ''')
        text = lua.eval("table.concat(logs,'\\n')")
        self.assertIn('idle=no_method', text)
        self.assertIn('queue=read_error', text)
        self.assertIn('pos=unavailable', text)
        self.assertNotIn('no_object', text)

    def test_bounds_are_enforced(self):
        lua = self.runtime()
        self.enable(lua)
        # 45 orders: the trace keeps 40 and stops logging past the cap.
        lua.execute('''
            for i = 1, 45 do
                OnOrder(brain,'Bomber','Air',{1,2,{'xsa0303',3,'attack'}},1,nil)
            end
        ''')
        self.assertEqual(lua.eval('State().orders'), 45)
        orders = lua.eval("(function() local n=0 for _,s in pairs(logs) do if s:find(' order ') then n=n+1 end end return n end)()")
        self.assertEqual(orders, 40)
        # 40 samples per unit, then silence for that unit.
        lua.execute('OnFormed(brain,"Bomber",formed)')
        lua.execute('''
            for i = 1, 50 do now = now + 10; Beat(brain) end
        ''')
        units = lua.eval("(function() local n=0 for _,s in pairs(logs) do if s:find(' unit ') then n=n+1 end end return n end)()")
        self.assertEqual(units, 80)  # two tracked units x 40 samples

    def test_trace_never_orders_moves_or_changes_state(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute('''
            ScenarioInfo.Options.ordersBefore = 0
            local snapshot = {}
            OnOrder(brain,'Bomber','Air',{1,2,{'xsa0303',3,'attack'}},1,pool)
            OnFormed(brain,'Bomber',formed)
            now = 10; Beat(brain); Beat(brain)
        ''')
        # Nothing in the module can issue a command: the only writes it performs
        # are to its own tables, and the stub units have no order entry points.
        self.assertEqual(lua.eval('u1.Dead'), False)
        self.assertEqual(lua.eval('u1.platoon == nil'), True)
        self.assertEqual(lua.eval('#poolUnits'), 3)
        self.assertEqual(lua.eval('#formedUnits'), 2)
        self.assertEqual(lua.eval('table.getn(logs) > 0'), True)

    def test_missing_pool_and_platoon_are_tolerated(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute("OnOrder(brain,'Bomber','Air',{1,2,{'xsa0303',3,'attack'}},1,nil)")
        lua.execute("OnFormed(brain,'Bomber',nil)")
        lua.execute("Beat({GetArmyIndex = function() return 2 end,"
                    " GetPlatoonUniquelyNamed = function() return nil end})")
        text = lua.eval("table.concat(logs,'\\n')")
        self.assertIn('rows=3 template=xsa0303:3:attack', text)
        self.assertIn('pool=no_object', text)


class AirTraceHooksTests(unittest.TestCase):
    def setUp(self):
        self.text = HOOK.read_text()

    def test_module_is_imported_through_the_prefix_rule(self):
        self.assertIn("local CoopAirTrace", self.text)
        self.assertIn("CoopAirTrace = import(mod.location .. '/lua/CoopAirUnitTrace.lua')",
                      self.text)
        self.assertIn("sub(1, 20) == 'campaign_ai_overhaul'", self.text)

    def test_hooked_at_order_formed_and_beat_only(self):
        self.assertEqual(self.text.count('CoopAirTrace.OnOrder('), 1)
        self.assertEqual(self.text.count('CoopAirTrace.OnFormed('), 1)
        self.assertEqual(self.text.count('CoopAirTrace.Beat('), 1)

    def test_no_gameplay_policy_in_the_module(self):
        body = MODULE
        for forbidden in ('GiveOrder', 'GiveMoveOrder', 'BuildUnit', 'WaitSeconds',
                          'WaitTicks', 'ForkThread', 'SetConsumption', 'CreateUnit'):
            self.assertNotIn(forbidden, body, forbidden)
        self.assertNotIn('math.random', body)


class AirTraceOptionsTests(unittest.TestCase):
    def test_lobby_option_is_disabled_by_default(self):
        text = (ROOT / 'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua').read_text()
        start = text.index("key = 'CoopAirUnitTrace'")
        block = text[start - 200:start + 400]
        self.assertIn('default = 1', block)
        self.assertIn('{ text = "Disabled"', block)
        self.assertIn('{ text = "Enabled"', block)


if __name__ == '__main__':
    unittest.main()
