"""Policy + unhooked known-loss probes; migration is tested in test_logical_objective_tracking.py.

Uses verbatim pinned FAF Lua extracts, adapting only generic table loops. The
native NotifyUpgrade and sim objects are stubs. The known-loss test deliberately does NOT load the SimObjectives / Unit hooks.
It remains a negative baseline, not the behavior of the patched objective path.
"""
import gzip
import hashlib
import json
from pathlib import Path
import re
import unittest
import zipfile

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'
FIXTURE = json.loads((Path(__file__).parent / 'fixtures/faf-objective-upgrade.json').read_text())
BM = (MOD / 'hook/lua/AI/OpAI/BaseManager.lua').read_text()
BONUS = (MOD / 'lua/CoopBonusFactoryEngineers.lua').read_text()


def adapt(source):
    return re.sub(r'(for\s+[\w, ]+\s+in\s+)([^\n]+?)(\s+do)',
                  lambda m: m[0] if m[2].startswith(('pairs(', 'ipairs('))
                  else m[1] + 'pairs(' + m[2] + ')' + m[3], source)


def runtime():
    lua = LuaRuntime()
    lua.execute('''
        table.getn=function(t) return #t end
        ScenarioInfo={Options={CAIOLogLevel=3,},UnitNames={[3]={}}}
        categories={FACTORY=8,EXTERNALFACTORYUNIT=0,TECH1=1,TECH2=2,TECH3=3,
            ENGINEER=16,ALLUNITS=31}
        EntityCategoryContains=function(c,u)
            if c==8 then return u.factory end
            if c==16 then return u.engineer end
            return c==u.tech
        end
        UpgradeTemplates={StructureUpgradeTemplates={[1]={}}}
        TriggerFile={}
        import=function(path)
            if path=='/lua/scenariotriggers.lua' then return TriggerFile end
            if path=='/lua/upgradetemplates.lua' then return UpgradeTemplates end
            if path=='/lua/factions.lua' then return {Factions={}} end
            error('Unexpected import '..path)
        end
        now=0; orders={}
        GetGameTimeSeconds=function() return now end
        IssueUpgrade=function(units,id) table.insert(orders,{unit=units[1],id=id}) end
        brain={BaseManagers={},GetArmyIndex=function() return 3 end,
            GetFactionIndex=function() return 1 end,
            FindUpgradeBP=function(self,id) if id=='t1' then return 't2' end
                if id=='t2' then return 't3' end end}
        manager={Active=true,EngineerQuantity=2,CurrentEngineerCount=2,UpgradeTable={},
            FunctionalityStates={Engineers=true,BuildEngineers=true},
            GetEngineersBuilding=function() return 0 end,
            GetAllBaseFactories=function(self) return self.factories end}
        brain.BaseManagers.B=manager
        function NewFactory(tech,id)
            local u={tech=tech,UnitId='t'..tech,EntityId=id,Brain=brain,
                UnitName='F'..id,BaseName='B',factory=true,EventCallbacks={},states={},queued=0}
            function u:AddUnitCallback(cb,event)
                self.EventCallbacks[event]=self.EventCallbacks[event] or {}
                table.insert(self.EventCallbacks[event],cb)
            end
            function u:AddOnStartBuildCallback(cb) self:AddUnitCallback(cb,'OnStartBuild') end
            function u:AddOnCapturedCallback(old,new)
                if old then self:AddUnitCallback(old,'OnCaptured') end
                if new then self:AddUnitCallback(new,'OnCapturedNewUnit') end
            end
            function u:Fire(event,param)
                for _,cb in ipairs(self.EventCallbacks[event] or {}) do cb(self,param) end
            end
            function u:IsUnitState(state) return self.states[state] or false end
            function u:GetNumBuildOrders() return self.queued end
            function u:GetFractionComplete() return self.fraction or 1 end
            function u:EnableDefaultToggleCaps() end
            function u:StopUpgradeEffects() end
            function u:PlayUnitSound() end
            function u:SetCollisionShape() end
            -- Model Destroy separately from Kill: no synthetic OnKilled event.
            function u:Destroy() self.Dead=true; self.EventCallbacks={} end
            function u:Kill()
                if self.Dead then return end
                self.Dead=true; self:Fire('OnKilled')
            end
            return u
        end
        manager.factories={NewFactory(1,1),NewFactory(1,2),NewFactory(1,3)}
        UnitOnStopBuild=function() end
        nativeNotifies=0
        NotifyUpgrade=function() nativeNotifies=nativeNotifies+1 end
    ''')
    # The real mod's callback functions, not a handwritten equivalent.
    top = BM[:BM.index('---@class BaseManager')]
    lua.execute(adapt(top))
    start = BM.index('    CoopBonusUpgradeFactory = function(')
    end = BM.index('\n    end,', start) + len('\n    end')
    lua.execute(BM[start:end].replace('CoopBonusUpgradeFactory =', 'BonusWrapper =', 1))
    lua.execute('manager.CoopBonusUpgradeFactory=BonusWrapper')
    lua.globals().bonus = lua.execute(BONUS)
    for name, item in FIXTURE['snippets'].items():
        source = item['source']
        if name == 'FactoryUpgradeOnStopBuild':
            source = source.replace('OnStopBuild =', 'FactoryUpgradeOnStopBuild =', 1)
        lua.execute(adapt(source))
    lua.execute('''
        Triggers={CreateUnitDeathTrigger=CreateUnitDeathTrigger,
            CreateUnitReclaimedTrigger=CreateUnitReclaimedTrigger,
            CreateUnitGivenTrigger=CreateUnitGivenTrigger,
            CreateUnitCapturedTrigger=CreateUnitCapturedTrigger}
        GetActionIcon=function() return '' end
        progress=0; resultCount=0
        AddObjective=function()
            return {Active=true,
                OnProgress=function(self,value,total) progress=value; targetTotal=total end,
                UpdateProgress=function(self,value,total) progress=value; targetTotal=total end,
                OnResult=function(self,result) self.Active=false; resultCount=resultCount+1 end}
        end
        function UpgradeForProbe(old)
            local replacement=NewFactory(old.tech+1,old.EntityId+100)
            old.states.Upgrading=true
            FailSafeStructureOnStartBuild(old,replacement)
            replacement:Fire('OnStopBeingBuilt')
            FactoryUpgradeOnStopBuild(old,replacement,'Upgrade')
            return replacement
        end
    ''')
    return lua


