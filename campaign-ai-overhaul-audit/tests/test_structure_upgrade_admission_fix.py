"""v33 production admission/mission integration; isolated stubs, NOT FAF.

Includes inherited pinned SpawnGroup, actual mod callbacks and failsafe loop.
Frozen v32 known-loss tests live separately and keep asserting the old gap.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest
import zipfile

from test_structure_auto_upgrade import runtime, ROOT, MOD
from test_mission_objective_upgrade import adapt


def fixed_runtime():
    lua=runtime(live=True)
    lua.execute('''
        manager.CoopStructureAutoPolicy=upgrades
        manager.LevelNames={}; brain.BaseTemplates={}
        function Maintained(u,group)
            group=group or 'Group'
            local levels=manager.LevelNames
            local level
            for _,v in pairs(levels) do if v.Name==group then level=v end end
            if not level then level={Name=group,Priority=100}; table.insert(levels,level) end
            local key='B'..group
            brain.BaseTemplates[key]=brain.BaseTemplates[key] or {UnitNames={}}
            local names=brain.BaseTemplates[key].UnitNames
            names[u.EntityId]={[1]=u.UnitName}
            u.BaseName=nil
            return names
        end
        function Scan(n) for i=1,(n or 150) do assert(upgrades.Step(manager)<=4) end end
        function HasGoal(u,goal) return upgrades.MissionSatisfied(manager,u,goal)==true end
    ''')
    return lua


def install_callbacks(lua):
    for file,name in [('hook/lua/AI/OpAI/BaseManager.lua','FailSafeUpgradeOnStopBeingBuilt'),
                      ('hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua','UpgradeOnStopBeingBuilt')]:
        source=(MOD/file).read_text();a=source.index('function '+name+'(');b=source.index('\nend',a)+len('\nend')
        lua.execute(adapt(source[a:b]))
    lua.execute('''
        UpgradeTemplates={StructureUpgradeTemplates={[1]={}}}
        brain.GetFactionIndex=function() return 1 end
        brain.FindUpgradeBP=function(self,id) return 'stock_next' end
        stockOrders=0
        FailSafeUpgradeBaseManagerStructure=function() stockOrders=stockOrders+1 end
        UpgradeBaseManagerStructure=function() stockOrders=stockOrders+1 end
        function CallCallbacks(u)
            u.Brain=brain
            FailSafeUpgradeOnStopBeingBuilt(u); UpgradeOnStopBeingBuilt(u)
        end
    ''')


class StructureAdmissionFixTests(unittest.TestCase):
    def run_lua(self,code):
        lua=fixed_runtime();lua.execute(code);return lua

    def test_initial_spawn_with_exact_maintained_template_name_is_accepted(self):
        fixture=json.loads((ROOT/'campaign-ai-overhaul-audit/tests/fixtures/faf-initial-structure-registration.json').read_text())
        lua=fixed_runtime()
        source=fixture['source'].replace('function BM:SpawnGroup(','function SpawnGroup(self,')
        lua.execute(source.replace('for _, v in unitGroup do','for _, v in pairs(unitGroup) do'))
        lua.execute('''
            local u=New(1,'initial_sensor','sensor_next'); Maintained(u)
            ScenarioUtils={CreateArmyGroup=function() return {u} end}
            SpawnGroup(manager,'Group',false,false)
            assert(u.BaseName==nil and ScenarioInfo.UnitNames[3].N1==u)
            Scan(); assert(#orders==1 and orders[1].unit==u and u.BaseName=='B')
            assert(manager.CurrentEngineerCount==2)
        ''')

    def test_name_membership_does_not_need_position_or_radius(self):
        self.run_lua('''
            local u=New(1,'source','dest'); Maintained(u)
            u.GetPosition=function() error('no spatial lookup permitted') end
            manager.Position=nil; manager.Radius=nil
            Scan(); assert(#orders==1)
        ''')

    def test_factory_upgrade_never_starves_nonfactory_orders(self):
        # game_28250996 (v38): every completed pass reported upgrading=true while
        # the stock factory scheduler kept upgrading factories, so the module
        # ordered nothing for 4+ minutes. Factory upgrades are not its business.
        self.run_lua("""
            local f=New(9,'sup_factory','sup_factory_next'); f.factory=true
            local m=New(1,'source','dest'); Maintained(m); f.BaseName='B'
            ScenarioInfo.UnitNames[3].N9=f
            f.states.Upgrading=true
            Scan(); assert(#orders==1 and orders[1].unit==m)
        """)

    def test_observed_nonfactory_upgrade_still_latches_the_pass(self):
        self.run_lua("""
            local other=New(9,'sensor','sensor_next'); Maintained(other); other.BaseName='B'
            local m=New(1,'source','dest'); Maintained(m)
            other.states.Upgrading=true
            Scan(); assert(#orders==0)
            other.states.Upgrading=false; now=100; Scan(); assert(#orders==1 and orders[1].unit==m)
        """)

    def test_nil_base_without_membership_is_not_claimed(self):
        self.run_lua("local u=New(1,'source','dest'); u.BaseName=nil; Scan(); assert(#orders==0 and u.BaseName==nil)")

    def test_exact_registration_army_and_explicit_other_base_cannot_be_overridden(self):
        for change in ["u.BaseName='Other'",'u.Army=4','u.mobile=true','u.Dead=true',
                       "ScenarioInfo.UnitNames[3].N1=New(9,'other','other_next'); ScenarioInfo.UnitNames[3].N1.allowed=false"]:
            with self.subTest(change=change):
                self.run_lua("local u=New(1,'source','dest'); Maintained(u); "+change+"; Scan(); assert(#orders==0)")

    def test_invalid_group_or_removed_template_proof_fails_closed(self):
        for change in ["manager.LevelNames[1].Priority=0", "manager.LevelNames[1].Name='Other'",
                       'manager.LevelNames={}', 'brain.BaseTemplates.BGroup=nil',
                       'brain.BaseTemplates.BGroup.UnitNames={}', "brain.BaseTemplates.BGroup.UnitNames[1][1]='wrong'"]:
            with self.subTest(change=change):
                self.run_lua("local u=New(1,'source','dest'); Maintained(u); "+change+"; Scan(); assert(#orders==0)")

    def test_membership_rechecked_after_pass_observes_candidate(self):
        self.run_lua('''
            local u=New(1,'source','dest'); local names=Maintained(u)
            for i=2,30 do local v=New(i,'s'..i,'d'..i); v.allowed=false end
            while not (manager.CoopStructureAutoState and manager.CoopStructureAutoState.scan
                and manager.CoopStructureAutoState.scan.best) do upgrades.Step(manager) end
            names[1][1]='removed'; Scan(); assert(#orders==0 and u.BaseName==nil)
        ''')

    def test_completed_map_goal_can_extend_with_stale_set_to_upgrade_flag(self):
        self.run_lua('''
            local u=New(1,'middle','next'); Maintained(u); u.SetToUpgrade=true
            manager.UpgradeTable={{UnitName=u.UnitName,FinalUnit='middle'}}
            Scan(); assert(#orders==1 and orders[1].target=='next')
            local new=Complete(u,'next')
            assert(new.UnitName=='N1' and new.BaseName=='B' and HasGoal(new,'middle'))
            assert(manager.UpgradeTable[1].FinalUnit=='middle')
        ''')

    def test_unfinished_or_new_mission_goal_is_left_to_stock(self):
        for goal in ['future_goal','different_goal']:
            self.run_lua("local u=New(1,'middle','next'); Maintained(u); manager.UpgradeTable={{UnitName='N1',FinalUnit='"+goal+"'}}; Scan(); assert(#orders==0)")

    def test_duplicate_mission_names_fail_closed(self):
        self.run_lua('''
            local u=New(1,'middle','next'); Maintained(u)
            manager.UpgradeTable={{UnitName='N1',FinalUnit='middle'},{UnitName='N1',FinalUnit='next'}}
            Scan(); assert(#orders==0)
        ''')

    def test_large_legitimate_mission_table_is_budgeted_not_globally_rejected(self):
        self.run_lua('''
            local u=New(1,'middle','next'); Maintained(u)
            for i=1,160 do manager.UpgradeTable[i]={UnitName='unrelated'..i,FinalUnit='goal'..i} end
            manager.UpgradeTable[161]={UnitName='N1',FinalUnit='middle'}
            Scan(200); assert(#orders==1)
        ''')

    def test_mission_append_or_table_replacement_invalidates_pass(self):
        for change in ["table.insert(manager.UpgradeTable,{UnitName='N1',FinalUnit='future'})",
                       "manager.UpgradeTable={{UnitName='N1',FinalUnit='future'}}"]:
            self.run_lua('''
                local u=New(1,'source','dest'); Maintained(u)
                for i=2,30 do local v=New(i,'s'..i,'d'..i); v.allowed=false end
                while not (manager.CoopStructureAutoState and manager.CoopStructureAutoState.scan
                    and manager.CoopStructureAutoState.scan.best) do upgrades.Step(manager) end
            '''+change+'''; Scan(); assert(#orders==0)''')

    def test_same_entry_mission_change_revalidated_before_order(self):
        self.run_lua('''
            local u=New(1,'middle','next'); Maintained(u)
            manager.UpgradeTable={{UnitName='N1',FinalUnit='middle'}}
            for i=2,20 do local v=New(i,'s'..i,'d'..i); v.allowed=false end
            while not (manager.CoopStructureAutoState and manager.CoopStructureAutoState.scan
                and manager.CoopStructureAutoState.scan.best) do upgrades.Step(manager) end
            manager.UpgradeTable[1].FinalUnit='future'; Scan(); assert(#orders==0)
        ''')

    def test_same_length_other_name_rewrite_is_detected_by_final_preflight(self):
        self.run_lua("""
            local u=New(1,'middle','next'); Maintained(u)
            manager.UpgradeTable={{UnitName='other_name',FinalUnit='other_goal'}}
            for i=2,30 do local v=New(i,'s'..i,'d'..i); v.allowed=false end
            while not (manager.CoopStructureAutoState and manager.CoopStructureAutoState.scan
                and manager.CoopStructureAutoState.scan.best) do upgrades.Step(manager) end
            manager.UpgradeTable[1]={UnitName='N1',FinalUnit='future'}
            Scan(); assert(#orders==0)
        """)

    def test_stock_completion_callbacks_do_not_extend_already_satisfied_goal_again(self):
        lua=fixed_runtime();install_callbacks(lua)
        lua.execute('''
            local u=New(1,'middle','next'); Maintained(u)
            manager.UpgradeTable={{UnitName='N1',FinalUnit='middle'}}
            Scan(); local new=Complete(u,'next'); CallCallbacks(new)
            assert(stockOrders==0 and #orders==1 and HasGoal(new,'middle'))
            manager.UpgradeTable[1].FinalUnit='new_map_goal'
            CallCallbacks(new); assert(stockOrders==2 and not HasGoal(new,'new_map_goal'))
        ''')

    def test_actual_failsafe_loop_preserves_goal_table_and_skips_only_valid_witness(self):
        lua=fixed_runtime();install_callbacks(lua)
        source=(MOD/'hook/lua/AI/OpAI/BaseManager.lua').read_text()
        a=source.index('    UpgradeCheckThread = function(');b=source.index('\n    end,',a)+len('\n    end')
        lua.execute(adapt(source[a:b]))
        lua.execute('''
            local u=New(1,'middle','next'); Maintained(u)
            manager.UpgradeTable={{UnitName='N1',FinalUnit='middle'}}
            Scan(); local new=Complete(u,'next')
            manager.GetAllBaseFactories=function() return {} end
            manager.EngineersBuilding=0; manager.SupportACUsBuilding=0
            manager.BaseManagerUpgrade=function() stockOrders=stockOrders+1 end
            WaitSeconds=function() coroutine.yield() end
            local co=coroutine.create(function() UpgradeCheckThread(manager) end)
            assert(coroutine.resume(co)); assert(stockOrders==0 and manager.UpgradeTable[1].FinalUnit=='middle')
            manager.UpgradeTable[1].FinalUnit='new_goal'
            assert(coroutine.resume(co)); assert(stockOrders==1)
        ''')

    def test_witness_not_inferred_for_unmarked_higher_tech_or_rebuilt_same_name(self):
        lua=fixed_runtime();install_callbacks(lua)
        lua.execute('''
            local u=New(1,'middle','next'); Maintained(u)
            manager.UpgradeTable={{UnitName='N1',FinalUnit='middle'}}
            Scan(); local new=Complete(u,'next'); assert(HasGoal(new,'middle'))
            local rebuilt=New(1,'higher','even_higher',3)
            assert(not HasGoal(rebuilt,'middle')); CallCallbacks(rebuilt); assert(stockOrders==2)
        ''')

    def test_witness_rejected_after_owner_name_manager_changes_and_for_factories(self):
        for change in ['new.Army=4',"new.UnitName='other'",'new.factory=true',
                       'new.CoopStructureAutoSatisfied.current=u','new.CoopStructureAutoSatisfied.manager={}']:
            self.run_lua('''
                local u=New(1,'middle','next'); Maintained(u)
                manager.UpgradeTable={{UnitName='N1',FinalUnit='middle'}}
                Scan(); local new=Complete(u,'next'); assert(HasGoal(new,'middle'))
            '''+change+'''; assert(not HasGoal(new,'middle'))''')

    def test_cancellation_and_partial_result_do_not_satisfy_future_goal(self):
        self.run_lua('''
            local u=New(1,'middle','next'); Maintained(u)
            manager.UpgradeTable={{UnitName='N1',FinalUnit='middle'}}
            Scan(); local partial=New(9,'next',nil); partial.fraction=0.5; partial.Blueprint.General.UpgradesFrom='middle'; u.UnitBeingBuilt=partial
            StructureUnit.UpgradingState.OnStopBuild(u,partial)
            assert(ScenarioInfo.UnitNames[3].N1==u and not HasGoal(partial,'middle') and not HasGoal(u,'next'))
            now=60; partial.Dead=true; Scan(); assert(#orders==2)
        ''')

    def test_completion_after_disable_preserves_name_and_witness_without_new_orders(self):
        self.run_lua('''
            local u=New(1,'middle','next'); Maintained(u)
            manager.UpgradeTable={{UnitName='N1',FinalUnit='middle'}}
            Scan(); ScenarioInfo.Options.CoopStructureAutoUpgrade=1; manager.Active=false
            local new=Complete(u,'next'); assert(HasGoal(new,'middle') and new.BaseName=='B')
            now=100; Scan(); assert(#orders==1)
        ''')

    def test_multitier_mod_chain_retains_goal_and_prevents_cycles(self):
        self.run_lua('''
            local u=New(1,'mod_a','mod_b'); Maintained(u)
            manager.UpgradeTable={{UnitName='N1',FinalUnit='mod_a'}}
            Scan(); local b=Complete(u,'mod_b'); b.Blueprint.General.UpgradesTo='mod_c'
            __blueprints.mod_c={General={UpgradesFrom='mod_b'},CategoriesHash={STRUCTURE=true}}
            now=31; Scan(); assert(#orders==2)
            local c=Complete(b,'mod_c'); assert(HasGoal(c,'mod_a'))
            c.Blueprint.General.UpgradesTo='mod_a'; __blueprints.mod_a.General.UpgradesFrom='mod_c'
            now=62; Scan(); assert(#orders==2)
        ''')

    def test_next_map_goal_becomes_satisfied_only_when_exactly_reached(self):
        self.run_lua('''
            local u=New(1,'mod_a','mod_b'); Maintained(u)
            manager.UpgradeTable={{UnitName='N1',FinalUnit='mod_a'}}
            Scan(); local b=Complete(u,'mod_b')
            manager.UpgradeTable[1].FinalUnit='mod_c'
            b.Blueprint.General.UpgradesTo='mod_c'
            __blueprints.mod_c={General={UpgradesFrom='mod_b'},CategoriesHash={STRUCTURE=true}}
            now=31; Scan(); assert(#orders==1) -- stock owns the outstanding map goal
            -- Model stock finishing the exact next goal through the SAME common bridge.
            local c=Complete(b,'mod_c'); assert(not HasGoal(c,'mod_c'))
            c.Blueprint.General.UpgradesTo='mod_d'
            __blueprints.mod_d={General={UpgradesFrom='mod_c'},CategoriesHash={STRUCTURE=true}}
            now=62; Scan(); assert(#orders==2)
            local d=Complete(c,'mod_d'); assert(HasGoal(d,'mod_c') and HasGoal(d,'mod_a'))
        ''')

    def test_budget_counts_empty_rows_groups_and_mission_entries(self):
        self.run_lua('''
            for i=1,80 do
                manager.LevelNames[i]={Name='G'..i,Priority=100}
                brain.BaseTemplates['BG'..i]={UnitNames={[1]={},[2]={},[3]={}}}
                manager.UpgradeTable[i]={UnitName='absent'..i,FinalUnit='goal'}
            end
            for i=1,200 do assert(upgrades.Step(manager)<=4) end
            assert(manager.CoopStructureAutoState.examined<=800 and #orders==0)
        ''')

    def test_deleted_nested_cursor_restarts_safely(self):
        self.run_lua('''
            local u=New(1,'source','dest'); local names=Maintained(u)
            for i=2,50 do names[i]={[1]='unused'..i} end
            for i=1,100 do
                upgrades.Step(manager)
                local s=manager.CoopStructureAutoState.scan
                if s and s.phase=='members' and s.z then s.row[s.z]=nil; break end
            end
            Scan(); assert(#orders<=1)
        ''')

    def test_four_independent_runtimes_no_order_churn_or_budget_overrun(self):
        for instance in range(4):
            self.run_lua('''
                for i=1,20 do local u=New(i,'s'..i,'d'..i); Maintained(u) end
                Scan(400); assert(#orders==1 and manager.CoopStructureAutoState.examined<=1600)
            ''')

    def test_diagnostics_explain_no_candidates_and_are_rate_and_count_bounded(self):
        self.run_lua('''
            ScenarioInfo.Options.CAIOLogLevel=3
            local u=New(1,'source','dest'); u.BaseName=nil
            local co=coroutine.create(function() upgrades.Worker(manager) end)
            assert(coroutine.resume(co)); assert(coroutine.resume(co))
            Scan(); local text=table.concat(logs,'\\n')
            assert(string.find(text,'event=worker_started',1,true))
            assert(string.find(text,'reason=ready',1,true))
            assert(string.find(text,'unregistered=1',1,true))
            local before=#logs; Scan(1000); assert(#logs==before)
            for i=1,300 do now=i*31; Scan(10) end
            assert(#logs==96)
        ''')

    def test_worker_exits_on_manager_removal_and_warns_at_most_four_times(self):
        self.run_lua('''
            manager.GetEngineersBuilding=function() error('broken') end
            local co=coroutine.create(function() upgrades.Worker(manager) end)
            for i=1,20 do assert(coroutine.resume(co)) end
            assert(#warnings==4)
            brain.BaseManagers.B=nil
            assert(coroutine.resume(co)); assert(coroutine.status(co)=='dead')
        ''')

    def test_name_compare_and_swap_does_not_overwrite_map_replacement(self):
        self.run_lua("""
            local u=New(1,'middle','next'); Maintained(u)
            manager.UpgradeTable={{UnitName='N1',FinalUnit='middle'}}
            Scan(); local other=New(77,'map_other',nil)
            ScenarioInfo.UnitNames[3].N1=other
            local new=Complete(u,'next')
            assert(ScenarioInfo.UnitNames[3].N1==other and not HasGoal(new,'middle'))
        """)

    def test_pending_dead_or_foreign_unit_is_not_commanded_again(self):
        for change in ['u.Dead=true','u.Army=4']:
            self.run_lua("local u=New(1,'source','dest'); Maintained(u); Scan(); "+change+"; now=100; Scan(); assert(#orders==1)")

    def test_english_metadata_and_uid_preserve_requested_credits(self):
        lua=fixed_runtime();lua.execute((MOD/'mod_info.lua').read_text())
        self.assertEqual(lua.globals().name,'Campaign AI Overhaul')
        # The vault needs a fresh UID per upload, so the UID carries the release
        # number again; the name and the credits stay fixed.
        self.assertTrue(lua.globals().uid.startswith('campaign_ai_overhaul'))
        self.assertGreaterEqual(lua.globals().version,40)
        for text in ['Dhomie42','power526 (Discord) / MacJoystick (FAF)',
                     'AI disclosure: this fork was produced with extensive AI assistance']:
            self.assertIn(text,lua.globals().description)
        self.assertTrue(lua.globals().description.isascii())

    def test_archive_scope_source_parity_and_reproducibility(self):
        path=ROOT/'campaign-ai-overhaul-audit/tools/build_structure_admission_archive.py'
        spec=importlib.util.spec_from_file_location('structure_fix_builder',path)
        builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
        data=builder.BASELINE.read_bytes();output,manifest=builder.build(data)
        self.assertEqual(output,builder.OUTPUT.read_bytes())
        self.assertEqual(manifest,json.loads((ROOT/'campaign-ai-overhaul-audit/evidence/structure-admission-archive-manifest.json').read_text()))
        with zipfile.ZipFile(builder.BASELINE) as old,zipfile.ZipFile(builder.OUTPUT) as new:
            self.assertEqual(set(old.namelist()),set(new.namelist()))
            for name,entry in manifest['entries'].items():
                self.assertEqual(hashlib.sha256(new.read(name)).hexdigest(),entry['output'])
                if name not in manifest['changed_entries']:self.assertEqual(old.read(name),new.read(name),name)
            # Historical parity: the v33 archive matches its frozen release
            # inputs. Live-source parity for changed files follows in v34.
            fixtures=Path(__file__).parent/'fixtures/releases/v33'
            for file in ['lua/CoopStructureAutoUpgrade.lua','hook/lua/AI/OpAI/BaseManager.lua',
                         'hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua','mod_info.lua']:
                self.assertEqual(new.read('Coop_AI_Mod/'+file),
                                 (fixtures/Path(file).name).read_bytes(),file)
        with self.assertRaises(ValueError):builder.build(b'wrong baseline')


if __name__=='__main__':
    unittest.main()
