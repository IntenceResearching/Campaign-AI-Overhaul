"""Canonical factory auto-upgrade fallback on isolated stubs, NOT FAF.

Covers the gap proven by game_28247420.log: campaign support factories
(z*95xx -> z*96xx per blueprint General.UpgradesTo) are absent from stock
StructureUpgradeTemplates, so the CoopFactoryAutoUpgrade selector never saw
them. Stock template chains keep precedence; nothing is guessed.
"""
from pathlib import Path
import unittest

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'


def runtime(coop_factory_upgrade=2, diagnostic_mode=2):
    lua = LuaRuntime()
    lua.execute('''
        math.mod=math.fmod; table.getn=function(t) return #t end
        now=0; orders={}; logs={}; warnings={}
        GetGameTimeSeconds=function() return now end
        LOG=function(s) table.insert(logs,s) end
        WARN=function(s) table.insert(warnings,s) end
        ScenarioInfo={Options={CAIOLogLevel=%d,CoopStructureAutoUpgrade=2,CoopFactoryAutoUpgrade=%d,
            CoopFactoryEngineerAssist=0},UnitNames={[3]={}}}
        categories={STRUCTURE=1,FACTORY=2,TECH1=3,TECH2=4,TECH3=5,ALLUNITS=6,EXTERNALFACTORYUNIT=0}
        EntityCategoryContains=function(c,u)
            if c==1 then return not u.mobile end
            if c==2 then return u.factory==true end
            return u.tech and c==u.tech+2
        end
        __blueprints={}; __active_mods={{uid='campaign_ai_overhaul',location='/mods/test'}}
        modules={}
        import=function(p) assert(modules[p],'unknown import '..p); return modules[p] end
        modules['/lua/scenariotriggers.lua']={CreateUnitDestroyedTrigger=function() end}
        upgradetemplates={StructureUpgradeTemplates={[1]={}}}
        modules['/lua/upgradetemplates.lua']=upgradetemplates
        brain={BaseManagers={},GetArmyIndex=function() return 3 end,
            GetFactionIndex=function() return 1 end}
        manager={AIBrain=brain,BaseName='B',Active=true,EngineerQuantity=2,CurrentEngineerCount=2,
            FunctionalityStates={Engineers=true,BuildEngineers=true},UpgradeTable={},
            GetEngineersBuilding=function() return 0 end,
            GetAllBaseFactories=function(self) return self.factories end,
            CoopBonusUpgradeFactory=function(self,factory,upgradeId)
                table.insert(orders,{unit=factory,target=upgradeId}); return true
            end}
        manager.factories={}
        brain.BaseManagers.B=manager
        function NewFactory(id,source,target,tech)
            local u={EntityId=id,UnitId=source,UnitName='N'..id,BaseName='B',Army=3,
                tech=tech or 2,factory=true,fraction=1,queued=0,states={},allowed=true,
                Blueprint={General={UpgradesTo=target},CategoriesHash={STRUCTURE=true}}}
            function u:GetFractionComplete() return self.fraction end
            function u:IsUnitState(s) return self.states[s] or false end
            function u:GetNumBuildOrders() return self.queued end
            function u:CanBuild(id) return self.allowed end
            __blueprints[source]=u.Blueprint
            if target then
                __blueprints[target]=__blueprints[target]
                    or {General={UpgradesFrom=source},CategoriesHash={STRUCTURE=true}}
            end
            ScenarioInfo.UnitNames[3][u.UnitName]=u
            table.insert(manager.factories,u)
            return u
        end
        function FactoryLogCount()
            local n=0
            for _,s in ipairs(logs) do
                if string.find(s,'[COOP_FACTORY_UPGRADE] event=ordered',1,true) then n=n+1 end
            end
            return n
        end
    ''' % (3 if int(diagnostic_mode) >= 2 else 1, int(coop_factory_upgrade)))
    lua.globals().replacement = lua.execute((MOD / 'lua/CoopUnitReplacement.lua').read_text())
    lua.execute("modules['/mods/test/lua/CoopUnitReplacement.lua']=replacement")
    lua.globals().resolve = lua.execute((MOD / 'lua/CAIOResolve.lua').read_text())
    lua.execute("modules['/mods/test/lua/CAIOResolve.lua']=resolve")
    lua.globals().upgrades = lua.execute((MOD / 'lua/CoopStructureAutoUpgrade.lua').read_text())
    lua.execute("modules['/mods/test/lua/CoopStructureAutoUpgrade.lua']=upgrades")
    lua.globals().bonuses = lua.execute((MOD / 'lua/CoopBonusFactoryEngineers.lua').read_text())
    return lua


