"""Read-only diagnostics probes on stubbed sim objects."""
import unittest
import zipfile
from lupa import LuaRuntime
from test_source_probes import MOD, ROOT


class DiagnosticsTests(unittest.TestCase):
    def runtime(self):
        lua = LuaRuntime()
        lua.execute('''
            table.getn=function(t) return #t end
            logs={}; now=0; scans=0
            ScenarioInfo={Options={CAIOLogLevel=3,}}
            GetGameTimeSeconds=function() return now end
            LOG=function(s) table.insert(logs,s) end
            categories={GATE=1,SUBCOMMANDER=2,AIR=4,MOBILE=8,TRANSPORTATION=1}
            EntityCategoryContains=function() return false end
            unit={UnitId='sacu',BaseName='B',GetEntityId=function() return 1 end}
            brain={GetPlatoonUniquelyNamed=function() return nil end,GetArmyIndex=function() return 2 end,
                GetListOfUnits=function() scans=scans+1; return {unit} end,
                GetPlatoonsList=function() return {} end,
                BaseManagers={B={SupportACUQuantity=1,CurrentSupportACUCount=1,SupportACUsBuilding=0}}}
        ''')
        lua.execute((ROOT / 'Campaign_AI_Overhaul/lua/CoopAIDiagnostics.lua').read_text())
        return lua

    def test_disabled_does_not_scan_or_log(self):
        lua = self.runtime()
        lua.execute("Snapshot(brain); Event(brain,'order','x'); UnitEvent(brain,'sacu_task',unit,'assist')")
        self.assertEqual(lua.eval('scans'), 0)
        self.assertEqual(lua.eval('#logs'), 0)

    def test_optional_methods_and_snapshot_rate(self):
        lua = self.runtime()
        lua.execute('ScenarioInfo.Options.CoopAIDiagnostics=2; Snapshot(brain); Snapshot(brain)')
        self.assertEqual(lua.eval('scans'), 1)
        self.assertIn('repeat=unavailable queue_count=unavailable', lua.eval('logs[3]'))
        lua.execute('now=29; Snapshot(brain)')
        self.assertEqual(lua.eval('scans'), 1)
        lua.execute('now=30; Snapshot(brain)')
        self.assertEqual(lua.eval('scans'), 2)

    def test_optional_method_failure_is_logged_not_raised(self):
        lua = self.runtime()
        lua.execute("ScenarioInfo.Options.CoopAIDiagnostics=2; unit.IsRepeatQueue=function() error('unsupported') end; Snapshot(brain)")
        self.assertIn('repeat=read_error', lua.eval('logs[3]'))

    def test_callable_sim_method_and_nil_result(self):
        lua = self.runtime()
        lua.execute("""
            ScenarioInfo.Options.CoopAIDiagnostics=2
            unit.IsRepeatQueue=setmetatable({}, {__call=function(_, self) return false end})
            unit.GetCommandQueue=function() return nil end
            Snapshot(brain)
        """)
        self.assertIn('repeat=false queue_count=unavailable', lua.eval('logs[3]'))

    def test_base_and_cap_snapshot_and_throttle(self):
        lua = self.runtime()
        lua.execute("""
            ScenarioInfo.Options.CoopAIDiagnostics=2
            GetArmyUnitCap=function(a) return 500 end
            GetArmyUnitCostTotal=function(a) return 499 end
            local b=brain.BaseManagers.B
            b.EngineerQuantity=8; b.EngineersBuilding=2
            b.ConstructionEngineers={1,2}; b.MaximumConstructionEngineers=4
            b.ConstructionAssistBool=false; b.NumPermanentAssisting=1
            b.PermanentAssistCount=2; b.PermanentAssisters={[unit]=true}
            Snapshot(brain); Snapshot(brain)
        """)
        self.assertIn('army_cost=499 army_cap=500', lua.eval('logs[1]'))
        for part in ['engineer_target=8', 'construction_current=2', 'construction_max=4',
                     'construction_assist=false', 'permanent_current=1', 'permanent_target=2',
                     'permanent_registry=1']:
            self.assertIn(part, lua.eval('logs[2]'))
        self.assertEqual(lua.eval('#logs'), 3)

    def test_pre_kill_marker_immediately_precedes_original_kill(self):
        # DIAG1.5 is the historical baseline; SAFETY1.0 removes this Kill.
        with zipfile.ZipFile(ROOT / 'downloads/Campaign_AI_Overhaul-diag1.5-test.zip') as archive:
            source = archive.read('Coop_AI_Mod/hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua').decode()
        start = source.index('function EngineerUpgradeThread(unit)')
        src = source[start:]
        lua = self.runtime()
        lua.execute("""
            CoopDiag={Enabled=Enabled,Event=Event}
            categories={TECH1=1,TECH2=2}
            EntityCategoryContains=function(category, unit) return category==1 end
            BMBC={HighestFactoryLevelGreater=function() return true end}
            brain.Name='AI'; brain.BaseManagers.B={}
            unit.Brain=brain; unit.EntityId=42; unit.EngineerData={BaseName='B'}
            unit.IsUnitState=function() return false end
            unit.Kill=function(self) self.killed=true end
            WaitTicks=function() error('unexpected wait') end
        """)
        lua.execute(src)
        lua.execute('ScenarioInfo.Options.CoopAIDiagnostics=2; EngineerUpgradeThread(unit)')
        self.assertTrue(lua.eval('unit.killed'))
        self.assertIn('engineer_pre_kill:B entity=42', lua.eval('logs[1]'))
        lua.execute('EngineerUpgradeThread(unit)')
        self.assertEqual(lua.eval('#logs'), 1)
        lua.execute('now=30; EngineerUpgradeThread(unit)')
        self.assertEqual(lua.eval('#logs'), 2)

    def test_task_events_only_on_change(self):
        lua = self.runtime()
        lua.execute("""
            ScenarioInfo.Options.CoopAIDiagnostics=2
            UnitEvent(brain,'sacu_task',unit,'assist')
            UnitEvent(brain,'sacu_task',unit,'assist')
            UnitEvent(brain,'sacu_task',unit,'construction')
        """)
        self.assertEqual(lua.eval('#logs'), 2)

    def test_module_import_uses_active_mod_location_in_all_three_hooks(self):
        for folder in ['coop_ai_mod', 'coop_ai_mod2', 'custom_folder']:
            for name in ['aibrains/campaign-ai.lua', 'AI/AttackManager.lua',
                         'AI/OpAI/BaseManagerPlatoonThreads.lua']:
                with self.subTest(folder=folder, hook=name):
                    lua = LuaRuntime()
                    text = (MOD / name).read_text()
                    start = text.index('local CoopDiag\n')
                    marker = "assert(CoopDiag, 'Coop AI diagnostics: active mod campaign_ai_overhaul not found')"
                    end = text.index(marker) + len(marker)
                    lua.execute("__active_mods={{uid='unrelated',location='/mods/other'},"
                                "{uid='campaign_ai_overhaul',location='/mods/" + folder + "'}}; "
                                "importedPaths={}; import=function(path) importedPaths[path]=true; return {} end")
                    lua.execute(text[start:end])
                    self.assertTrue(lua.globals().importedPaths['/mods/' + folder + '/lua/CoopAIDiagnostics.lua'])
                    if name == 'AI/OpAI/BaseManagerPlatoonThreads.lua':
                        self.assertTrue(lua.globals().importedPaths[
                            '/mods/' + folder + '/lua/CoopBonusFactoryEngineers.lua'])
        self.assertTrue((ROOT / 'Campaign_AI_Overhaul/lua/CoopAIDiagnostics.lua').is_file())
        self.assertFalse((MOD / 'CoopAIDiagnostics.lua').exists())

    def test_pbm_priority_compatibility_without_legacy_method(self):
        text = (MOD / 'aibrains/campaign-ai.lua').read_text()
        start = text.index('PBMSortPlatoonsViaPriority = function(')
        end = text.index('    PlatoonBuildManagerThread = function(', start)
        source = text[start:end].rsplit('end,', 1)[0] + 'end'
        lua = LuaRuntime()
        lua.execute('CampaignAIBrain={}; CoopDiag={Enabled=function() return false end}; table.getn=function(t) return #t end; table.sort=function() error("native sort must not be called") end')
        lua.execute(source)
        lua.execute("""
            low={Priority=1,PlatoonHandles={'BUILDING'}}
            high={Priority=1200}; mid={Priority=5}
            brain={PBM={Platoons={Air={low,high,mid}},NeedSort={Air=true}}}
            PBMSortPlatoonsViaPriority(brain,'Air')
        """)
        self.assertTrue(lua.eval('brain.PBM.Platoons.Air[1]==high'))
        self.assertTrue(lua.eval('brain.PBM.Platoons.Air[3]==low'))
        self.assertFalse(lua.eval('brain.PBM.NeedSort.Air'))
        self.assertEqual(lua.eval('low.PlatoonHandles[1]'), 'BUILDING')
        lua.execute("""
            original=brain.PBM.Platoons.Air
            original[1]=low; original[2]=nil; original[3]=high
            original[97]=mid; original[416]=nil
            brain.PBM.NeedSort.Air=true
            PBMSortPlatoonsViaPriority(brain,'Air')
        """)
        self.assertTrue(lua.eval('brain.PBM.Platoons.Air==original'))
        self.assertTrue(lua.eval('original[1]==high and original[2]==mid and original[3]==low'))
        self.assertTrue(lua.eval('original[97]==nil'))
        lua.execute("CampaignAIBrain.PBMSortPlatoonsViaPriority=function(self,t) delegated=t; return 42 end")
        self.assertEqual(lua.execute("return PBMSortPlatoonsViaPriority(brain,'Gate')"), 42)
        self.assertEqual(lua.eval('delegated'), 'Gate')

    def test_diagnostic_description_is_single_line_and_bounded(self):
        lua = self.runtime()
        lua.execute("repr=function() return string.rep('x', 1100) .. string.char(10) .. 'tail' end")
        text = lua.execute('return Describe({})')
        self.assertNotIn('\n', text)
        self.assertLessEqual(len(text), 1036)

    def test_lobby_option_default_off_with_toggle_registered(self):
        lua = LuaRuntime()
        lua.execute((ROOT / 'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        self.assertEqual(lua.execute("for _,v in ipairs(AIOpts) do if v.key=='CoopAIDiagnostics' then return v.default end end"), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
