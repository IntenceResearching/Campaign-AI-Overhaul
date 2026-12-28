"""Production non-factory upgrade module + real common bridge on native stubs.

Not a FAF run, native CanBuild proof, mod integration run or multiplayer benchmark.
Arbitrary blueprint names below intentionally exercise metadata, not stock IDs.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
import zipfile

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'


def runtime(live=False):
    lua = LuaRuntime()
    lua.execute('''
        math.mod=math.fmod; table.getn=function(t) return #t end
        now=0; orders={}; logs={}; warnings={}; nativeNotifies=0
        GetGameTimeSeconds=function() return now end
        LOG=function(s) table.insert(logs,s) end
        WARN=function(s) table.insert(warnings,s) end
        ScenarioInfo={Options={CAIOLogLevel=3,CoopStructureAutoUpgrade=2},UnitNames={[3]={}}}
        categories={STRUCTURE=1,FACTORY=2,TECH1=3,TECH2=4,TECH3=5,ALLUNITS=6}
        EntityCategoryContains=function(c,u)
            if c==1 then return not u.mobile end
            if c==2 then return u.factory==true end
            return u.tech and c==u.tech+2
        end
        __blueprints={}; __active_mods={{uid='coop_ai_mod_v21',location='/mods/test'},{uid='campaign_ai_overhaul',location='/mods/test'}}
        brain={BaseManagers={},GetArmyIndex=function() return 3 end}
        manager={AIBrain=brain,BaseName='B',Active=true,EngineerQuantity=2,CurrentEngineerCount=2,
            FunctionalityStates={Engineers=true,BuildEngineers=true},UpgradeTable={},
            GetEngineersBuilding=function() return 0 end}
        brain.BaseManagers.B=manager
        function New(id,source,target,tech)
            local u={EntityId=id,UnitId=source,UnitName='N'..id,BaseName='B',Army=3,
                tech=tech or 1,fraction=1,queued=0,states={},allowed=true,
                Blueprint={General={UpgradesTo=target},CategoriesHash={STRUCTURE=true}}}
            function u:GetFractionComplete() return self.fraction end
            function u:IsUnitState(s) return self.states[s] or false end
            function u:GetNumBuildOrders() return self.queued end
            function u:CanBuild(id) self.canBuildCalls=(self.canBuildCalls or 0)+1; return self.allowed end
            function u:EnableDefaultToggleCaps() end
            function u:StopUpgradeEffects() end
            function u:PlayUnitSound() end
            function u:Destroy() self.Dead=true end
            __blueprints[source]=u.Blueprint
            if target then __blueprints[target]={General={UpgradesFrom=source},CategoriesHash={STRUCTURE=true}} end
            ScenarioInfo.UnitNames[3][u.UnitName]=u
            return u
        end
        IssueUpgrade=function(units,id) table.insert(orders,{unit=units[1],target=id}) end
        Class=function(base) return function(t) return setmetatable(t,{__index=base}) end end
        State=Class; ClassUnit=Class
        StructureUnit={UpgradingState={OnStopBuild=function(old,new,order)
            if new:GetFractionComplete()==1 then nativeNotifies=nativeNotifies+1; old:Destroy() end
        end}}
        WaitTicks=function(n) coroutine.yield(n) end
    ''')
    lua.globals().replacement = lua.execute((MOD / 'lua/CoopUnitReplacement.lua').read_text())
    lua.globals().resolve = lua.execute((MOD / 'lua/CAIOResolve.lua').read_text())
    lua.execute("import=function(p) if p=='/mods/test/lua/CoopUnitReplacement.lua' then return replacement end; assert(p=='/mods/test/lua/CAIOResolve.lua',p); return resolve end")
    if live:
        source=(MOD / 'lua/CoopStructureAutoUpgrade.lua').read_text()
    else:
        with zipfile.ZipFile(ROOT/'downloads/Campaign_AI_Overhaul-structure-upgrades-test.zip') as archive:
            source=archive.read('Coop_AI_Mod/lua/CoopStructureAutoUpgrade.lua').decode()
    lua.globals().upgrades = lua.execute(source)
    lua.execute((MOD / 'hook/lua/sim/units/StructureUnit.lua').read_text())
    lua.execute('''
        function Scan(n) for i=1,(n or 20) do assert(upgrades.Step(manager)<=4) end end
        function Complete(old,id)
            local new=New(old.EntityId+100,id,nil,old.tech+1)
            ScenarioInfo.UnitNames[3][new.UnitName]=nil; new.UnitName=nil; new.BaseName=nil
            old.UnitBeingBuilt=new; old.states.Upgrading=true
            StructureUnit.UpgradingState.OnStopBuild(old,new) -- order deliberately omitted
            return new
        end
    ''')
    return lua


class StructureAutoUpgradeTests(unittest.TestCase):
    def run_lua(self, code):
        lua = runtime()
        lua.execute(code)
        return lua

    def test_arbitrary_mod_canonical_upgrade_without_templates_or_pbm(self):
        self.run_lua('''
            local u=New(1,'mod_mine_alpha','mod_mine_beta'); Scan()
            assert(#orders==1 and orders[1].unit==u and orders[1].target=='mod_mine_beta')
            assert(brain.FindUpgradeBP==nil and brain.PBMAddPlatoon==nil)
            assert(manager.CurrentEngineerCount==2)
        ''')

    def test_runtime_merged_blueprint_target_is_used(self):
        self.run_lua('''
            local u=New(1,'sensor','old_target')
            u.Blueprint.General.UpgradesTo='new_mod_target'
            __blueprints.new_mod_target={General={UpgradesFrom='sensor'},CategoriesHash={STRUCTURE=true}}
            Scan(); assert(orders[1].target=='new_mod_target')
        ''')

    def test_mod_base_metadata_and_above_tech3_are_supported(self):
        self.run_lua('''
            local u=New(1,'mod_t4','mod_t5',4)
            u.Blueprint.General.UpgradesFromBase='mod_base'
            __blueprints.mod_t5.General={UpgradesFromBase='mod_base'}
            Scan(); assert(#orders==1 and orders[1].target=='mod_t5')
        ''')

    def test_ambiguous_or_missing_targets_are_not_guessed(self):
        for target in ['nil', "''", "'none'", "'source'", "{'a','b'}", 'false']:
            with self.subTest(target=target):
                self.run_lua("local u=New(1,'source','dest'); u.Blueprint.General.UpgradesTo="+target+"; Scan(); assert(#orders==0)")

    def test_bad_reverse_missing_bp_nonstructure_and_canbuild_rejected(self):
        for setup in ["__blueprints.dest=nil", "__blueprints.dest.CategoriesHash.STRUCTURE=nil",
                      "__blueprints.dest.General.UpgradesFrom='other'",
                      "__blueprints.dest.General={UpgradesFromBase='none'}; u.Blueprint.General.UpgradesFromBase='none'",
                      "u.allowed=false", "__blueprints.dest.General=nil"]:
            with self.subTest(setup=setup):
                self.run_lua("local u=New(1,'source','dest'); "+setup+"; Scan(); assert(#orders==0)")

    def test_ownership_registration_base_and_factory_filters(self):
        for setup in ["u.Army=4", "u.BaseName='Other'", 'u.Dead=true', 'u.mobile=true',
                      'u.factory=true', "ScenarioInfo.UnitNames[3][u.UnitName]=nil", 'u.SetToUpgrade=true']:
            with self.subTest(setup=setup):
                self.run_lua("local u=New(1,'source','dest'); "+setup+"; Scan(); assert(#orders==0)")

    def test_busy_queue_and_incomplete_not_interrupted(self):
        for setup in ["u.states.Building=true", "u.states.BeingBuilt=true", "u.states.Upgrading=true",
                      "u.states.Enhancing=true", 'u.fraction=0.6', 'u.queued=1', 'u.IsPaused=function() return true end']:
            with self.subTest(setup=setup):
                self.run_lua("local u=New(1,'source','dest'); "+setup+"; Scan(); assert(#orders==0)")

    def test_option_staff_pause_and_zero_quota_gate(self):
        for setup in ['manager.Active=false', 'manager.EngineerQuantity=0', 'manager.CurrentEngineerCount=0',
                      'manager.FunctionalityStates.Engineers=false', 'manager.FunctionalityStates.BuildEngineers=false',
                      'ScenarioInfo.Options.CoopStructureAutoUpgrade=nil',
                      'ScenarioInfo.Options.CoopStructureAutoUpgrade=1',
                      "ScenarioInfo.Options.CoopStructureAutoUpgrade='2'"]:
            with self.subTest(setup=setup):
                self.run_lua("New(1,'source','dest'); "+setup+"; Scan(); assert(#orders==0)")

    def test_independent_of_bonus_and_factory_permissions(self):
        self.run_lua('''
            ScenarioInfo.Options.CoopFactoryEngineerAssist=0
            ScenarioInfo.Options.CoopFactoryAutoUpgrade=1
            New(1,'sensor','bigger_sensor'); Scan(); assert(#orders==1)
        ''')

    def test_explicit_mission_upgrade_names_untouched(self):
        self.run_lua('''
            local u=New(1,'source','dest')
            manager.UpgradeTable={{UnitName=u.UnitName,FinalUnit='source'}}
            New(2,'unreserved','canonical'); Scan()
            assert(#orders==1 and orders[1].unit.EntityId==2)
        ''')

    def test_large_or_malformed_mission_table_fails_closed(self):
        self.run_lua('''
            New(1,'source','dest')
            for i=1,65 do manager.UpgradeTable[i]={UnitName='other'..i} end
            Scan(); assert(#orders==0)
            manager.UpgradeTable={false}; Scan(); assert(#orders==0)
        ''')

    def test_observed_external_upgrade_blocks_this_pass(self):
        self.run_lua('''
            local f=New(1,'factory','factory_next'); f.factory=true; f.states.Upgrading=true
            New(2,'source','dest'); Scan(); assert(#orders==0)
            f.states.Upgrading=false; Scan(); assert(#orders==1 and orders[1].unit.EntityId==2)
        ''')

    def test_lowest_tech_then_entityid_not_table_order(self):
        self.run_lua('''
            New(1,'high','high_next',3); New(4,'low_a','low_next_a',1)
            New(2,'low_b','low_next_b',1); Scan()
            assert(#orders==1 and orders[1].unit.EntityId==2)
        ''')

    def test_real_bridge_retains_name_without_synthetic_kill(self):
        self.run_lua('''
            local u=New(1,'mod_a','mod_b'); Scan()
            local new=Complete(u,'mod_b')
            assert(new.UnitName=='N1' and new.BaseName=='B')
            assert(ScenarioInfo.UnitNames[3].N1==new and u.Dead and nativeNotifies==1)
            assert(new.CoopStructureAutoHistory.mod_a and new.CoopStructureAutoHistory.mod_b)
            StructureUnit.UpgradingState.OnStopBuild(u,new)
            assert(ScenarioInfo.UnitNames[3].N1==new) -- duplicate migration rejected
        ''')

    def test_completion_still_migrates_after_disable_or_base_pause(self):
        self.run_lua('''
            local u=New(1,'mod_a','mod_b'); Scan()
            ScenarioInfo.Options.CoopStructureAutoUpgrade=1; manager.Active=false
            local new=Complete(u,'mod_b'); assert(ScenarioInfo.UnitNames[3].N1==new)
        ''')

    def test_completion_cannot_overwrite_replaced_name_or_wrong_army(self):
        self.run_lua('''
            local u=New(1,'mod_a','mod_b'); Scan()
            local other=New(99,'other','other_next'); ScenarioInfo.UnitNames[3].N1=other
            Complete(u,'mod_b'); assert(ScenarioInfo.UnitNames[3].N1==other)
        ''')
        self.run_lua('''
            local u=New(1,'mod_a','mod_b'); Scan()
            local new=New(100,'mod_b',nil); new.Army=4; u.UnitBeingBuilt=new
            StructureUnit.UpgradingState.OnStopBuild(u,new)
            assert(ScenarioInfo.UnitNames[3].N1==u)
        ''')

    def test_incomplete_replacement_does_not_migrate(self):
        self.run_lua('''
            local u=New(1,'mod_a','mod_b'); Scan()
            local new=New(100,'mod_b',nil); new.fraction=0.5; u.UnitBeingBuilt=new
            StructureUnit.UpgradingState.OnStopBuild(u,new)
            assert(ScenarioInfo.UnitNames[3].N1==u and not u.Dead and nativeNotifies==0)
        ''')

    def test_multitier_mod_chain_and_cycle_prevention(self):
        self.run_lua('''
            local a=New(1,'mod_a','mod_b'); Scan()
            local b=Complete(a,'mod_b'); b.Blueprint.General.UpgradesTo='mod_c'
            __blueprints.mod_c={General={UpgradesFrom='mod_b'},CategoriesHash={STRUCTURE=true}}
            now=31; Scan(); assert(#orders==2 and orders[2].target=='mod_c')
            local c=Complete(b,'mod_c'); c.Blueprint.General.UpgradesTo='mod_a'
            __blueprints.mod_a.General.UpgradesFrom='mod_c'
            now=62; Scan(); assert(#orders==2 and upgrades.Resolve(c)==nil)
        ''')

    def test_no_reissue_while_upgrading_and_bounded_failed_retry(self):
        self.run_lua('''
            local u=New(1,'source','dest'); Scan(); u.states.Upgrading=true
            now=300; Scan(200); assert(#orders==1)
            u.states.Upgrading=false; Scan(); assert(#orders==2) -- cancelled
            now=329; Scan(200); assert(#orders==2)
            now=360; Scan(); assert(#orders==3)
        ''')

    def test_pending_death_or_transfer_never_gets_new_orders(self):
        for change in ['u.Dead=true', 'u.Army=4']:
            with self.subTest(change=change):
                self.run_lua("local u=New(1,'source','dest'); Scan(); "+change+"; now=60; Scan(); assert(#orders==1)")

    def test_budget_and_deleted_registry_cursor_recovery(self):
        self.run_lua('''
            for i=1,40 do local u=New(i,'s'..i,'d'..i); u.allowed=false end
            assert(upgrades.Step(manager)==4)
            local cursor=manager.CoopStructureAutoState.pass.cursor
            ScenarioInfo.UnitNames[3][cursor]=nil
            assert(upgrades.Step(manager)<=4)
            Scan(60); assert(#orders==0 and manager.CoopStructureAutoState.examined<=248)
        ''')

    def test_candidate_revalidated_before_order(self):
        self.run_lua('''
            local u=New(1,'source','dest')
            for i=2,9 do local x=New(i,'s'..i,'d'..i); x.allowed=false end
            upgrades.Step(manager); u.allowed=false; Scan(); assert(#orders==0)
        ''')

    def test_worker_phase_yields_and_stops_on_manager_removal(self):
        self.run_lua('''
            New(1,'source','dest')
            local co=coroutine.create(function() upgrades.Worker(manager) end)
            local ok,n=coroutine.resume(co); assert(ok and n>=1 and n<=10)
            local ok,n=coroutine.resume(co); assert(ok and n==10)
            brain.BaseManagers.B=nil
            assert(coroutine.resume(co)); assert(coroutine.status(co)=='dead')
        ''')

    def test_diagnostics_and_worker_errors_bounded(self):
        self.run_lua('''
            ScenarioInfo.Options.CoopDiagnosticMode=2
            local u=New(1,'source','dest'); Scan()
            assert(#logs==1 and string.find(logs[1],'event=ordered',1,true))
            manager.GetEngineersBuilding=function() error('broken') end
            local co=coroutine.create(function() upgrades.Worker(manager) end)
            for i=1,20 do assert(coroutine.resume(co)) end
            assert(#warnings==4)
        ''')

    def test_initialize_starts_one_manager_owned_worker(self):
        source=(MOD/'hook/lua/AI/OpAI/BaseManager.lua').read_text()
        a=source.index('    Initialize = function(')
        b=source.index('\n    end,',a)+len('\n    end')
        lua=runtime()
        lua.execute('''
            BaseManagerTemplate={Initialize=function() end}
            manager.LoadDefaultBaseTransports=function() end
            starts=0
            manager.ForkThread=function(self,fn) assert(fn==upgrades.Worker); starts=starts+1; return {} end
            import=function(p) assert(p=='/mods/test/lua/CoopStructureAutoUpgrade.lua'); return upgrades end
        ''')
        lua.execute(source[a:b])
        lua.execute("Initialize(manager,brain,'B',{},100,{},false); Initialize(manager,brain,'B',{},100,{},false); assert(starts==1)")

    def test_lobby_default_and_standard_lua50_syntax(self):
        lua=LuaRuntime();lua.execute((MOD/'lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        opts={o.key:o for o in lua.globals().AIOpts.values()}
        self.assertEqual(opts['CoopStructureAutoUpgrade'].default,2)
        binary=ROOT/'.cache/lua-762c7370376dbd13cd8aeb4d8c8da0bb153269c3/lua'
        if not binary.exists():self.skipTest('requires standard Lua 5.0 parser')
        for file in ['lua/CoopStructureAutoUpgrade.lua','lua/AI/LobbyOptions/LobbyOptions.lua','mod_info.lua','hook/lua/AI/OpAI/BaseManager.lua']:
            result=subprocess.run([str(binary),'-e','assert(loadfile('+json.dumps(str(MOD/file))+'))'],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_four_independent_stub_bases_bound_scan_and_order_churn(self):
        # Not a multiplayer benchmark or timing assertion.
        for instance in range(4):
            with self.subTest(instance=instance):
                self.run_lua("""
                    for i=1,40 do New(i,'s'..i,'d'..i) end
                    Scan(200)
                    assert(#orders==1 and manager.CoopStructureAutoState.examined<=800)
                """)

    def test_pinned_blueprint_chains_resolve_through_the_same_metadata_contract(self):
        import re
        fixture=json.loads((ROOT/'campaign-ai-overhaul-audit/tests/fixtures/faf-structure-upgrades.json').read_text())
        blueprints={}
        for item in fixture['files']:
            if item['path'].endswith('_unit.bp'):
                unit=item['path'].split('/')[-2].lower()
                fields={}
                for entry in item['metadata']:
                    match=re.search(r'(Upgrades\w+) = "([^"\n]+)"',entry['source'])
                    self.assertIsNotNone(match)
                    fields[match[1]]=match[2]
                blueprints[unit]=fields
        # Actual pinned stock mex and radar examples, not production ID lists.
        for unit in ['ueb1103','ueb3101']:
            fields=blueprints[unit];target=fields['UpgradesTo']
            lua=runtime()
            lua.globals().source_id=unit;lua.globals().target_id=target
            lua.globals().reverse_id=blueprints[target]['UpgradesFrom']
            lua.execute("local u=New(1,source_id,target_id); __blueprints[target_id].General.UpgradesFrom=reverse_id; assert(upgrades.Resolve(u)==target_id)")

    def test_archive_scope_source_parity_and_reproducibility(self):
        spec=importlib.util.spec_from_file_location('structure_builder',ROOT/'campaign-ai-overhaul-audit/tools/build_structure_upgrade_archive.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        data=module.BASELINE.read_bytes();result,manifest=module.build(data)
        self.assertEqual(result,module.OUTPUT.read_bytes())
        self.assertEqual(manifest,json.loads((ROOT/'campaign-ai-overhaul-audit/evidence/structure-upgrade-archive-manifest.json').read_text()))
        self.assertEqual(len(manifest['changed_entries']),5)
        self.assertEqual(manifest['added_entries'],['Coop_AI_Mod/lua/CoopStructureAutoUpgrade.lua'])
        with zipfile.ZipFile(module.BASELINE) as old,zipfile.ZipFile(module.OUTPUT) as new:
            for name in old.namelist():
                if name not in manifest['changed_entries']:self.assertEqual(old.read(name),new.read(name),name)
            frozen=ROOT/'campaign-ai-overhaul-audit/tests/fixtures/releases/v32/CoopStructureAutoUpgrade.lua'
            self.assertEqual(new.read('Coop_AI_Mod/lua/CoopStructureAutoUpgrade.lua'),frozen.read_bytes())
            # Full current module/manager/thread parity is checked against v33.

            for name,entry in manifest['entries'].items():
                self.assertEqual(hashlib.sha256(new.read(name)).hexdigest(),entry['output'])
        with self.assertRaises(ValueError):module.build(b'wrong baseline')


if __name__=='__main__':
    unittest.main()
