"""PRODTRACE1.0: the Compact-capable production trace, in Lua stubs.

The unique claim of this module is that it logs at CAIOLogLevel = 2. Every other
diagnostic in the repo is Full-only, so the test that matters most here is that
Compact works and Disabled still stays silent.
"""
import unittest

from lupa import LuaRuntime

from test_source_probes import ROOT

MODULE = (ROOT / 'Campaign_AI_Overhaul/lua/CoopProductionTrace.lua').read_text()
HOOK = ROOT / 'Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua'
OPTIONS = ROOT / 'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua'


class ProductionTraceTests(unittest.TestCase):
    def runtime(self):
        lua = LuaRuntime()
        lua.execute('''
            table.getn = function(t) return #t end
            ScenarioInfo = {Options = {CAIOLogLevel = 2}}
            logs = {}; now = 100; orders = 0; checked = 0
            GetGameTimeSeconds = function() return now end
            LOG = function(s) table.insert(logs, s) end
            categories = {ALLUNITS = 1}
            local function mkfactory(id, bp, guards, queued, dead)
                return {
                    EntityId = id, UnitId = bp, Dead = dead or false,
                    GetNumBuildOrders = function(self) return queued or 0 end,
                    GetGuards = function(self) return guards or {} end,
                }
            end
            airFac = mkfactory(1, 'zsb9602', {}, 0)
            landFac = mkfactory(2, 'zsb9602', {}, 3)
            guardFac = mkfactory(3, 'zsb9603', {}, 0)
            -- 1 primary per type; Land primary has a guard, Air has none.
            loc = {LocationType = 'Base1', PrimaryFactories = {
                Air = airFac, Land = landFac, Sea = nil, Gate = nil}}
            builders = {
                {BuilderName = 'T3BaseManaqer_EngineersWork_Base1', LocationType = 'Base1',
                 Priority = 1800, RequiresConstruction = false,
                 PlatoonHandles = {false, false, false}},
                {BuilderName = 'T1BaseManagerEngineerDisband_2Count_Base1', LocationType = 'Base1',
                 Priority = 500, RequiresConstruction = true,
                 PlatoonHandles = {'BUILDING', false, false}},
                {BuilderName = 'BaseManager_LandScout_Base1', LocationType = 'Base1',
                 Priority = 900, RequiresConstruction = true, PlatoonHandles = {false}},
            }
            manager = {
                Active = true, EngineerQuantity = 6, CurrentEngineerCount = 4,
                EngineersBuilding = 1, MaximumConstructionEngineers = 20,
                NumPermanentAssisting = 0, PermanentAssistCount = 2,
                ConstructionAssistBool = true,
                FunctionalityStates = {Engineers = true, BuildEngineers = true},
                ConstructionEngineers = {1, 2},
                GetEngineersBuilding = function(self) return self.EngineersBuilding end,
                CoopBonusFactoryEngineerState = {
                    members = {[1] = true, [2] = true}, helpers = {[1] = true},
                    loans = {}, pending = {},
                    worker = true,
                    loanStats = {examined = 0, started = 0, ended = 0, guardOrders = 5},
                },
            }
            brain = {
                GetArmyIndex = function() return 5 end,
                BaseManagers = {Base1 = manager},
                -- PBM.Locations is an ARRAY; the name lives in LocationType.
                PBM = {Locations = {loc}, Platoons = {Land = builders, Air = {}}},
                PBMCheckBuildConditions = function(self) checked = checked + 1; return true end,
                PBMGetAllFactories = function(self, name) return {airFac, landFac, guardFac} end,
            }
        ''')
        lua.execute(MODULE)
        return lua

    def enable(self, lua, level=2, trace=2, diag=2):
        lua.execute('ScenarioInfo.Options.CoopAIDiagnostics = %s'
                    % (diag if diag is not None else 'nil'))
        lua.execute('ScenarioInfo.Options.CoopProductionTrace = %s'
                    % (trace if trace is not None else 'nil'))
        lua.execute('ScenarioInfo.Options.CAIOLogLevel = %s' % level)

    def text(self, lua):
        return lua.eval("table.concat(logs,'\\n')")

    def test_logs_at_compact(self):
        lua = self.runtime()
        self.enable(lua, level=2)
        lua.execute('Snapshot(brain)')
        out = self.text(lua)
        self.assertIn('[COOP_PRODT]', out)
        self.assertIn('level=2', out)
        self.assertIn('snapshot', out)

    def test_disabled_by_default_and_by_each_gate(self):
        lua = self.runtime()
        lua.execute('Snapshot(brain)')
        self.assertEqual(lua.eval('#logs'), 0)
        for diag, trace in ((1, 2), (None, 2), (2, 1), (2, None)):
            lua = self.runtime()
            self.enable(lua, diag=diag, trace=trace)
            lua.execute('Snapshot(brain)')
            self.assertEqual(lua.eval('#logs'), 0, (diag, trace))

    def test_engineer_quota_and_counters_are_reported(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute('Snapshot(brain)')
        out = self.text(lua)
        # The numbers that decide whether an engineer builder may fire at all.
        # v48: the base name moved into the line header, so one base cannot be
        # starved of budget by others and every line says where it came from.
        self.assertIn('base=Base1 base active=true engineers_on=true build_engineers_on=true', out)
        self.assertIn('target=6 current=4 building=1', out)
        self.assertIn('construction_engineers=2 construction_max=20', out)
        self.assertIn('permanent=0/2 assist=true', out)

    def test_builders_show_slots_and_conditions(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute('Snapshot(brain)')
        out = self.text(lua)
        # A builder with free handles and true conditions is ready to fire, so if
        # production still does not happen the reason is elsewhere.
        self.assertIn('name=T3BaseManaqer_EngineersWork_Base1', out)
        self.assertIn('construction=false building=0 occupied=0 free=3 conditions=true', out)
        # A builder holding a BUILDING handle is mid-production. Real slots hold
        # `false` when free (PBMHandleAvailable treats nil and false the same), so
        # the unused slots must still be counted as free, not lost.
        self.assertIn('construction=true building=1 occupied=0 free=2 conditions=true', out)
        # Non-engineer builders are skipped to keep the log readable.
        self.assertNotIn('LandScout', out)

    def test_factories_and_guards_per_type(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute('Snapshot(brain)')
        out = self.text(lua)
        self.assertIn('registered=3', out)
        self.assertIn('Air=primary:zsb9602:queued=0:guards=0', out)
        self.assertIn('Land=primary:zsb9602:queued=3:guards=0', out)
        self.assertIn('Sea=none', out)

    def test_bonus_picture_shows_idle_helpers(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute('Snapshot(brain)')
        out = self.text(lua)
        # helpers present, zero loans: this is the idle-factory signature.
        self.assertIn('members=2 helpers=1 loans=0 pending_tiers=0 worker=true', out)
        self.assertIn('examined=0 started=0 ended=0 guard_orders=5', out)

    def test_engineer_orders_report_real_batch_size(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute("OnOrder(brain,'CoopBonusFactoryEngineer_T3_Land_Base1','Land',"
                    "{'EngineerThing','NoPlan',{'uel0309',1,1,'Support','None'}},'Base1')")
        lua.execute("OnOrder(brain,'T1BaseManagerEngineerDisband_2Count_Base1','Land',"
                    "{'EngineerThing','NoPlan',{'uel0105',1,2,'Support','None'}},'Base1')")
        out = self.text(lua)
        # min and max are printed together: 1/1 is a single engineer, 1/2 is a batch.
        self.assertIn('rows=uel0309:1:1', out)
        self.assertIn('rows=uel0105:1:2', out)
        self.assertIn('squads=1', out)

    def test_non_engineer_orders_are_skipped(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute("OnOrder(brain,'BaseManager_LandScout_Base1','Land',"
                    "{'x','y',{'uel0101',1,1}},'Base1')")
        self.assertEqual(lua.eval('#logs'), 0)

    def test_missing_manager_is_reported_not_raised(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute("brain.BaseManagers = {}; Snapshot(brain)")
        out = self.text(lua)
        self.assertIn('missing=manager', out)

    def test_broken_reads_are_named(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute('''
            manager.GetEngineersBuilding = function() error('nope') end
            brain.PBMCheckBuildConditions = function() error('nope') end
            Snapshot(brain)
        ''')
        out = self.text(lua)
        self.assertIn('building=read_error', out)
        self.assertIn('conditions=read_error', out)

    def test_locations_are_an_array_so_the_base_name_is_location_type(self):
        # Regression: reading the table key instead of LocationType printed
        # "base=1 missing=manager" for every army in game_28251274.
        lua = self.runtime()
        self.enable(lua)
        lua.execute('Snapshot(brain)')
        out = self.text(lua)
        self.assertIn('base=Base1', out)
        self.assertNotIn('base=1 ', out)
        self.assertNotIn('missing=manager', out)
        self.assertIn('bases=1', out)

    def test_location_without_type_is_reported_not_guessed(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute('brain.PBM.Locations = {{PrimaryFactories = {}}}; Snapshot(brain)')
        self.assertIn('missing=location_type', self.text(lua))

    def test_rate_limit_and_line_budget(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute('Snapshot(brain)')
        first = lua.eval('#logs')
        # Inside 20 seconds nothing more is emitted.
        lua.execute('now = 110; Snapshot(brain)')
        self.assertEqual(lua.eval('#logs'), first)
        lua.execute('now = 120; Snapshot(brain)')
        self.assertGreater(lua.eval('#logs'), first)
        # The per-army budget is a hard cap, never exceeded.
        lua.execute('for i = 1, 80 do now = now + 20; Snapshot(brain) end')
        # v48: the cap is per base, not per army, so one empty base can no longer
        # exhaust the budget a real base needs.
        self.assertLessEqual(lua.eval('State().lines'), 1200)

    # --- v48: budget per base, empty bases do not burn it -------------------

    def test_budget_is_per_base_not_per_army(self):
        # game_28251846: army-wide cap of 320 was exhausted at t=387 by five
        # base=MAIN state=absent lines that had nothing to report.
        lua = self.runtime()
        self.enable(lua)
        lua.execute("""
            -- A second location with no manager at all.
            brain.PBM.Locations = {loc, {LocationType = 'Empty1'}}
            for i = 1, 60 do now = now + 20; Snapshot(brain) end
        """)
        out = self.text(lua)
        # The real base keeps reporting for the whole run.
        real = [line for line in out.splitlines() if 'base=Base1 base ' in line]
        self.assertGreater(len(real), 50, len(real))
        # ...while the empty one is capped to a couple of lines.
        empty = [line for line in out.splitlines() if 'base=Empty1' in line]
        self.assertLessEqual(len(empty), 2, empty)

    def test_empty_base_is_reported_at_most_twice(self):
        lua = self.runtime()
        self.enable(lua)
        lua.execute("""
            brain.PBM.Locations = {{LocationType = 'Empty1'}}
            for i = 1, 30 do now = now + 20; Snapshot(brain) end
        """)
        out = self.text(lua)
        empty = [line for line in out.splitlines() if 'base=Empty1' in line]
        self.assertLessEqual(len(empty), 2, empty)
        self.assertIn('missing=manager', out)

    def test_every_line_carries_its_base_name(self):
        # The header now says which base a line belongs to, so a reader never has
        # to infer it from a detail field.
        lua = self.runtime()
        self.enable(lua)
        lua.execute('Snapshot(brain)')
        for line in self.text(lua).splitlines():
            self.assertRegex(line, r'army=\d+ base=\S+ ')

    def test_line_budget_is_large_enough_for_a_long_game(self):
        # 1200 lines per base = roughly ten minutes of the 20-second beat with
        # five lines per base, versus six minutes before v48.
        self.assertIn('MAX_LINES_PER_BASE = 1200', MODULE)
        self.assertNotIn('MAX_LINES_PER_ARMY', MODULE)

    def test_no_orders_or_state_writes(self):
        body = MODULE
        for forbidden in ('GiveOrder', 'IssueGuard', 'IssueFactoryAssist', 'BuildUnit',
                          'WaitSeconds', 'WaitTicks', 'ForkThread', 'CreateUnit',
                          'math.random', 'SetConsumption'):
            self.assertNotIn(forbidden, body, forbidden)
        lua = self.runtime()
        self.enable(lua)
        lua.execute('Snapshot(brain)')
        # Reading must not mutate what it reports on.
        self.assertEqual(lua.eval('manager.CurrentEngineerCount'), 4)
        self.assertEqual(lua.eval('manager.EngineerQuantity'), 6)
        self.assertEqual(lua.eval('brain.BaseManagers.Base1 == manager'), True)


class ProductionTraceHookTests(unittest.TestCase):
    def setUp(self):
        self.text = HOOK.read_text()

    def test_hooked_at_order_and_snapshot_only(self):
        self.assertEqual(self.text.count('CoopProd.OnOrder('), 1)
        self.assertEqual(self.text.count('CoopProd.Snapshot('), 1)
        self.assertIn("CoopProd = import(mod.location .. '/lua/CoopProductionTrace.lua')", self.text)
        self.assertIn("sub(1, 20) == 'campaign_ai_overhaul'", self.text)

    def test_lobby_option_disabled_by_default(self):
        text = OPTIONS.read_text()
        start = text.index("key = 'CoopProductionTrace'")
        block = text[start - 200:start + 500]
        self.assertIn('default = 1', block)
        self.assertIn('{ text = "Disabled"', block)
        self.assertIn('{ text = "Enabled"', block)
        # The help text must say out loud that this one ignores the Full rule.
        self.assertIn('Compact', block)


if __name__ == '__main__':
    unittest.main()
