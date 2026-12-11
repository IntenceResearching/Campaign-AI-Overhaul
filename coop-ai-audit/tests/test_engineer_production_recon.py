"""Production Lua recon on stubs. NOT a simulation of native factory assist.

Pinned FAF template/primary methods + current mod quantity/form/adoption code.
Only generic table loops are adapted to pairs. No BuildPlatoon implementation
is invented: tests stop at quantity, queue gates and adopter boundaries.
"""
import hashlib
import json
from pathlib import Path
import re
import unittest
import zipfile

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Coop_AI_Mod'
FIXTURE = json.loads((Path(__file__).parent / 'fixtures/faf-engineer-production.json').read_text())
BRAIN = (MOD / 'hook/lua/aibrains/campaign-ai.lua').read_text()
BASE = (MOD / 'hook/lua/AI/OpAI/BaseManager.lua').read_text()


def adapt(source):
    return re.sub(r'(for\s+[\w, ]+\s+in\s+)([^\n]+?)(\s+do)',
                  lambda m: m[0] if m[2].startswith(('pairs(', 'ipairs('))
                  else m[1] + 'pairs(' + m[2] + ')' + m[3], source)


def method(source, name):
    start = re.search(r'^    ' + name + r' = function\b', source, re.M).start()
    end = source.index('\n    end,', start) + len('\n    end')
    return source[start:end].strip()


def runtime():
    lua = LuaRuntime()
    lua.execute('''
        TableGetn=function(t) return #t end; table.getn=TableGetn
        TableInsert=table.insert; TableRemove=table.remove
        TableEmpty=function(t) return next(t)==nil end
        table.deepcopy=function(o)
            if type(o)~='table' then return o end
            local r={}; for k,v in pairs(o) do r[k]=table.deepcopy(v) end; return r
        end
        categories={FACTORY=32,EXTERNALFACTORYUNIT=0,TECH1=2,TECH2=4,TECH3=8,
            ENGINEER=16,ALLUNITS=63}
        EntityCategoryContains=function(c,u)
            if c==32 then return u.factory==true end
            if c==16 then return u.engineer==true end
            if c>=64 then return u.factory==true and c==32*2^u.tech end
            return c==2^u.tech
        end
        techCategoryTableDesc={categories.TECH3,categories.TECH2,categories.TECH1}
        AIBuildUnits={UnitBuildCheck=function(bp) return bp.tech end}
        ScenarioUtils={FactionConvert=function(template,faction) return template end}
        brain={BaseManagers={},GetFactionIndex=function() return 1 end,
            GetUnitBlueprint=function(self,id)
                local engineers={uel0105=1,uel0208=2,uel0309=3}
                return {tech=engineers[id] or tonumber(string.sub(id,-1)) or 1}
            end}
        BM={}; bm={AIBrain=brain}
        assistOrders={}
        IssueToUnitClearCommands=function(u) u.cleared=true end
        IssueFactoryAssist=function(units,target)
            for _,u in pairs(units) do table.insert(assistOrders,{unit=u,target=target}) end
        end
        function Factory(id,tech)
            local u={EntityId=id,tech=tech,factory=true,states={},queued=0,guards={}}
            function u:IsUnitState(state) return self.states[state] or false end
            function u:GetGuardedUnit() return self.guarded end
            function u:GetNumBuildOrders() return self.queued end
            function u:GetGuards()
                local r={}; for k,v in pairs(self.guards) do r[k]=v end; return r
            end
            return u
        end
        CoopDiag={Enabled=function() return false end}
        personality={GetPlatoonSize=function() return 1 end}
        brain.GetPersonality=function() return personality end
        poolChecks={}
        pool={CanFormPlatoon=function(self,tpl,scale,...)
            table.insert(poolChecks,{min=tpl[3][2],max=tpl[3][3],scale=scale})
            return false -- native formation deliberately NOT emulated
        end}
        brain.GetPlatoonUniquelyNamed=function() return pool end
        brain.PBMCheckHandleBuilding=function() return true end
        brain.PBMHandleAvailable=function() return true end
        brain.PBMCheckBuildConditions=function() return true end
        builder={Priority=100,RequiresConstruction=true,LocationType='B',
            BuildTemplate={'engineers','NoPlan',{'eng1',1,1,'Support','None'}}}
        brain.PBM={Platoons={Land={builder}}}
        primary=Factory(1,1)
        location={LocationType='B',Location={0,0,0},Radius=20,PrimaryFactories={Land=primary}}
    ''')
    lua.execute(adapt(FIXTURE['snippets']['CreateEngineerPlatoonTemplate']['source']))
    lua.execute('bm.CreateEngineerPlatoonTemplate=BM.CreateEngineerPlatoonTemplate')
    start = BASE.index('local function CreateSingleBonusEngineerTemplate(')
    end = BASE.index('\nend', start) + len('\nend')
    lua.execute(BASE[start:end] + '\nMakeBonusTemplate=CreateSingleBonusEngineerTemplate')
    for name in ['PBMBuildNumFactories', 'PBMFormPlatoons', 'PBMAssistGivenFactory']:
        lua.execute(adapt(method(BRAIN, name)))
        lua.execute('brain.' + name + '=' + name)
    for name in ['PBMGetPrimaryFactory', 'PBMUpdatePrimaryFactory']:
        lua.execute(adapt(FIXTURE['snippets'][name]['source']))
        lua.execute('brain.' + name + '=' + name)
    return lua


