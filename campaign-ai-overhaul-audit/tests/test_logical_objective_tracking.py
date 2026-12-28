"""Real pinned FAF objective counters/UI methods + production hooks on sim stubs.

Only generic table iteration and one `continue` guard are adapted for Lupa.
Native NotifyUpgrade, LuaPlus object persistence, rendering and engine callback
ordering are NOT emulated. The fixture includes stock factory/structure upgrade
state methods; tests call these rather than the objective adapter directly for success cases.
"""
import json
from pathlib import Path
import re
import unittest

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'
FIXTURE = json.loads((Path(__file__).parent / 'fixtures/faf-logical-targets.json').read_text())


def adapt(source):
    source = source.replace('if unit.Dead then continue end\n\n            self:AddUnitTarget(unit, markUnits, flashVisible, alwaysVisible)',
                            'if not unit.Dead then self:AddUnitTarget(unit, markUnits, flashVisible, alwaysVisible) end')
    return re.sub(r'(for\s+[\w, ]+\s+in\s+)([^\n]+?)(\s+do)',
                  lambda m: m[0] if m[2].startswith(('pairs(', 'ipairs('))
                  else m[1] + 'pairs(' + m[2] + ')' + m[3], source)


def runtime(hooked=True, folder='custom_coop_folder', state_bridges=True):
    lua = LuaRuntime()
    lua.execute('''
        table.getn=function(t) return #t end
        table.empty=function(t) return next(t)==nil end
        table.removeByValue=function(t,v) for i=#t,1,-1 do if t[i]==v then table.remove(t,i) end end end
        logs={}; warnings={}; updates={}; threads={}; now=0; objNum=0; SavedList={}
        LOG=function(s) table.insert(logs,s) end
        WARN=function(s) table.insert(warnings,s) end
        GetGameTimeSeconds=function() return now end
        Sync={ObjectivesTable={}}
        ScenarioInfo={Options={CAIOLogLevel=3,CoopFactoryAutoUpgrade=2},UnitNames={[3]={}}}
        categories={STRUCTURE=1,AIR=2,MOBILE=4}; mobileAirCategories=8
        EntityCategoryContains=function(cat,u)
            if cat==categories.STRUCTURE then return not u.mobile end
            if cat==categories.MOBILE then return u.mobile end
            return false
        end
        getPlayerArmy=function() return 1 end
        GetActionIcon=function() return 'icon' end
        UpdateObjective=function(title,field,data,tag)
            table.insert(updates,{field=field,data=data,tag=tag})
        end
        function NewResource(spec)
            return {spec=spec,dead=false,Destroy=function(self) self.dead=true end,
                BeenDestroyed=function(self) return self.dead end,AttachBoneTo=function() end}
        end
        ObjectiveArrow=NewResource; VizMarker=NewResource
        function ForkThread(fn,...)
            local t={co=coroutine.create(fn),dead=false}
            function t:Destroy() self.dead=true end
            table.insert(threads,t)
            assert(coroutine.resume(t.co,...))
            return t
        end
        WaitTicks=function() coroutine.yield() end
        KillThread=function(t) t:Destroy() end
        function Pump()
            for _,t in ipairs(threads) do
                if not t.dead and coroutine.status(t.co)~='dead' then assert(coroutine.resume(t.co)) end
            end
        end
        ClassSimple=function(proto)
            return setmetatable(proto,{__call=function(class,...)
                local o=setmetatable({},{__index=class}); o:__init(...); return o
            end})
        end
        Class=function(base)
            return function(methods) return setmetatable(methods,{__index=base}) end
        end
        State=Class; ClassUnit=Class
        function NewUnit(id,tech,army)
            local u={EntityId=id,UnitId='t'..tech,tech=tech,Army=army or 3,EventCallbacks={},
                Brain={},Trash={items={},Add=function(self,x) table.insert(self.items,x) end},
                fraction=1,states={},known=true,detected={}}
            function u:AddUnitCallback(cb,event)
                self.EventCallbacks[event]=self.EventCallbacks[event] or {}
                table.insert(self.EventCallbacks[event],cb)
            end
            function u:AddOnCapturedCallback(old,new)
                if old then self:AddUnitCallback(old,'OnCaptured') end
                if new then self:AddUnitCallback(new,'OnCapturedNewUnit') end
            end
            function u:RemoveCallback(fn)
                for _,callbacks in pairs(self.EventCallbacks) do
                    for key,cb in pairs(callbacks) do if cb==fn then callbacks[key]=nil end end
                end
            end
            function u:Fire(event,param)
                local callbacks={}
                for _,cb in pairs(self.EventCallbacks[event] or {}) do table.insert(callbacks,cb) end
                for _,cb in ipairs(callbacks) do cb(self,param) end
            end
            function u:Kill()
                if self.Dead then return end
                self.Dead=true; self:Fire('OnKilled')
            end
            function u:Destroy()
                self.Dead=true; self.destroyed=true; self.EventCallbacks={}
                for _,r in ipairs(self.Trash.items) do r:Destroy() end
                for _,cb in ipairs(self.blip.destroyHooks) do cb() end
            end
            function u:BeenDestroyed() return self.destroyed or false end
            function u:GetFractionComplete() return self.fraction end
            function u:IsUnitState(state) return self.states[state] or false end
            function u:AddDetectedByHook(cb) table.insert(self.detected,cb) end
            function u:GetBlip() if self.known then return self.blip end end
            function u:GetPosition() return {self.EntityId,0,0} end
            function u:GetBlueprint() return {BlueprintId=self.UnitId} end
            function u:SetStrategicUnderlay(value) self.underlay=value end
            function u:EnableDefaultToggleCaps() end
            function u:StopUpgradeEffects() end
            function u:PlayUnitSound() end
            function u:SetCollisionShape() end
            function u:StartRotators(new) self.rotatorsStarted=true end
            u.blip={destroyHooks={},BeenDestroyed=function() return u.destroyed or false end,
                IsSeenEver=function() return true end,GetPosition=function() return u:GetPosition() end,
                GetBlueprint=function() return u:GetBlueprint() end,
                AddDestroyHook=function(self,cb) table.insert(self.destroyHooks,cb) end}
            return u
        end
        Unit={OnStopBuild=function(self,built,order) self.stockStopCalled=true end,
            OnCreate=function(self) self.stockCreated=true end}
        cheatCalls=0
        nativeNotifies=0
        NotifyUpgrade=function(old,new)
            nativeNotifies=nativeNotifies+1
            -- Test-visible boundary: target replacement must already be done.
            if assertMigrated then assertMigrated(old,new) end
        end
        function Complete(old,new,kind,order)
            old.UnitBeingBuilt=new; old.states.Upgrading=true
            if kind=='structure' then StructureUpgradeOnStopBuild(old,new,order or 'Upgrade')
            else FactoryUpgradeOnStopBuild(old,new,order or 'Upgrade') end
        end
        function TransferOwnership(old,new,capture)
            if capture then
                old:Fire('OnCaptured',new)
                local callbacks={}
                for _,cb in pairs(old.EventCallbacks.OnCapturedNewUnit or {}) do table.insert(callbacks,cb) end
                old:Destroy()
                for _,cb in ipairs(callbacks) do cb(new,{Army=new.Army}) end
            else
                old:Fire('OnGiven',new)
                old:Destroy()
            end
        end
    ''')
    # Actual upstream class, constructors, progress/result and trigger methods.
    snippets = FIXTURE['snippets']
    order = ['CreateUnitDeathTrigger', 'CreateUnitCapturedTrigger', 'CreateUnitGivenTrigger',
             'CreateUnitReclaimedTrigger', 'CreateTriggers', 'BasicUnitTarget', 'OnUnitGivenBase',
             'ObjectiveCore', 'AddObjective', 'Kill', 'KillOrCapture',
             'FactoryUpgradeOnStopBuild', 'StructureUpgradeOnStopBuild']
    for name in order:
        lua.execute(adapt(snippets[name]))
    lua.execute('''
        Triggers={CreateUnitDeathTrigger=CreateUnitDeathTrigger,
            CreateUnitCapturedTrigger=CreateUnitCapturedTrigger,
            CreateUnitGivenTrigger=CreateUnitGivenTrigger,
            CreateUnitReclaimedTrigger=CreateUnitReclaimedTrigger}
        function MakeObjective(kind,target)
            local objective=_G[kind]('primary','incomplete','Test','Test',target)
            objective.progress=0; objective.results=0
            objective:AddProgressCallback(function(n) objective.progress=n end)
            objective:AddResultCallback(function() objective.results=objective.results+1 end)
            -- Initial AddTarget runs before stock __init sets Active; model the
            -- later engine intel event, rather than pretending it ran already.
            for _,u in pairs(target.Units) do
                for _,cb in ipairs(u.detected) do cb(u,1) end
            end
            return objective
        end
    ''')
    lua.execute('StockFactoryUpgradeStop=FactoryUpgradeOnStopBuild; StockStructureUpgradeStop=StructureUpgradeOnStopBuild')
    if hooked:
        registry = lua.execute((MOD / 'lua/CoopUnitReplacement.lua').read_text())
        lua.globals().replacementModule = registry
        tracking = lua.execute((MOD / 'lua/CoopObjectiveTracking.lua').read_text())
        lua.globals().trackingModule = tracking
        lua.globals().modLocation = '/mods/' + folder
        lua.execute('''
            __active_mods={{uid='coop_ai_mod_v21',location=modLocation},{uid='campaign_ai_overhaul',location=modLocation}}
            import=function(path)
                if path==modLocation..'/lua/CoopObjectiveTracking.lua' then return trackingModule end
                if path==modLocation..'/lua/CoopUnitReplacement.lua' then return replacementModule end
                if path=='/lua/ai/aiutilities.lua' then
                    return {ApplyCampaignCheatBuffs=function() cheatCalls=cheatCalls+1 end}
                end
                error('Unexpected import '..path)
            end
        ''')
        lua.execute((MOD / 'hook/lua/SimObjectives.lua').read_text())
        lua.execute((MOD / 'hook/lua/sim/Unit.lua').read_text())
        if state_bridges:
            lua.execute('FactoryUnit={UpgradingState={OnStopBuild=FactoryUpgradeOnStopBuild}}; '
                        'StructureUnit={UpgradingState={OnStopBuild=StructureUpgradeOnStopBuild}}')
            for cls in ['FactoryUnit', 'StructureUnit']:
                lua.execute((MOD / f'hook/lua/sim/units/{cls}.lua').read_text())
            lua.execute('FactoryUpgradeOnStopBuild=FactoryUnit.UpgradingState.OnStopBuild; '
                        'StructureUpgradeOnStopBuild=StructureUnit.UpgradingState.OnStopBuild')
        else:
            lua.execute(FIXTURE['legacy_v29_unit_hook'])
    lua.execute('UnitOnStopBuild=Unit.OnStopBuild; '
                'LandFactoryUnitUpgradingStateOnStopBuild=FactoryUpgradeOnStopBuild; '
                'AirFactoryUnitUpgradingStateOnStopBuild=FactoryUpgradeOnStopBuild; '
                'SeaFactoryUnitUpgradingStateOnStopBuild=FactoryUpgradeOnStopBuild')
    for delegate in FIXTURE['faction_upgrade_delegates'].values():
        lua.execute(delegate['source'])
    return lua


