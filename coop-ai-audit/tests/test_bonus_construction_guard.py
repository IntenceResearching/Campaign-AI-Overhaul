"""Guard-only bonus loans: production Lua on deterministic sim stubs, NOT FAF.

No pathfinding or native production/guard scheduling is simulated. These tests
exercise membership, assignment, shared reservations and bounded scan work.
"""
import unittest
import hashlib
import importlib.util
import json
import zipfile
import subprocess
from pathlib import Path
from lupa import LuaRuntime
from test_engineer_production_recon import bonus_runtime, MOD


def runtime():
    lua = bonus_runtime()
    lua.execute('''
        math.mod=math.fmod -- Lua 5.4 harness compatibility, FAF/Lua 5.0 has math.mod
        ScenarioInfo.Options.CoopBonusConstructionGuard=2
        ScenarioInfo.Options.CoopFactoryEngineerAssist=8
        categories.STRUCTURE=1024
        local contains=EntityCategoryContains
        EntityCategoryContains=function(c,u)
            if c==1024 then return u.structure==true end
            return contains(c,u)
        end
        brain.GetArmyIndex=function() return 3 end
        brain.PlatoonExists=function(self,p) return p.alive~=false end
        manager.PermanentAssisters={}; manager.NumPermanentAssisting=7
        manager.ConstructionEngineers={}
        function manager:IsConstructionUnit(u)
            for _,v in ipairs(self.ConstructionEngineers) do if u==v then return true end end
            return false
        end
        home=manager.factories[1]; home.Army=3; manager.factories={home}
        deaths={}; guardOrders={}; workerStarts=0; workers={}; stops=0; disbands=0
        WARN=function() end; LOG=function() end
        TriggerFile.CreateUnitDestroyedTrigger=function(fn,u) deaths[u]=fn end
        brain.ForkThread=function(self,fn,...)
            workerStarts=workerStarts+1
            local args={...}; local co=coroutine.create(function() fn(self,table.unpack(args)) end)
            table.insert(workers,co); return co
        end
        WaitTicks=function(n) coroutine.yield(n) end
        brain.MakePlatoon=function()
            return {alive=true,SetPlatoonData=function(self,d) self.PlatoonData=d end,
                ForkAIThread=function(self,fn) self.thread=fn end,
                GetBrain=function() return brain end,
                GetPlatoonUnits=function(self) return self.units end,
                Stop=function(self)
                    stops=stops+1
                    for _,u in ipairs(self.units or {}) do u.guarded=nil end
                end}
        end
        brain.AssignUnitsToPlatoon=function(self,p,units) p.units=units end
        brain.DisbandPlatoon=function() disbands=disbands+1 end
        IssueGuard=function(units,target)
            for _,u in ipairs(units) do
                u.guarded=target; table.insert(guardOrders,{unit=u,target=target})
            end
        end
        function Add(id,x,z,y)
            local u=Engineer(id); u.Army=3; u.pos={x or 0,y or 0,z or 0}
            function u:GetAIBrain() return self.owner or brain end
            function u:GetPosition() return self.pos end
            function u:GetGuardedUnit() return self.guarded end
            function u:IsUnitState(s) return false end
            assert(bonus.BuildStarted(brain,{BaseName='B',TechLevel=1}))
            bonus.AdoptPlatoon(Delivery({u}))
            -- Locate the registered single-unit private platoon via a test hook.
            return u
        end
        private={}
        local assign=brain.AssignUnitsToPlatoon
        brain.AssignUnitsToPlatoon=function(self,p,units)
            assign(self,p,units); private[units[1]]=p
        end
        function Maintain(u)
            return bonus.MaintainAssistant(brain,private[u],u,'B',1)
        end
        function AtHome(u) Maintain(u); assert(u.guarded==home) end
        function Project(id,x,z)
            local p={structure=true,fraction=0.4,Army=3}
            function p:GetFractionComplete() return self.fraction end
            local leader={EntityId=id,Army=3,pos={x or 0,0,z or 0},UnitBeingBuilt=p,guards={},building=true}
            function leader:GetPosition() return self.pos end
            function leader:IsUnitState(s) return s=='Building' and self.building end
            function leader:GetGuards() return self.guards end
            table.insert(manager.ConstructionEngineers,leader)
            return leader,p
        end
        function Scan(n) for i=1,(n or 1) do assert(bonus.ConstructionStep(manager)<=4) end end
        function Loan(u) return manager.CoopBonusFactoryEngineerState.loans[u] end
        function Kill(u) u.Dead=true; deaths[u](u) end
    ''')
    return lua