def bonus_runtime():
    lua = runtime()
    lua.execute('''
        now=0; GetGameTimeSeconds=function() return now end
        ScenarioInfo={Options={CAIOLogLevel=3,CoopFactoryEngineerAssist=4,CoopFactoryAutoUpgrade=1}}
        TriggerFile={CreateUnitDestroyedTrigger=function() end}
        import=function(path)
            if path=='/lua/scenariotriggers.lua' then return TriggerFile end
            if path=='/lua/upgradetemplates.lua' then return {} end
            error('Unexpected import '..path)
        end
        manager={Active=true,EngineerQuantity=1,CurrentEngineerCount=1,
            FunctionalityStates={Engineers=true,BuildEngineers=true},
            GetEngineersBuilding=function() return 0 end,
            GetAllBaseFactories=function(self) return self.factories end,
            factories={Factory(1,1),Factory(2,1)}}
        brain.BaseManagers.B=manager
        brain.DisbandPlatoon=function(self,p) p.disbanded=true end
        assignments={}
        brain.MakePlatoon=function()
            return {SetPlatoonData=function(self,d) self.PlatoonData=d end,
                ForkAIThread=function(self,fn) self.thread=fn end}
        end
        brain.AssignUnitsToPlatoon=function(self,p,units)
            table.insert(assignments,{platoon=p,units=units})
        end
        function Engineer(id)
            return {EntityId=id,tech=1,engineer=true}
        end
        function Delivery(units)
            return {PlatoonData={BaseName='B',TechLevel=1},GetBrain=function() return brain end,
                GetPlatoonUnits=function() return units end,Stop=function() end}
        end
    ''')
    lua.globals().bonus = lua.execute((MOD / 'lua/CoopBonusFactoryEngineers.lua').read_text())
    return lua