class LogicalObjectiveTrackingTests(unittest.TestCase):
    def test_14_targets_t1_t2_t3_upgrade_zero_kill_once(self):
        for kind in ['Kill', 'KillOrCapture']:
            with self.subTest(kind=kind):
                lua = runtime()
                lua.globals().kind = kind
                lua.execute('''
                    units={}; for i=1,14 do units[i]=NewUnit(i,1) end
                    target={Units=units,MarkUnits=true,FlashVisible=true,AlwaysVisible=true}
                    objective=MakeObjective(kind,target); Pump()
                    originalCount=#target.Units
                    assertMigrated=function(old,new)
                        assert(objective.progress==0 and not old.destroyed)
                        assert(target.Units[old.EntityId % 1000]==new)
                    end
                    for tier=2,3 do
                        local previous={}; for i,u in ipairs(target.Units) do previous[i]=u end
                        for i,old in ipairs(previous) do
                            local replacement=NewUnit(i+(tier-1)*1000,tier)
                            local stale=old.EventCallbacks.OnKilled
                            Complete(old,replacement,i%2==0 and 'structure' or 'factory')
                            assert(old.stockStopCalled and old.destroyed)
                            assert(not replacement.Dead and target.Units[i]==replacement)
                            for _,cb in pairs(stale) do cb(old); cb(replacement) end
                            assert(objective.progress==0)
                            assert(objective.NextTargetTag==14 and #objective.UnitMarkers==14)
                            assert(objective.CoopUpgradeVisualUnits[replacement].tag==i)
                        end
                        Pump()
                    end
                    assert(#target.Units==originalCount and nativeNotifies==28)
                    for i,u in ipairs(target.Units) do
                        u:Kill(); u:Fire('OnKilled'); u:Fire('OnReclaimed')
                        assert(objective.progress==i)
                    end
                    assert(objective.Complete and objective.results==1)
                ''')

    def test_unhooked_api_reproduces_original_loss(self):
        lua = runtime(hooked=False)
        lua.execute('''
            local old=NewUnit(1,1); local other=NewUnit(2,1)
            local target={Units={old,other}}
            local objective=MakeObjective('KillOrCapture',target)
            local new=NewUnit(1001,2); Complete(old,new)
            assert(target.Units[1]==old and objective.progress==0)
            new:Kill(); assert(objective.progress==0)
            other:Kill(); assert(objective.progress==1 and objective.Active)
        ''')

    def test_unrelated_production_and_wrong_army_are_not_targets(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local target={Units={old,NewUnit(2,1)}}
            local objective=MakeObjective('KillOrCapture',target)
            local produced=NewUnit(4,1)
            old.UnitBeingBuilt=produced; old.states.Upgrading=false
            Unit.OnStopBuild(old,produced,'MobileBuild')
            produced:Kill(); assert(objective.progress==0 and target.Units[1]==old)
            local alien=NewUnit(5,2,4)
            old.UnitBeingBuilt=alien; old.states.Upgrading=true
            Unit.OnStopBuild(old,alien,'Upgrade')
            alien:Kill(); assert(objective.progress==0 and target.Units[1]==old)
            local external=NewUnit(6,1)
            external:Kill(); assert(objective.progress==0)
            old:Kill(); assert(objective.progress==1)
        ''')

    def test_cancellation_partial_or_dead_builder_does_not_migrate(self):
        for setup in ['new.fraction=0.7', 'new.Dead=true', 'old.Dead=true']:
            with self.subTest(setup=setup):
                lua = runtime()
                lua.execute('''
                    old=NewUnit(1,1); new=NewUnit(1001,2)
                    target={Units={old,NewUnit(2,1)}}
                    objective=MakeObjective('Kill',target)
                    old.UnitBeingBuilt=new; old.states.Upgrading=true
                ''' + setup + '''
                    Unit.OnStopBuild(old,new,'Upgrade')
                    assert(target.Units[1]==old and objective.progress==0)
                ''')

    def test_interrupted_upgrade_old_dies_partial_replacement_does_not_score(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2); new.fraction=0.3
            local objective=MakeObjective('KillOrCapture',{Units={old,NewUnit(2,1)}})
            old.UnitBeingBuilt=new; old.states.Upgrading=true
            old:Kill(); assert(objective.progress==1)
            new:Kill(); assert(objective.progress==1)
            old:Fire('OnReclaimed'); assert(objective.progress==1)
        ''')

    def test_capture_after_upgrade_is_terminal_once_even_with_stale_events(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local target={Units={old,NewUnit(2,1)}}
            local objective=MakeObjective('KillOrCapture',target)
            Complete(old,new)
            local captured=NewUnit(2001,2,1)
            local callbacks=new.EventCallbacks.OnCapturedNewUnit
            TransferOwnership(new,captured,true)
            assert(objective.progress==1)
            for _,cb in pairs(callbacks) do cb(captured) end
            captured:Kill(); new:Fire('OnKilled'); assert(objective.progress==1)
        ''')

    def test_reclaim_after_multiple_upgrades_counts_once(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local middle=NewUnit(1001,2); local new=NewUnit(2001,3)
            local objective=MakeObjective('KillOrCapture',{Units={old,NewUnit(2,1)}})
            Complete(old,middle); Complete(middle,new)
            new:Fire('OnReclaimed'); new:Fire('OnReclaimed'); new:Kill()
            assert(objective.progress==1 and objective.Active)
        ''')

    def test_given_before_or_after_upgrade_preserves_logical_slot(self):
        for kind in ['Kill', 'KillOrCapture']:
            with self.subTest(kind=kind):
                lua = runtime()
                lua.globals().kind = kind
                lua.execute('''
                    local old=NewUnit(1,1); local other=NewUnit(2,1)
                    local target={Units={old,other}}; local objective=MakeObjective(kind,target)
                    local given=NewUnit(101,1,4)
                    TransferOwnership(old,given,false)
                    assert(objective.progress==0 and target.Units[2]==given)
                    local upgraded=NewUnit(1101,2,4); Complete(given,upgraded)
                    local givenAgain=NewUnit(2101,2,1)
                    TransferOwnership(upgraded,givenAgain,false)
                    givenAgain:Kill(); givenAgain:Fire('OnKilled')
                    assert(objective.progress==1 and #target.Units==2)
                    other:Kill(); assert(objective.progress==2 and objective.results==1)
                ''')

    def test_two_objectives_on_one_structure_have_independent_slots(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local first=MakeObjective('Kill',{Units={old,NewUnit(2,1)}})
            local second=MakeObjective('KillOrCapture',{Units={old,NewUnit(3,1)}})
            Complete(old,new)
            new:Kill(); new:Fire('OnReclaimed')
            assert(first.progress==1 and second.progress==1)
        ''')

    def test_closed_or_explicitly_removed_objective_target_is_not_rebound(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local target={Units={old,NewUnit(2,1)}}
            local objective=MakeObjective('KillOrCapture',target)
            table.removeByValue(target.Units,old)
            Complete(old,new); new:Kill()
            assert(objective.progress==0 and #target.Units==1)
            objective:ManualResult(false)
            local another=NewUnit(3,1)
            Unit.OnStopBuild(another,NewUnit(4,2),'Upgrade')
            assert(not objective.Complete and objective.results==1)
        ''')

    def test_stale_blip_destroy_does_not_clear_replacement_ui_tag(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local objective=MakeObjective('KillOrCapture',{Units={old,NewUnit(2,1)}})
            Pump()
            local oldBlipCallback=old.blip.destroyHooks[1]
            local tag=objective.CoopUpgradeVisualUnits[old].tag
            Complete(old,new); Pump()
            local before=#updates
            oldBlipCallback()
            assert(#updates==before)
            assert(objective.NextTargetTag==2 and objective.CoopUpgradeVisualUnits[new].tag==tag)
            assert(#objective.IconOverrides==2 and #objective.UnitMarkers==2)
            assert(old.underlay=='' and new.underlay=='icon_objective_primary')
        ''')

    def test_partial_percentage_required_still_uses_stock_denominator(self):
        lua = runtime()
        lua.execute('''
            local units={}; for i=1,4 do units[i]=NewUnit(i,1) end
            local objective=MakeObjective('KillOrCapture',{Units=units,PercentRequired=50,MarkUnits=false})
            local new=NewUnit(1001,2); Complete(units[1],new)
            assert(objective.progress==0 and objective.Active)
            new:Kill(); units[2]:Kill()
            assert(objective.progress==2 and objective.Complete and objective.results==1)
        ''')

    def test_unrelated_callbacks_are_not_copied_or_removed(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local calls=0; old:AddUnitCallback(function() calls=calls+1 end,'OnKilled')
            local objective=MakeObjective('Kill',{Units={old,NewUnit(2,1)}})
            Complete(old,new); new:Kill()
            assert(calls==0 and objective.progress==1)
        ''')

    def test_campaign_oncreate_hook_and_active_folder_import_are_preserved(self):
        for folder in ['coop_ai_mod2', 'arbitrary_folder']:
            lua = runtime(folder=folder)
            lua.execute('''
                local unit=NewUnit(1,1); unit.Brain.CampaignCheatEnabled=true
                Unit.OnCreate(unit)
                assert(unit.stockCreated and cheatCalls==1)
            ''')

    def test_two_objectives_sharing_one_units_array_both_follow_replacement(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local shared={Units={old,NewUnit(2,1)}}
            local first=MakeObjective('Kill',shared)
            local second=MakeObjective('KillOrCapture',shared)
            Complete(old,new); new:Kill()
            assert(shared.Units[1]==new and first.progress==1 and second.progress==1)
        ''')

    def test_tracking_error_is_reported_without_stranding_engine_upgrade(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            MakeObjective('Kill',{Units={old,NewUnit(2,1)}})
            replacementModule.NotifyUpgradeComplete=function() error('incompatible mod object') end
            Complete(old,new)
            assert(old.stockStopCalled and old.destroyed and #warnings==1)
            assert(string.find(warnings[1],'event=error',1,true))
        ''')

    def test_named_lookup_follows_same_logical_target_without_clobbering_newer_entries(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            old.UnitName='TargetFactory'; old.BaseName='B'
            ScenarioInfo.UnitNames[3].TargetFactory=old
            local objective=MakeObjective('Kill',{Units={old,NewUnit(2,1)}})
            Complete(old,new)
            assert(new.UnitName=='TargetFactory' and new.BaseName=='B')
            assert(ScenarioInfo.UnitNames[3].TargetFactory==new and objective.progress==0)
            local latest=NewUnit(2001,3); local other=NewUnit(8,1)
            ScenarioInfo.UnitNames[3].TargetFactory=other
            Complete(new,latest)
            assert(ScenarioInfo.UnitNames[3].TargetFactory==other)
            latest:Kill(); assert(objective.progress==1)
        ''')

    def test_unknown_objective_shape_is_not_silently_rewritten(self):
        lua = runtime()
        lua.execute('''
            local fake={Active=true}
            trackingModule.Attach(fake,{Units={NewUnit(1,1)}},'Kill')
            assert(fake.CoopLogicalTargets==nil and #warnings==1)
        ''')

    def test_engine_flag_can_already_be_clear_at_completion(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local target={Units={old,NewUnit(2,1)}}
            local objective=MakeObjective('Kill',target)
            old.UnitBeingBuilt=new; old.states.Upgrading=false
            -- Invoke the actual upgrade-state method with its native Upgrade order.
            FactoryUpgradeOnStopBuild(old,new,'Upgrade')
            assert(target.Units[1]==new and objective.progress==0)
            new:Kill(); assert(objective.progress==1)
        ''')

    def test_duplicate_completion_and_native_style_callback_append_are_harmless(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local target={Units={old,NewUnit(2,1)}}
            local objective=MakeObjective('KillOrCapture',target)
            local stale=old.EventCallbacks.OnKilled
            old.UnitBeingBuilt=new
            FactoryUpgradeOnStopBuild(old,new); FactoryUpgradeOnStopBuild(old,new)
            for _,cb in pairs(stale) do new:AddUnitCallback(cb,'OnKilled') end
            new:Kill(); new:Fire('OnKilled')
            assert(objective.progress==1 and objective.NextTargetTag==2)
        ''')

    def test_unseen_target_preserves_markunits_false_and_no_free_vision(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            old.known=false; new.known=false
            local objective=MakeObjective('KillOrCapture',{Units={old,NewUnit(2,1)},MarkUnits=false})
            Complete(old,new)
            assert(#objective.UnitMarkers==0 and #new.Trash.items==0)
            assert(new.underlay==nil and objective.progress==0)
        ''')

    def test_own_army_target_focus_notify_and_result_cleanup(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1,1); local new=NewUnit(1001,2,1)
            local objective=MakeObjective('Kill',{Units={old,NewUnit(2,1,1)}})
            Complete(old,new); new:Kill()
            assert(objective.progress==1 and objective.Active)
        ''')

    def test_same_target_duplicate_list_warns_and_leaves_stock_callbacks(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1)
            local objective=MakeObjective('KillOrCapture',{Units={old,old}})
            assert(objective.CoopLogicalTargets==nil and #warnings==1)
        ''')

    def test_real_progress_evidence_not_just_terminal_callback_evidence(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local objective=MakeObjective('Kill',{Units={old,NewUnit(2,1)}})
            Complete(old,new); new:Kill()
            local text=table.concat(logs,'\\n')
            assert(string.find(text,'event=upgraded',1,true))
            assert(string.find(text,'event=progress:1/2',1,true))
            assert(not string.find(text,'event=progress:2/2',1,true))
        ''')

    def test_v29_reproduced_missing_order_through_real_faf_delegate(self):
        lua = runtime(state_bridges=False)
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local target={Units={old,NewUnit(2,1)}}
            local objective=MakeObjective('KillOrCapture',target)
            old.UnitBeingBuilt=new
            SLandFactoryUnitUpgradeStop(old,new,'Upgrade')
            assert(old.destroyed and target.Units[1]==old)
            new:Kill(); assert(objective.progress==0)
        ''')

    def test_real_faf_delegates_omit_order_and_common_state_still_migrates(self):
        for cls in ['SLandFactoryUnit', 'SAirFactoryUnit', 'SSeaFactoryUnit']:
            with self.subTest(delegate=cls):
                lua = runtime()
                lua.globals().stop = lua.globals()[cls + 'UpgradeStop']
                lua.execute('''
                    local old=NewUnit(1,1); local new=NewUnit(1001,2)
                    local target={Units={old,NewUnit(2,1)}}
                    local objective=MakeObjective('KillOrCapture',target)
                    old.UnitBeingBuilt=new
                    stop(old,new,'Upgrade')
                    assert(old.destroyed and target.Units[1]==new and objective.progress==0)
                    assert(old.rotatorsStarted)
                    new:Kill(); assert(objective.progress==1)
                    local text=table.concat(logs,'\\n')
                    assert(string.find(text,'order=nil result=notified',1,true))
                ''')

    def test_common_states_accept_absent_order_for_arbitrary_units(self):
        for cls in ['FactoryUnit', 'StructureUnit']:
            with self.subTest(base=cls):
                lua = runtime()
                lua.globals().stop = lua.globals()[cls].UpgradingState.OnStopBuild
                lua.execute('''
                    local old=NewUnit(983,1,7); local new=NewUnit(2847,2,7)
                    old.UnitId='unrelated_mod_structure'; new.UnitId='arbitrary_replacement'
                    local target={Units={old,NewUnit(2,1)}}
                    local objective=MakeObjective('Kill',target)
                    old.UnitBeingBuilt=new
                    stop(old,new)
                    assert(target.Units[1]==new and objective.progress==0)
                    new:Kill(); assert(objective.progress==1)
                ''')

    def test_registry_other_adapter_and_failure_isolation_without_mission_criteria(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1); local new=NewUnit(1001,2)
            local received=0; local failed={}; local good={}
            replacementModule.Register(old,failed,function() error('adapter failure') end)
            local observer=replacementModule.Register(old,good,function(a,b)
                assert(a==old and b==new); received=received+1
            end)
            assert(observer==replacementModule.Register(old,good,function() error('duplicate') end))
            local target={Units={old,NewUnit(2,1)}}
            local objective=MakeObjective('Kill',target)
            Complete(old,new)
            assert(received==1 and #warnings==1 and target.Units[1]==new)
            assert(string.find(warnings[1],'observer_error',1,true))
            replacementModule.NotifyUpgradeComplete(old,new,'duplicate',nil)
            assert(received==1)
            new:Kill(); assert(objective.progress==1)
        ''')

    def test_registry_reentry_multitier_and_inactive_observers(self):
        lua = runtime()
        lua.execute("""
            local old=NewUnit(1,1); local new=NewUnit(1001,2); local last=NewUnit(2001,3)
            local calls=0; local second=0; local inactive=0; local checks=0
            old.UnitBeingBuilt=new
            local observer=replacementModule.Register(old,{},function(a,b)
                calls=calls+1
                replacementModule.NotifyUpgradeComplete(a,b,'reentry-callback')
            end,function(current)
                checks=checks+1
                if current==old then replacementModule.NotifyUpgradeComplete(old,new,'reentry-active') end
                return true
            end)
            replacementModule.Register(old,{},function() second=second+1 end)
            replacementModule.Register(old,{},function() inactive=inactive+1 end,function() return false end)
            replacementModule.Register(old,{},function() error('should not run') end,
                function() error('bad active predicate') end)
            Complete(old,new)
            assert(calls==1 and second==1 and inactive==0 and checks==1)
            assert(observer.current==new and old.destroyed and #warnings>=1)
            Complete(new,last)
            assert(calls==2 and second==2 and inactive==0 and checks==2 and observer.current==last)
        """)

    def test_registry_rejects_invalid_pairs_without_invoking_any_adapter(self):
        lua = runtime()
        lua.execute("""
            for _,bad in ipairs({'missing','partial','owner','dead','builderdead','self','pair','mobile'}) do
                local old=NewUnit(1,1); local new=NewUnit(1001,2); local calls=0
                replacementModule.Register(old,{},function() calls=calls+1 end)
                old.UnitBeingBuilt=new
                if bad=='missing' then new=nil
                elseif bad=='partial' then new.fraction=0.99
                elseif bad=='owner' then new.Army=99
                elseif bad=='dead' then new.Dead=true
                elseif bad=='builderdead' then old.Dead=true
                elseif bad=='self' then new=old; old.UnitBeingBuilt=old
                elseif bad=='pair' then old.UnitBeingBuilt=NewUnit(1002,2)
                elseif bad=='mobile' then new.mobile=true end
                replacementModule.NotifyUpgradeComplete(old,new,'invalid-probe')
                assert(calls==0, bad)
            end
        """)

    def test_diagnostics_bounded_and_actual_progress_recorded(self):
        lua = runtime()
        lua.execute('''
            local old=NewUnit(1,1)
            local target={Units={old,NewUnit(2,1)}}
            local objective=MakeObjective('Kill',target)
            for tier=2,160 do
                local new=NewUnit(tier*1000+1,tier)
                Complete(old,new); old=new
            end
            old:Kill()
            local objectiveLogs=0
            for _,line in ipairs(logs) do
                if string.find(line,'[COOP_OBJECTIVE_UPGRADE]',1,true) then objectiveLogs=objectiveLogs+1 end
            end
            assert(objective.progress==1 and objectiveLogs==129) -- separate core lifecycle diagnostics
        ''')


if __name__ == '__main__':
    unittest.main()