class BonusConstructionGuardTests(unittest.TestCase):
    def run_lua(self, source):
        lua = runtime()
        lua.execute(source)
        return lua

    def test_nearest_xz_ignores_height_and_breaks_tie_by_entity_id(self):
        self.run_lua('''
            local a=Add(30,10,0); local b=Add(20,-10,0,9000); local c=Add(40,25,0)
            AtHome(a); AtHome(b); AtHome(c); local leader=Project(100,0,0)
            Scan(); assert(Loan(b) and Loan(b).leader==leader and not Loan(a) and not Loan(c))
        ''')

    def test_borrow_seed_helper_tie_breaks_by_entity_id(self):
        # Equidistant helpers: the lower EntityId must win in both
        # insertion orders, because pairs() order over unit-keyed
        # tables can differ between co-op peers (sim determinism).
        for first, second in ((30, 20), (20, 30)):
            self.run_lua(f'''
                local h1=Add({first},{10 if first == 30 else -10},0)
                local h2=Add({second},{10 if second == 30 else -10},0)
                local unit, platoon = bonus.BorrowSeedHelper(brain, 'Elsewhere', {{0,0,0}})
                assert(unit and unit.EntityId==20 and platoon==private[unit])
                local unit2 = bonus.BorrowSeedHelper(brain, 'Elsewhere', {{0,0,0}})
                assert(unit2 and unit2.EntityId==30)
            ''')

    def test_loan_keeps_home_count_and_does_not_request_a_replacement(self):
        self.run_lua('''
            ScenarioInfo.Options.CoopFactoryEngineerAssist=3
            local a=Add(1,1); local b=Add(2,2); local c=Add(3,3)
            AtHome(a); AtHome(b); AtHome(c); Project(100)
            Scan(); Maintain(a)
            assert(bonus.CountForFactory(manager,home)==3 and not bonus.CanBuild(brain,1,'B'))
            assert(manager.CurrentEngineerCount==1 and manager.NumPermanentAssisting==7)
            assert(next(manager.PermanentAssisters)==nil and disbands==0)
        ''')

    def test_worker_reserves_but_only_existing_helper_thread_issues_guard(self):
        self.run_lua('''
            local a=Add(1,1); local b=Add(2,9); AtHome(a); AtHome(b)
            local leader=Project(100); local before=#guardOrders
            Scan(); assert(#guardOrders==before and a.guarded==home)
            Maintain(a); assert(a.guarded==leader and #guardOrders==before+1)
            for i=1,20 do Maintain(a) end
            assert(#guardOrders==before+1 and workerStarts==1)
        ''')

    def test_project_completion_returns_home_without_losing_membership(self):
        self.run_lua('''
            local a=Add(1,1); local b=Add(2,9); AtHome(a); AtHome(b)
            local leader,p=Project(100); Scan(); Maintain(a); p.fraction=1
            Maintain(a); assert(a.guarded==home and not Loan(a))
            assert(bonus.CountForFactory(manager,home)==2 and disbands==0)
            assert(not manager.CoopConstructionAssistReservations[a])
        ''')

    def test_cancelled_replaced_or_dead_project_releases_loan(self):
        for action in ['leader.building=false', 'p.Dead=true',
                       'leader.UnitBeingBuilt={}', 'manager.ConstructionEngineers={}']:
            with self.subTest(action=action):
                self.run_lua('''
                    local a=Add(1,1); local b=Add(2,9); AtHome(a); AtHome(b)
                    local leader,p=Project(100); Scan(); Maintain(a)
                ''' + action + '''
                    Maintain(a); assert(not Loan(a) and a.guarded==home and disbands==0)
                ''')

    def test_dead_leader_project_is_inherited_then_helper_returns_home(self):
        self.run_lua('''
            local a=Add(1,1); local b=Add(2,9); AtHome(a); AtHome(b)
            local leader,p=Project(100); Scan(); Maintain(a)
            assert(a.guarded==leader)
            leader.Dead=true; Maintain(a)
            assert(Loan(a) and Loan(a).inherited and a.guarded==p)
            p.fraction=1; Maintain(a)
            assert(not Loan(a) and a.guarded==home and disbands==0)
        ''')

    def test_dead_leader_with_dead_project_returns_home_at_once(self):
        self.run_lua('''
            local a=Add(1,1); local b=Add(2,9); AtHome(a); AtHome(b)
            local leader,p=Project(100); Scan(); Maintain(a)
            leader.Dead=true; p.Dead=true
            Maintain(a); assert(not Loan(a) and a.guarded==home)
        ''')

    def test_dead_leader_in_cached_selection_is_dropped_without_touching_it(self):
        self.run_lua('''
            local a=Add(1,1); local b=Add(2,2); local c=Add(3,3); local d=Add(4,4); local e=Add(5,5)
            AtHome(a); AtHome(b); AtHome(c); AtHome(d); AtHome(e)
            local leader=Project(100)
            assert(bonus.ConstructionStep(manager)==4)
            assert(manager.CoopBonusFactoryEngineerState.selection~=nil)
            leader.Dead=true
            assert(bonus.ConstructionStep(manager)==0)
            assert(manager.CoopBonusFactoryEngineerState.selection==nil)
        ''')

    def test_disabled_option_returns_loan_home_and_keeps_private_pool(self):
        self.run_lua('''
            local a=Add(1,1); local b=Add(2,9); AtHome(a); AtHome(b)
            Project(100); Scan(); Maintain(a)
            ScenarioInfo.Options.CoopBonusConstructionGuard=1
            Maintain(a); Scan(); assert(not Loan(a) and a.guarded==home)
            assert(a.CoopBonusFactoryManager==manager and disbands==0)
        ''')

    def test_ordinary_staff_deficit_no_longer_dumps_bonus_helpers_into_pool(self):
        self.run_lua('''
            local a=Add(1); AtHome(a); manager.CurrentEngineerCount=0
            for i=1,5 do Maintain(a) end
            assert(a.guarded==home and a.CoopBonusFactoryManager==manager and disbands==0)
            assert(bonus.CountForFactory(manager,home)==1)
        ''')

    def test_inactive_or_disabled_base_holds_once_and_resumes_without_disband(self):
        for action, undo in [('manager.Active=false', 'manager.Active=true'),
                             ('ScenarioInfo.Options.CoopFactoryEngineerAssist=0',
                              'ScenarioInfo.Options.CoopFactoryEngineerAssist=8')]:
            with self.subTest(action=action):
                self.run_lua('''
                    local a=Add(1); AtHome(a); local before=stops
                ''' + action + '''
                    for i=1,10 do Maintain(a) end
                    assert(stops==before+1 and bonus.CountForFactory(manager,home)==1 and disbands==0)
                ''' + undo + '''
                    Maintain(a); assert(a.guarded==home)
                ''')

    def test_lost_home_holds_privately_then_accepts_higher_tier_replacement(self):
        self.run_lua('''
            local a=Add(1); AtHome(a); home.Dead=true; manager.factories={}
            local before=stops
            for i=1,5 do Maintain(a) end
            assert(stops==before+1 and disbands==0 and a.CoopBonusFactoryManager==manager)
            local new=Factory(200,3); new.Army=3; manager.factories={new}
            Maintain(a); assert(a.guarded==new and bonus.CountForFactory(manager,new)==1)
        ''')

    def test_captured_home_is_not_guarded_as_a_friendly_factory(self):
        self.run_lua('''
            local a=Add(1); AtHome(a); home.Army=4
            Maintain(a); assert(not a.guarded and disbands==0)
        ''')

    def test_helper_death_releases_reservation_home_and_reuses_member_slot(self):
        self.run_lua('''
            local a=Add(1,1); local b=Add(2,9); AtHome(a); AtHome(b)
            Project(100); Scan(); local slot=manager.CoopBonusFactoryEngineerState.memberSlots[a]
            Kill(a); assert(not Loan(a) and bonus.CountForFactory(manager,home)==1)
            assert(not manager.CoopConstructionAssistReservations[a])
            local c=Add(3); assert(manager.CoopBonusFactoryEngineerState.memberSlots[c]==slot)
        ''')

    def test_ownership_change_cleans_old_registry_without_ordering_foreign_unit(self):
        self.run_lua('''
            local a=Add(1); AtHome(a); local before=stops
            a.owner={}; a.Army=4
            assert(not Maintain(a) and stops==before and disbands==0)
            assert(not a.CoopBonusFactoryManager and bonus.CountForFactory(manager,home)==0)
        ''')

    def test_foreign_or_mobile_or_unregistered_project_is_never_borrowed_for(self):
        for action in ['leader.Army=4', 'p.structure=false', 'manager.ConstructionEngineers={}',
                       'leader.building=false', 'p.fraction=1']:
            with self.subTest(action=action):
                self.run_lua('''
                    local a=Add(1); local b=Add(2); AtHome(a); AtHome(b)
                    local leader,p=Project(100)
                ''' + action + '''
                    Scan(4); assert(not Loan(a) and not Loan(b))
                ''')

    def test_last_unloaned_factory_helper_is_retained(self):
        self.run_lua('''
            local a=Add(1,1); local b=Add(2,9); AtHome(a); AtHome(b)
            Project(100); Project(101); Scan(10)
            assert(Loan(a) and not Loan(b))
        ''')

    def test_existing_guards_and_pending_reservations_share_project_admission(self):
        for mode in ['guards', 'pending', 'large_registry']:
            with self.subTest(mode=mode):
                self.run_lua('''
                    local a=Add(1); local b=Add(2); AtHome(a); AtHome(b)
                    local leader=Project(100)
                ''' + {'guards': "leader.guards={{},{}}",
                       'pending': "manager.CoopConstructionAssistReservations={[{}]={leader=leader,untilTime=30},[{}]={leader=leader,untilTime=30}}",
                       'large_registry': "manager.CoopConstructionAssistReservations={}; for i=1,17 do manager.CoopConstructionAssistReservations[{}]={leader={},untilTime=30} end"}[mode] + '''
                    Scan(4); assert(not Loan(a) and not Loan(b))
                ''')

    def test_guard_and_matching_reservation_are_not_double_counted(self):
        self.run_lua('''
            local a=Add(1,1); local b=Add(2,2); local c=Add(3,3)
            AtHome(a); AtHome(b); AtHome(c); local leader=Project(100)
            Scan(); Maintain(a); leader.guards={a}
            Scan(); assert(Loan(b))
            Scan(5); assert(not Loan(c))
        ''')

    def test_nearest_scan_spans_steps_and_never_examines_more_than_four_slots(self):
        self.run_lua('''
            local units={}
            for i=1,8 do units[i]=Add(i,20-i); AtHome(units[i]) end
            Project(100)
            assert(bonus.ConstructionStep(manager)==4)
            assert(not next(manager.CoopBonusFactoryEngineerState.loans))
            assert(bonus.ConstructionStep(manager)==4)
            assert(Loan(units[8]))
        ''')

    def test_valid_loan_is_not_reshuffled_when_another_helper_moves_closer(self):
        self.run_lua('''
            local a=Add(1,1); local b=Add(2,9); local c=Add(3,10)
            AtHome(a); AtHome(b); AtHome(c); local leader=Project(100)
            Scan(); Maintain(a); local previous=Loan(a)
            b.pos={0,0,0}; Scan(8); Maintain(a)
            assert(Loan(a)==previous and a.guarded==leader)
        ''')

    def test_worker_is_singleton_and_yields_between_steps(self):
        self.run_lua('''
            local a=Add(1); local b=Add(2); AtHome(a); AtHome(b); Project(100)
            for i=1,10 do Maintain(a); Maintain(b) end
            assert(workerStarts==1)
            local ok,n=coroutine.resume(workers[1]); assert(ok and n==6)
            ok,n=coroutine.resume(workers[1]); assert(ok and n==10)
        ''')

    def test_missing_option_does_not_enable_borrowing_for_legacy_presets(self):
        self.run_lua('''
            ScenarioInfo.Options.CoopBonusConstructionGuard=nil
            local a=Add(1); local b=Add(2); AtHome(a); AtHome(b); Project(100)
            Scan(4); assert(not Loan(a) and workerStarts==0)
        ''')

    def test_actual_helper_coroutine_staggers_start_and_keeps_150_tick_maintenance(self):
        self.run_lua("""
            local a=Add(11)
            local co=coroutine.create(function() private[a].thread(private[a]) end)
            local ok,n=coroutine.resume(co); assert(ok and n==12)
            ok,n=coroutine.resume(co); assert(ok and n==150 and a.guarded==home)
            local before=#guardOrders
            ok,n=coroutine.resume(co); assert(ok and n==150 and #guardOrders==before)
        """)

    def test_synthetic_four_instances_keep_scan_budget_and_stable_commands(self):
        # Four independent stub states, NOT a multiplayer performance test.
        for instance in range(4):
            with self.subTest(instance=instance):
                self.run_lua("""
                    local units={}
                    for i=1,8 do units[i]=Add(i,i); AtHome(units[i]) end
                    Project(100)
                    for step=1,200 do
                        assert(bonus.ConstructionStep(manager)<=4)
                        for _,u in ipairs(units) do Maintain(u) end
                    end
                    local stats=manager.CoopBonusFactoryEngineerState.loanStats
                    assert(stats.examined<=800 and stats.started==2 and stats.ended==0)
                    assert(#guardOrders==10 and workerStarts==1 and disbands==0)
                """)

    def test_v31_archive_scope_integrity_and_new_module_parity(self):
        root = MOD.parent
        manifest=json.loads((root/'coop-ai-audit/evidence/bonus-guard-archive-manifest.json').read_text())
        path=root/'downloads/Coop_AI_Mod-bonus-guard-loans-test.zip'
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),manifest['output_sha256'])
        self.assertEqual(len(manifest['changed_entries']),4)
        with zipfile.ZipFile(path) as z:
            self.assertEqual(set(z.namelist()),set(manifest['entries']))
            for name,entry in manifest['entries'].items():
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),entry['output'])
                if name not in manifest['changed_entries']: self.assertEqual(entry['baseline'],entry['output'])
            self.assertEqual(z.read('Coop_AI_Mod/lua/CoopBonusFactoryEngineers.lua'),
                             (Path(__file__).parent/'fixtures/releases/v31/CoopBonusFactoryEngineers.lua').read_bytes())
            lua=LuaRuntime();lua.execute(z.read('Coop_AI_Mod/lua/AI/LobbyOptions/LobbyOptions.lua').decode())
            opts={o.key:o for o in lua.globals().AIOpts.values()}
            self.assertEqual(opts['CoopBonusConstructionGuard'].default,2)
            self.assertEqual(opts['CoopFactoryAutoUpgrade'].default,2)
            self.assertIn('CoopAttackPressure',opts);self.assertIn('CoopDiagnosticMode',opts)

    def test_v31_builder_is_reproducible_and_rejects_wrong_baseline(self):
        root=MOD.parent
        spec=importlib.util.spec_from_file_location('bonus_guard_builder',root/'coop-ai-audit/tools/build_bonus_guard_archive.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        data=(root/'downloads/Coop_AI_Mod-bonus-factory-engineers-test.zip').read_bytes()
        output,_=module.build(data)
        self.assertEqual(output,(root/'downloads/Coop_AI_Mod-bonus-guard-loans-test.zip').read_bytes())
        with self.assertRaises(ValueError):module.build(b'wrong baseline')

    def test_inflight_guard_is_not_reissued_just_because_guard_query_is_nil(self):
        self.run_lua("""
            local a=Add(1); AtHome(a); local before=#guardOrders
            a.guarded=nil
            for i=1,10 do Maintain(a) end
            assert(#guardOrders==before)
            a.IsIdleState=function() return true end
            Maintain(a); assert(#guardOrders==before+1)
        """)

    def test_loan_is_recalled_when_last_factory_guard_dies(self):
        self.run_lua("""
            local a=Add(1,1); local b=Add(2,9); AtHome(a); AtHome(b)
            Project(100); Scan(); Maintain(a); Kill(b)
            Maintain(a); assert(not Loan(a) and a.guarded==home)
            assert(bonus.CountForFactory(manager,home)==1 and disbands==0)
        """)

    def test_changed_lua_files_parse_with_standard_lua50(self):
        binary=MOD.parent/'.cache/lua-762c7370376dbd13cd8aeb4d8c8da0bb153269c3/lua'
        if not binary.exists(): self.skipTest('requires Lua 5.0; see TRACE1.1-TEST.md')
        for relative in ['lua/CoopBonusFactoryEngineers.lua','lua/AI/LobbyOptions/LobbyOptions.lua','mod_info.lua']:
            script='assert(loadfile('+json.dumps(str(MOD/relative))+'))'
            result=subprocess.run([str(binary),'-e',script],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_no_pathfinding_spatial_scan_or_build_order_api_in_loan_implementation(self):
        source = (MOD / 'lua/CoopBonusFactoryEngineers.lua').read_text()
        loan_source = source[source.index('local function LoanEnabled()'):source.index('-- The constructed unit is separated')]
        for forbidden in ['GetUnitsAroundPoint', 'GetListOfUnits', 'CanPathTo', 'GeneratePath',
                          'IssueBuildMobile', 'BuildStructure', 'table.sort']:
            self.assertNotIn(forbidden, loan_source)


if __name__ == '__main__':
    unittest.main()