class FactoryCanonicalUpgradeTests(unittest.TestCase):
    def test_support_factory_uses_blueprint_canonical_chain(self):
        lua = runtime()
        lua.execute('''
            -- Stock chains list no support factory; engine helper finds nothing.
            brain.FindUpgradeBP=function(self,id,t) return nil end
            local u=NewFactory(10,'sup_t2','sup_t3',2)
            assert(bonuses.CanBuild(brain,2,'B')==false) -- order issued instead
            assert(#orders==1 and orders[1].unit==u and orders[1].target=='sup_t3')
            assert(FactoryLogCount()==1)
        ''')

    def test_stock_template_chain_keeps_precedence(self):
        lua = runtime()
        lua.execute('''
            brain.FindUpgradeBP=function(self,id,t) return 'stock_next' end
            local u=NewFactory(10,'hq_t2','blue_target',2)
            bonuses.CanBuild(brain,2,'B')
            assert(#orders==1 and orders[1].target=='stock_next')
        ''')

    def test_fallback_works_without_engine_findupgradebp(self):
        lua = runtime()
        lua.execute('''
            brain.FindUpgradeBP=nil
            local u=NewFactory(10,'sup_t2','sup_t3',2)
            bonuses.CanBuild(brain,2,'B')
            assert(#orders==1 and orders[1].target=='sup_t3')
        ''')

    def test_missing_or_self_target_is_not_guessed(self):
        for target in ['nil', "''", "'none'", "'sup_t2'"]:
            with self.subTest(target=target):
                lua = runtime()
                lua.execute('''
                    brain.FindUpgradeBP=function(self,id,t) return nil end
                    local u=NewFactory(10,'sup_t2',%s,2)
                    bonuses.CanBuild(brain,2,'B')
                    assert(#orders==0)
                ''' % target)

    def test_reverse_metadata_mismatch_is_rejected(self):
        lua = runtime()
        lua.execute('''
            brain.FindUpgradeBP=function(self,id,t) return nil end
            local u=NewFactory(10,'sup_t2','sup_t3',2)
            __blueprints.sup_t3.General={UpgradesFrom='someone_else',UpgradesFromBase='other_base'}
            bonuses.CanBuild(brain,2,'B')
            assert(#orders==0)
        ''')

    def test_target_blueprint_must_be_a_structure(self):
        lua = runtime()
        lua.execute('''
            brain.FindUpgradeBP=function(self,id,t) return nil end
            local u=NewFactory(10,'sup_t2','sup_t3',2)
            __blueprints.sup_t3.CategoriesHash={STRUCTURE=nil}
            bonuses.CanBuild(brain,2,'B')
            assert(#orders==0)
        ''')

    def test_explicit_disabled_option_is_honored(self):
        lua = runtime(coop_factory_upgrade=0)
        lua.execute('''
            brain.FindUpgradeBP=function(self,id,t) return nil end
            local u=NewFactory(10,'sup_t2','sup_t3',2)
            bonuses.CanBuild(brain,2,'B')
            assert(#orders==0)
        ''')

    def test_busy_and_t3_factories_are_skipped(self):
        lua = runtime()
        lua.execute('''
            brain.FindUpgradeBP=function(self,id,t) return nil end
            local busy=NewFactory(10,'sup_busy','sup_t3',2); busy.states.Building=true
            local top=NewFactory(11,'sup_top',nil,3)
            bonuses.CanBuild(brain,2,'B')
            assert(#orders==0)
        ''')

    def test_upgrade_in_progress_blocks_the_pass(self):
        lua = runtime()
        lua.execute('''
            brain.FindUpgradeBP=function(self,id,t) return nil end
            local up=NewFactory(10,'sup_up','sup_t3',2); up.states.Upgrading=true
            local good=NewFactory(11,'sup_good','sup_t3',2)
            bonuses.CanBuild(brain,2,'B')
            assert(#orders==0) -- do not compete with the normal AI upgrade
        ''')

    def test_same_pass_orders_one_factory_per_base(self):
        lua = runtime()
        lua.execute('''
            brain.FindUpgradeBP=function(self,id,t) return nil end
            local a=NewFactory(10,'sup_a','sup_a3',2)
            local b=NewFactory(11,'sup_b','sup_b3',2)
            bonuses.CanBuild(brain,2,'B')
            assert(#orders==1)
            bonuses.CanBuild(brain,2,'B')
            assert(#orders==2 and orders[2].unit==b)
        ''')

    def test_trace_is_bounded_at_sixtyfour(self):
        lua = runtime()
        lua.execute('''
            brain.FindUpgradeBP=function(self,id,t) return nil end
            for i=1,70 do NewFactory(1000+i,'sup_'..i,'sup3_'..i,2) end
            for i=1,70 do bonuses.CanBuild(brain,2,'B') end
            assert(#orders==70)
            assert(FactoryLogCount()==64)
        ''')

    def test_diagnostic_off_produces_no_factory_trace(self):
        lua = runtime(diagnostic_mode=0)
        lua.execute('''
            brain.FindUpgradeBP=function(self,id,t) return nil end
            local u=NewFactory(10,'sup_t2','sup_t3',2)
            bonuses.CanBuild(brain,2,'B')
            assert(#orders==1 and FactoryLogCount()==0)
        ''')

    def test_failsafe_warn_reports_unit_blueprint(self):
        source = (MOD / 'hook/lua/AI/OpAI/BaseManager.lua').read_text()
        line = [l for l in source.splitlines() if "Couldn't find valid upgrade ID" in l]
        self.assertEqual(len(line), 1)
        self.assertIn('" unit_bp=" .. tostring(unit.UnitId)', line[0])

    def test_factory_module_stays_in_lua50_gate_list(self):
        # The exact Lua 5.0 parser gate (test_bonus_construction_guard) must
        # keep covering the edited factory module.
        guard = Path(__file__).with_name('test_bonus_construction_guard.py').read_text()
        self.assertIn("'lua/CoopBonusFactoryEngineers.lua'", guard)


if __name__ == '__main__':
    unittest.main()