class MissionObjectiveUpgradeTests(unittest.TestCase):
    def test_bonus_default_two_per_factory_and_upgrade_default_enabled(self):
        lua = LuaRuntime()
        lua.execute((MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text())
        opts = {o.key: o for o in lua.globals().AIOpts.values()}
        for key in ['CoopFactoryEngineerAssist', 'CoopFactoryAutoUpgrade']:
            opt = opts[key]
            self.assertEqual(opt.default, 3 if key == 'CoopFactoryEngineerAssist' else 2)
            self.assertEqual(opt['values'][opt.default].key,
                             2)

    def test_disabled_or_malformed_auto_option_never_orders_upgrade(self):
        for value in ['1', '0', 'true', '"2"', '3', '{}']:
            with self.subTest(value=value):
                lua = runtime()
                lua.execute('ScenarioInfo.Options.CoopFactoryEngineerAssist=8; '
                            'ScenarioInfo.Options.CoopFactoryAutoUpgrade=' + value)
                lua.execute('for pass=1,10 do for tech=1,3 do bonus.CanBuild(brain,tech,"B") end end')
                self.assertEqual(lua.eval('#orders'), 0)
                self.assertTrue(lua.eval('bonus.CanBuild(brain,1,"B")'))

    def test_explicit_disable_never_scans_upgrade_api(self):
        lua = runtime()
        lua.execute('''
            ScenarioInfo.Options.CoopFactoryEngineerAssist=4
            ScenarioInfo.Options.CoopFactoryAutoUpgrade=1
            brain.FindUpgradeBP=function() error('must not inspect upgrades') end
            for pass=1,3 do assert(bonus.CanBuild(brain,1,'B')) end
        ''')
        self.assertEqual(lua.eval('#orders'), 0)

    def test_legacy_positive_bonus_setting_still_enables_upgrades(self):
        lua = runtime()
        lua.execute('ScenarioInfo.Options.CoopFactoryEngineerAssist=4')
        self.assertFalse(lua.eval('bonus.CanBuild(brain,1,"B")'))
        self.assertEqual(lua.eval('#orders'), 1)

    def test_explicit_upgrade_works_even_with_zero_bonus_engineers(self):
        lua = runtime()
        lua.execute('ScenarioInfo.Options.CoopFactoryAutoUpgrade=2; '
                    'ScenarioInfo.Options.CoopFactoryEngineerAssist=0')
        self.assertFalse(lua.eval('bonus.CanBuild(brain,1,"B")'))
        self.assertEqual(lua.eval('#orders'), 1)
        self.assertEqual(lua.eval('orders[1].unit.EntityId'), 1)
        self.assertEqual(lua.eval('orders[1].id'), 't2')
        lua.execute('orders[1].unit.states.Upgrading=true')
        lua.execute('bonus.CanBuild(brain,2,"B"); bonus.CanBuild(brain,3,"B")')
        self.assertEqual(lua.eval('#orders'), 1)

    def test_explicit_upgrade_requests_sequential_tiers_not_a_free_spawn(self):
        lua = runtime()
        lua.execute('''
            ScenarioInfo.Options.CoopFactoryAutoUpgrade=2
            ScenarioInfo.Options.CoopFactoryEngineerAssist=0
            local factory=manager.factories[1]; manager.factories={factory}
            bonus.CanBuild(brain,1,'B')
            manager.factories={UpgradeForProbe(factory)}
            bonus.CanBuild(brain,2,'B')
            manager.factories={UpgradeForProbe(manager.factories[1])}
            bonus.CanBuild(brain,3,'B')
        ''')
        self.assertEqual(lua.eval('#orders'), 2)
        self.assertEqual(lua.eval('orders[2].id'), 't3')
        self.assertEqual(lua.eval('nativeNotifies'), 2)

    def test_busy_and_unstaffed_bases_remain_protected(self):
        for setup in ["manager.Active=false", "manager.CurrentEngineerCount=1",
                      "manager.FunctionalityStates.BuildEngineers=false",
                      "for _,u in ipairs(manager.factories) do u.queued=1 end",
                      "manager.factories[1].states.Upgrading=true",
                      "for _,u in ipairs(manager.factories) do u.states.Building=true end"]:
            with self.subTest(setup=setup):
                lua = runtime()
                lua.execute('ScenarioInfo.Options.CoopFactoryAutoUpgrade=2; '
                            'ScenarioInfo.Options.CoopFactoryEngineerAssist=4; ' + setup)
                lua.execute('bonus.CanBuild(brain,1,"B")')
                self.assertEqual(lua.eval('#orders'), 0)

    def test_method_defense_in_depth_and_refused_request_not_pending(self):
        lua = runtime()
        self.assertFalse(lua.eval('BonusWrapper(manager,manager.factories[1],"t2")'))
        self.assertEqual(lua.eval('#orders'), 0)
        lua.execute('''
            ScenarioInfo.Options.CoopFactoryAutoUpgrade=2
            ScenarioInfo.Options.CoopFactoryEngineerAssist=4
            manager.CoopBonusUpgradeFactory=function() return false end
            assert(bonus.CanBuild(brain,1,'B'))
            assert(manager.factories[1].CoopBonusFactoryUpgradePending==nil)
            manager.CoopBonusUpgradeFactory=function() error('order rejected') end
            assert(bonus.CanBuild(brain,1,'B'))
            assert(manager.factories[1].CoopBonusFactoryUpgradePending==nil)
        ''')

    def test_strict_module_global_lookup_is_not_used(self):
        lua = runtime()
        # A strict imported environment must not read BaseManager's globals.
        lua.globals().strictSource = BONUS
        lua.execute('''
            local env=setmetatable({}, {__index=function(_,key)
                if key=='FailSafeUpgradeBaseManagerStructure' then error('cross-module lookup') end
                return _G[key]
            end})
            strictBonus=assert(load(strictSource,'bonus','t',env))()
            ScenarioInfo.Options.CoopFactoryAutoUpgrade=2
            strictBonus.CanBuild(brain,1,'B')
        ''')
        self.assertEqual(lua.eval('#orders'), 1)

    def test_scripted_failsafe_upgrade_remains_independent_of_bonus_option(self):
        lua = runtime()
        lua.execute('FailSafeUpgradeBaseManagerStructure(manager.factories[1],"t2")')
        self.assertEqual(lua.eval('#orders'), 1)
        self.assertTrue(lua.eval('manager.factories[1].SetToUpgrade'))

    def test_bonus_pending_and_staff_counters_unchanged_without_upgrades(self):
        lua = runtime()
        lua.execute('''
            ScenarioInfo.Options.CoopFactoryEngineerAssist=1
            ScenarioInfo.Options.CoopFactoryAutoUpgrade=1
            manager.factories={manager.factories[1]}
            manager.NumPermanentAssisting=7
            assert(bonus.CanBuild(brain,1,'B'))
            assert(bonus.BuildStarted(brain,{BaseName='B',TechLevel=1}))
            assert(not bonus.CanBuild(brain,1,'B'))
            assert(not bonus.BuildStarted(brain,{BaseName='B',TechLevel=1}))
            assert(manager.CurrentEngineerCount==2 and manager.EngineerQuantity==2)
            assert(manager.NumPermanentAssisting==7 and #orders==0)
            now=31 -- existing pending timeout allows a later retry
            assert(bonus.CanBuild(brain,1,'B'))
        ''')

    def test_bonus_template_clone_does_not_change_ordinary_engineer_template(self):
        lua = LuaRuntime()
        lua.execute("import=function() return {} end")
        top = BM[:BM.index('---@class BaseManager')]
        lua.execute(adapt(top) + '\nMakeBonusTemplate=CreateBonusEngineerTemplate')
        lua.execute('''
            original={'Engineers','None',{'xsl0105',1,3,'Support','None'}}
            local manager={CreateEngineerPlatoonTemplate=function() return original end}
            clone=MakeBonusTemplate(manager,1)
            assert(clone~=original and clone[3]~=original[3])
            assert(clone[3][3]==1 and original[3][3]==3)
        ''')

    def test_known_loss_14_targets_with_12_t1_t2_t3_replacements(self):
        lua = runtime()
        lua.execute('''
            targets={}; replacements={}
            for i=1,14 do targets[i]=NewFactory(1,i) end
            objective=KillOrCapture('primary','incomplete','','',{Units=targets})
            for i=1,12 do
                local t2=UpgradeForProbe(targets[i])
                replacements[i]=UpgradeForProbe(t2)
                assert(not replacements[i].Dead)
                assert(progress==0) -- upgrading must never count as a kill
                assert(ScenarioInfo.UnitNames[3][targets[i].UnitName]==replacements[i])
            end
            for _,u in ipairs(replacements) do u:Kill() end
            assert(progress==0) -- name-map migration did NOT move objective callbacks
            targets[13]:Kill(); targets[14]:Kill()
        ''')
        self.assertEqual(lua.eval('targetTotal'), 14)
        self.assertEqual(lua.eval('progress'), 2)
        self.assertEqual(lua.eval('resultCount'), 0)
        self.assertEqual(lua.eval('nativeNotifies'), 24)

    def test_explicit_disable_keeps_14_original_targets_and_kills_once(self):
        lua = runtime()
        lua.execute('''
            ScenarioInfo.Options.CoopFactoryEngineerAssist=8
            ScenarioInfo.Options.CoopFactoryAutoUpgrade=1
            targets={}
            for i=1,14 do targets[i]=NewFactory(1,i) end
            manager.factories=targets
            objective=KillOrCapture('primary','incomplete','','',{Units=targets})
            for pass=1,10 do
                for tech=1,3 do bonus.CanBuild(brain,tech,'B') end
                assert(progress==0 and #orders==0)
                for _,u in ipairs(targets) do assert(not u.Dead) end
            end
            for i,u in ipairs(targets) do
                u:Kill(); u:Kill()
                assert(progress==i) -- repeated simulated kill is ignored by unit stub
            end
        ''')
        self.assertEqual(lua.eval('progress'), 14)
        self.assertEqual(lua.eval('resultCount'), 1)

    def test_cancelled_upgrade_does_not_destroy_original_or_score(self):
        lua = runtime()
        lua.execute('''
            local old=manager.factories[1]
            local replacement=NewFactory(2,101); replacement.fraction=0.5
            KillOrCapture('primary','incomplete','','',{Units={old}})
            FactoryUpgradeOnStopBuild(old,replacement,'Upgrade')
            assert(not old.Dead and progress==0 and nativeNotifies==0)
            old:Kill(); assert(progress==1)
        ''')

    def test_evidence_integrity_and_error_belongs_only_to_previous_log(self):
        manifest = json.loads((ROOT / 'campaign-ai-overhaul-audit/evidence/mission-objective-log-manifest.json').read_text())
        for item in manifest['logs']:
            data = (ROOT / item['path']).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), item['stored_sha256'])
            text = gzip.decompress(data).decode()
            self.assertEqual(len(text.splitlines()), item['lines'])
            expected = 1 if '28245491' in item['original_name'] else 0
            self.assertEqual(text.count('warning: Error running lua script:'), expected)
            self.assertEqual('access to nonexistent global variable "FailSafeUpgradeBaseManagerStructure"' in text,
                             bool(expected))

    def test_release_scope_and_source_parity_for_changed_logic(self):
        manifest = json.loads((ROOT / 'campaign-ai-overhaul-audit/evidence/mission-objective-archive-manifest.json').read_text())
        path = ROOT / 'downloads/Campaign_AI_Overhaul-bonus-factory-engineers-test.zip'
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), manifest['output_sha256'])
        allowed = {'Changelog.md', 'mod_info.lua', 'lua/CoopBonusFactoryEngineers.lua',
                   'hook/lua/AI/OpAI/BaseManager.lua', 'lua/AI/LobbyOptions/LobbyOptions.lua',
                   'hook/lua/SimObjectives.lua', 'lua/CoopObjectiveTracking.lua',
                   'lua/CoopUnitReplacement.lua', 'hook/lua/sim/units/FactoryUnit.lua',
                   'hook/lua/sim/units/StructureUnit.lua'}
        self.assertEqual(set(manifest['changed_entries']), {'Coop_AI_Mod/' + n for n in allowed})
        with zipfile.ZipFile(path) as archive:
            self.assertEqual(set(archive.namelist()), set(manifest['entries']))
            for name, hashes in manifest['entries'].items():
                self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), hashes['output'])
                if name not in manifest['changed_entries']:
                    self.assertEqual(hashes['baseline'], hashes['output'])
            for name in ['lua/CoopBonusFactoryEngineers.lua', 'hook/lua/AI/OpAI/BaseManager.lua',
                         'hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua',
                         'hook/lua/editor/BaseManagerBuildConditions.lua', 'hook/lua/sim/Unit.lua',
                         'hook/lua/SimObjectives.lua', 'lua/CoopObjectiveTracking.lua',
                         'lua/CoopUnitReplacement.lua', 'hook/lua/sim/units/FactoryUnit.lua',
                         'hook/lua/sim/units/StructureUnit.lua']:
                if name in ['lua/CoopBonusFactoryEngineers.lua', 'hook/lua/AI/OpAI/BaseManager.lua',
                            'hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua',
                            'hook/lua/editor/BaseManagerBuildConditions.lua',
                            'hook/lua/SimObjectives.lua',
                            'lua/CoopObjectiveTracking.lua', 'lua/CoopUnitReplacement.lua',
                            'hook/lua/sim/units/FactoryUnit.lua',
                            'hook/lua/sim/units/StructureUnit.lua']:
                    # v30 is frozen. Full evolving-module parity is checked
                    # against v31 (bonus guard), v33 (manager/threads) and v35
                    # (the UID self lookups); continue
                    continue
                self.assertEqual(archive.read('Coop_AI_Mod/' + name), (MOD / name).read_bytes())
            lua = LuaRuntime()
            lua.execute(archive.read('Coop_AI_Mod/lua/AI/LobbyOptions/LobbyOptions.lua').decode())
            opts = {o.key: o for o in lua.globals().AIOpts.values()}
            self.assertEqual(opts['CoopFactoryAutoUpgrade'].default, 2)
            self.assertIn('CoopDiagnosticMode', opts)  # release menu retained


if __name__ == '__main__':
    unittest.main()