class EngineerProductionRecon(unittest.TestCase):
    def test_fixture_snippets_match_their_recorded_hashes(self):
        for item in FIXTURE['snippets'].values():
            self.assertEqual(hashlib.sha256(item['source'].encode()).hexdigest(), item['source_sha256'])

    def test_recon_v30_archive_retains_recorded_baseline_hashes(self):
        with zipfile.ZipFile(ROOT / 'downloads/Coop_AI_Mod-bonus-factory-engineers-test.zip') as archive:
            for path in ['hook/lua/aibrains/campaign-ai.lua', 'hook/lua/AI/OpAI/BaseManager.lua',
                         'lua/CoopBonusFactoryEngineers.lua']:
                parity = json.loads((ROOT / 'coop-ai-audit/evidence/engineer-production-source-parity.json').read_text())
                self.assertEqual(hashlib.sha256(archive.read('Coop_AI_Mod/' + path)).hexdigest(), parity[path]['archive_sha256'])

    def test_standard_template_minimum_one_maximum_five_or_requested_size(self):
        lua = runtime()
        lua.execute('''
            for tech=1,3 do
                local default=bm:CreateEngineerPlatoonTemplate(tech)
                local group=bm:CreateEngineerPlatoonTemplate(tech,4)
                assert(default[3][2]==1 and default[3][3]==5)
                assert(group[3][2]==1 and group[3][3]==4)
            end
        ''')

    def test_current_base_builders_offer_normal_batches_one_to_five_but_bonus_only_one(self):
        lua = runtime()
        lua.execute('CreateSingleBonusEngineerTemplate=MakeBonusTemplate; BMBC="conditions"; BMPT="threads"')
        lua.execute(adapt(method(BASE, 'LoadDefaultBaseEngineers')))
        lua.execute("""
            builders={}; brain.PBMAddPlatoon=function(self,b) table.insert(builders,b) end
            bm.BaseName='B'; LoadDefaultBaseEngineers(bm)
            local normal=0; local bonus=0; local sizes={}
            for _,b in pairs(builders) do
                if string.find(b.BuilderName,'BaseManagerEngineerDisband_',1,true) then
                    normal=normal+1
                    local n=b.PlatoonData.NumBuilding
                    assert(b.PlatoonTemplate[3][2]==1 and b.PlatoonTemplate[3][3]==n)
                    sizes[n]=(sizes[n] or 0)+1
                elseif string.find(b.BuilderName,'CoopBonusFactoryEngineer_',1,true) then
                    bonus=bonus+1; assert(b.PlatoonTemplate[3][3]==1)
                end
            end
            assert(normal==45 and bonus==9)
            for n=1,5 do assert(sizes[n]==9) end
        """)

    def test_bonus_template_is_fixed_one_not_per_factory_multiplier(self):
        lua = runtime()
        lua.execute('''
            local tpl=MakeBonusTemplate(bm,1)
            assert(tpl[3][2]==1 and tpl[3][3]==1)
            assert(bm:CreateEngineerPlatoonTemplate(1)[3][3]==5)
            primary.guards={Factory(2,1),Factory(3,1),Factory(4,1),{tech=1,engineer=true}}
            local out=brain:PBMBuildNumFactories(tpl,location,'Land',{primary})
            assert(out[3][2]==1 and out[3][3]==1)
        ''')

    def test_fixed_group_size_is_not_expanded_or_clamped_by_factory_count(self):
        lua = runtime()
        lua.execute('''
            for _,count in ipairs({0,1,3,7}) do
                primary.guards={}
                for i=1,count do table.insert(primary.guards,Factory(10+i,1)) end
                local tpl=bm:CreateEngineerPlatoonTemplate(1,4)
                local out=brain:PBMBuildNumFactories(tpl,location,'Land',{primary})
                assert(out[3][2]==1 and out[3][3]==4)
            end
        ''')

    def test_negative_quantity_counts_compatible_factories_not_engineer_guards(self):
        lua = runtime()
        lua.execute('''
            primary=Factory(1,3)
            primary.guards={Factory(2,3),Factory(3,2),Factory(4,1),{tech=3,engineer=true}}
            for tech,expected in ipairs({4,3,2}) do
                local tpl={'dynamic','NoPlan',{'eng'..tech,-1,1,'Support','None'}}
                local out=brain:PBMBuildNumFactories(tpl,location,'Land',{primary})
                assert(out[3][3]==expected)
                assert(tpl[3][3]==1) -- input template is deep-copied
            end
        ''')

    def test_factory_assist_is_explicitly_preserved_not_independent_orders(self):
        lua = runtime()
        lua.execute('''
            local idle=Factory(2,1); local building=Factory(3,1); building.states.Building=true
            local upgrading=Factory(4,1); upgrading.states.Upgrading=true
            local dead=Factory(5,1); dead.Dead=true
            local already=Factory(6,1); already.guarded=primary
            brain:PBMAssistGivenFactory({idle,building,upgrading,dead,already},primary)
            assert(#assistOrders==1 and assistOrders[1].unit==idle and assistOrders[1].target==primary)
        ''')

    def test_inherited_primary_selection_picks_highest_available_tech_and_assists(self):
        lua = runtime()
        lua.execute('''
            local low=Factory(2,1); local high=Factory(3,3); local upgrading=Factory(4,3)
            upgrading.states.Upgrading=true
            brain.PBMCheckHighestTechFactory=function() return false end
            local loc={PrimaryFactories={}}
            brain:PBMUpdatePrimaryFactory(loc,'Land',{low,upgrading,high})
            assert(loc.PrimaryFactories.Land==high and #assistOrders>0)
        ''')

    def test_busy_support_blocks_forming_even_if_primary_queue_empty(self):
        lua = runtime()
        lua.execute('''
            local support=Factory(2,1); support.states.Building=true
            primary.guards={support}; assert(primary.queued==0)
            brain:PBMFormPlatoons(true,'Land',location)
            assert(#poolChecks==0)
            support.states.Building=false; support.queued=1
            brain:PBMFormPlatoons(true,'Land',location)
            assert(#poolChecks==0)
            support.queued=0
            brain:PBMFormPlatoons(true,'Land',location)
            assert(#poolChecks==1 and poolChecks[1].min==1)
        ''')

    def test_group_minimum_allows_partial_formation_query_when_queues_empty(self):
        lua = runtime()
        lua.execute('''
            builder.BuildTemplate={'group','NoPlan',{'eng1',1,4,'Support','None'}}
            brain:PBMFormPlatoons(true,'Land',location)
            assert(#poolChecks==1 and poolChecks[1].min==1 and poolChecks[1].max==4)
            -- We inspect native CanFormPlatoon inputs, not its return behavior.
        ''')

    def test_single_bonus_adoption_preserves_individual_assignment(self):
        lua = bonus_runtime()
        lua.execute('''
            assert(bonus.BuildStarted(brain,{BaseName='B',TechLevel=1}))
            local eng=Engineer(100)
            bonus.AdoptPlatoon(Delivery({eng}))
            assert(#assignments==1 and assignments[1].units[1]==eng)
            assert(manager.CoopBonusFactoryEngineerState.helpers[eng]==manager.factories[1])
            assert(manager.CoopBonusFactoryEngineerState.pending[1]==nil)
            assert(manager.CurrentEngineerCount==1)
        ''')

    def test_group_delivery_currently_disbands_instead_of_adopting_any_helpers(self):
        lua = bonus_runtime()
        lua.execute('''
            assert(bonus.BuildStarted(brain,{BaseName='B',TechLevel=1}))
            local p=Delivery({Engineer(100),Engineer(101)})
            bonus.AdoptPlatoon(p)
            assert(p.disbanded and #assignments==0)
            assert(manager.CoopBonusFactoryEngineerState.pending[1]==nil)
            assert(next(manager.CoopBonusFactoryEngineerState.helpers)==nil)
        ''')

    def test_pending_is_one_per_base_tier_not_one_per_factory_or_stream(self):
        lua = bonus_runtime()
        lua.execute('''
            assert(bonus.BuildStarted(brain,{BaseName='B',TechLevel=1}))
            assert(not bonus.BuildStarted(brain,{BaseName='B',TechLevel=1}))
            assert(not bonus.CanBuild(brain,1,'B'))
            local reservation=manager.CoopBonusFactoryEngineerState.pending[1]
            assert(reservation.factory==manager.factories[1] and reservation.startedAt==0)
        ''')

    def test_pending_expiry_observes_recipient_not_actual_producer(self):
        lua = bonus_runtime()
        lua.execute('''
            assert(bonus.BuildStarted(brain,{BaseName='B',TechLevel=1}))
            local recipient=manager.factories[1]; local producer=manager.factories[2]
            producer.states.Building=true; producer.UnitBeingBuilt=Engineer(100)
            now=31
            assert(bonus.CanBuild(brain,1,'B'))
            assert(manager.CoopBonusFactoryEngineerState.pending[1]==nil)
            assert(producer.states.Building and recipient~=producer)
            -- Source-level counterexample only; the game log lacks producer IDs.
        ''')


if __name__ == '__main__':
    unittest.main()
