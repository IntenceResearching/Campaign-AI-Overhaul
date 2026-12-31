"""Deterministic category squads: rotation/ladder/resolver logic with stubs.

Pure Lua logic via lupa; engine-side PBM/APIs are stubbed or absent, so this
does NOT prove in-game formation/targeting behaviour.
"""
import unittest
from pathlib import Path
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'Campaign_AI_Overhaul' / 'lua' / 'CoopDeterministicSquads.lua'

BPS = r'''
__blueprints = { Unit = {
    uel0202 = { Categories = {'LAND','MOBILE','TECH2','TANK','DIRECTFIRE','UEF'} },
    ual0202 = { Categories = {'LAND','MOBILE','TECH2','TANK','DIRECTFIRE','AEON'} },
    del0204 = { Categories = {'BOT','DIRECTFIRE','LAND','MOBILE','TECH2','UEF'} },
    uel0205 = { Categories = {'ANTIAIR','LAND','MOBILE','TECH2','UEF'} },
    uel0111 = { Categories = {'INDIRECTFIRE','LAND','MOBILE','SILO','TECH2','UEF'} },
    ues0201 = { Categories = {'DESTROYER','NAVAL','MOBILE','TECH2','UEF'} },
    ues0302 = { Categories = {'BATTLESHIP','NAVAL','MOBILE','TECH3','UEF'} },
} }
'''


def runtime():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('table.getn = function(t) local n = 0 for _ in pairs(t) do n = n + 1 end return n end')
    lua.execute('math.mod = math.fmod')  # Lua 5.0 has math.mod (C fmod); harness shim
    det = lua.execute(SRC.read_text(encoding='utf-8'))
    lua.globals().det = det
    return lua


class DeterministicSquadsTests(unittest.TestCase):
    def test_registered_land_t2_builder_accepts_upgraded_factory(self):
        lua = runtime()
        lua.execute(BPS)
        lua.execute("""
            ScenarioInfo={BuilderTable={plan={}}}; captured={}
            __active_mods={{uid='campaign_ai_overhaul_80', location='/mods/cao'}}
            local mt={__add=function(a,b) return {matches=function(tags)
                return a.matches(tags) or b.matches(tags) end} end}
            function ParseEntityCategory(expr)
                return setmetatable({matches=function(tags)
                    for tag in string.gmatch(expr,'%w+') do if not tags[tag] then return false end end
                    return true end},mt)
            end
            brain={PBM={}, CurrentPlan='plan', GetArmyIndex=function() return 3 end,
                GetFactionIndex=function() return 1 end, ForkThread=function(self,fn) fn(self) end,
                PBMAddPlatoon=function(self,b) captured[b.BuilderName]=b end}
            StartBrain(brain)
            gate=captured.CoopDeterministic_Land_t2_tanks_3.BuildConditions[2][3][2]
        """)
        for tags, expected in [('FACTORY=true, LAND=true, TECH3=true', True),
                               ('FACTORY=true, LAND=true, TECH2=true', True),
                               ('FACTORY=true, LAND=true, TECH1=true', False),
                               ('FACTORY=true, AIR=true, TECH3=true', False),
                               ('LAND=true, TECH3=true', False)]:
            self.assertEqual(lua.eval('gate.matches({' + tags + '})'), expected)

    def test_category_exprs(self):
        lua = runtime()
        self.assertEqual(lua.eval("CategoryExpr('T2Tank')"), 'LAND * MOBILE * TECH2 * TANK')
        self.assertEqual(lua.eval("CategoryExpr('T2Flak')"), 'LAND * MOBILE * TECH2 * ANTIAIR - DIRECTFIRE')
        self.assertEqual(lua.eval("CategoryExpr('T2Gunship')"),
                         'AIR * MOBILE * TECH2 * GROUNDATTACK - EXPERIMENTAL')
        self.assertIsNone(lua.eval("CategoryExpr('Nope')"))
        # Reserved protocol categories (TAG-PROTOCOL.md).
        self.assertEqual(lua.eval("CategoryExpr('T1Tank')"), 'LAND * MOBILE * TECH1 * TANK')
        self.assertEqual(lua.eval("CategoryExpr('T2Transport')"),
                         'AIR * TRANSPORTATION * TECH2 - GROUNDATTACK')
        self.assertEqual(lua.eval("CategoryExpr('Carrier')"), 'NAVAL * MOBILE * CARRIER - EXPERIMENTAL')
        self.assertEqual(lua.eval("CategoryExpr('MissileShip')"),
                         'NAVAL * MOBILE * TECH3 * BATTLESHIP * INDIRECTFIRE')

    def test_scenario_patrol_chain_lookup(self):
        # Mirrors stock DefaultOSBasePatrol priority: brain+location,
        # then master (BuilderName sub(11)), then brain alone.
        lua = runtime()
        lua.execute("Scenario = {Chains = {BRAIN_MAIN_BasePatrolChain = {}, BRAIN_BasePatrolChain = {}, ttack_X_BasePatrolChain = {}}}")
        lua.execute("brainStub = {Name = 'BRAIN'}")
        self.assertEqual(lua.eval("det.FindScenarioPatrolChain(brainStub, 'MAIN', 'BasicLandAttack_X')"),
                         'BRAIN_MAIN_BasePatrolChain')
        lua.execute("Scenario.Chains = {BRAIN_BasePatrolChain = {}, ttack_X_BasePatrolChain = {}}")
        self.assertEqual(lua.eval("det.FindScenarioPatrolChain(brainStub, 'OTHER', 'BasicLandAttack_X')"),
                         'ttack_X_BasePatrolChain')
        lua.execute("Scenario.Chains = {BRAIN_BasePatrolChain = {}}")
        self.assertEqual(lua.eval("det.FindScenarioPatrolChain(brainStub, 'MAIN', 'BasicLandAttack_X')"),
                         'BRAIN_BasePatrolChain')
        lua.execute("Scenario.Chains = {}")
        self.assertIsNone(lua.eval("det.FindScenarioPatrolChain(brainStub, 'MAIN', 'BasicLandAttack_X')"))

    def test_attack_thread_uses_scenario_route_with_fallback(self):
        lua = runtime()
        lua.execute(r'''
            Scenario = {Chains = {BRAIN_MAIN_BasePatrolChain = {}}}
            categories = {ALLUNITS = 1, COMMAND = 2, STRUCTURE = 3, MOBILE = 4}
            patrolCalls = 0
            moved = false
            import = function(path) return {PatrolThread = function(p) patrolCalls = patrolCalls + 1 end} end
            brainStub = {Name = 'BRAIN', GetArmyIndex = function() return 3 end,
                         GetUnitsAroundPoint = function() return {} end}
            unitStub = {GetPosition = function() return {0, 0, 0} end}
            platoonStub = {
                PlatoonData = {DeterministicDomain = 'Land', LocationType = 'MAIN',
                               BuilderName = 'CoopDeterministic_Land_X'},
                GetBrain = function() return brainStub end,
                GetPlatoonUnits = function() return {unitStub} end,
                SetPlatoonFormationOverride = function() end,
                AggressiveMoveToLocation = function() moved = true end,
            }
        ''')
        lua.execute('det.AttackThread(platoonStub)')
        self.assertEqual(lua.eval('patrolCalls'), 1)
        self.assertFalse(lua.eval('moved'))
        self.assertEqual(lua.eval("platoonStub.PlatoonData.PatrolChain"), 'BRAIN_MAIN_BasePatrolChain')
        # No scenario chain: revenge-style attack-move fallback.
        lua.execute("Scenario.Chains = {}; patrolCalls = 0")
        lua.execute('det.AttackThread(platoonStub)')
        self.assertEqual(lua.eval('patrolCalls'), 0)
        self.assertTrue(lua.eval('moved'))
        # Sea squads never take the land MAIN route.
        lua.execute("Scenario.Chains = {BRAIN_MAIN_BasePatrolChain = {}}; patrolCalls = 0; moved = false")
        lua.execute("platoonStub.PlatoonData.DeterministicDomain = 'Sea'")
        lua.execute('det.AttackThread(platoonStub)')
        self.assertEqual(lua.eval('patrolCalls'), 0)
        self.assertTrue(lua.eval('moved'))

    def test_engine_rng_uses_synced_random(self):
        # In FAF sim math.random is unsynchronized between peers; the
        # engine Random() stream is the synced one. With Random present
        # the module must never touch math.random.
        lua = runtime()
        lua.execute('Random = function(lo, hi) return lo + 41 end')
        lua.execute("math.random = function() error('unsynced math.random used') end")
        self.assertEqual(lua.eval('det.EngineRng.int(100)'), 42)
        self.assertAlmostEqual(lua.eval('det.EngineRng.unit()'), 42 / 1000000)
        # Fallback (no engine global, unit tests): math.random is used.
        lua = runtime()
        lua.execute('math.random = function(n) return 7 end')
        self.assertEqual(lua.eval('det.EngineRng.int(10)'), 7)

    def test_reserved_protocol_matches(self):
        lua = runtime()
        # Aeon T3 shield disruptor carries the TANK tag.
        lua.execute("disruptor = {Categories = {'AEON','ANTISHIELD','DIRECTFIRE','HOVER','LAND','MOBILE','TANK','TECH3'}}")
        self.assertTrue(lua.eval("BpMatches(disruptor, 'T3Tank')"))
        # Aeon missile ship carries BATTLESHIP (trap) but is INDIRECTFIRE.
        lua.execute("mship = {Categories = {'AEON','ANTIMISSILE','ANTITORPEDO','BATTLESHIP','INDIRECTFIRE','MOBILE','NAVAL','TECH3'}}")
        self.assertTrue(lua.eval("BpMatches(mship, 'MissileShip')"))
        self.assertTrue(lua.eval("BpMatches(mship, 'Battleship')"))
        # UEF T2 gunship has TRANSPORTATION: must not match the transport class.
        lua.execute("gun = {Categories = {'AIR','GROUNDATTACK','MOBILE','TECH2','TRANSPORTATION','UEF'}}")
        self.assertTrue(lua.eval("BpMatches(gun, 'T2Gunship')"))
        self.assertFalse(lua.eval("BpMatches(gun, 'T2Transport')"))

    def test_bp_matches(self):
        lua = runtime()
        lua.execute("tank = {Categories = {'LAND','MOBILE','TECH2','TANK','DIRECTFIRE','UEF'}}")
        self.assertTrue(lua.eval("BpMatches(tank, 'T2Tank')"))
        self.assertFalse(lua.eval("BpMatches(tank, 'T2Bot')"))
        lua.execute("flak = {Categories = {'LAND','MOBILE','TECH2','ANTIAIR'}}")
        self.assertTrue(lua.eval("BpMatches(flak, 'T2Flak')"))
        lua.execute("table.insert(flak.Categories, 'DIRECTFIRE')")
        self.assertFalse(lua.eval("BpMatches(flak, 'T2Flak')"))
        lua.execute("hashbp = {CategoriesHash = {LAND=true, MOBILE=true}}")
        self.assertFalse(lua.eval("BpMatches(hashbp, 'T2Tank')"))
        lua.execute("hashbp2 = {CategoriesHash = {LAND=true, MOBILE=true, TECH2=true, TANK=true}}")
        self.assertTrue(lua.eval("BpMatches(hashbp2, 'T2Tank')"))

    def test_factory_tier(self):
        lua = runtime()
        lua.execute("v1 = {squads = {{cat='Frigate'}}}")
        lua.execute("v2 = {squads = {{cat='Battleship'},{cat='Destroyer'}}}")
        lua.execute("v3 = {squads = {{cat='T3Gunship'},{cat='T2Gunship'}}}")
        self.assertEqual(lua.eval('VariantFactoryTier(v1)'), 1)
        self.assertEqual(lua.eval('VariantFactoryTier(v2)'), 3)
        self.assertEqual(lua.eval('VariantFactoryTier(v3)'), 3)

    def test_plan_fixed_and_ladder(self):
        lua = runtime()
        lua.execute("st = NewDomainState('Land')")
        lua.execute("p = PlanForVariant(st, 'Land', 1)")
        self.assertEqual(lua.eval('p.variant'), 't2_tanks')
        self.assertEqual(lua.eval('p.squads[1].count'), 8)
        self.assertEqual(lua.eval('p.cap'), 10)
        # Air T3 fighters truncate to the cap at ladder step 1, full at step 3.
        lua.execute("sa = NewDomainState('Air')")
        lua.execute("pa = PlanForVariant(sa, 'Air', 6)")
        self.assertEqual(lua.eval('pa.squads[1].count'), 10)
        lua.execute('sa.ladderIndex = 3')
        lua.execute("pa = PlanForVariant(sa, 'Air', 6)")
        self.assertEqual(lua.eval('pa.squads[1].count'), 20)
        # Hybrid splits the cap evenly.
        lua.execute('sa.ladderIndex = 2')
        lua.execute("ph = PlanForVariant(sa, 'Air', 4)")
        self.assertEqual(lua.eval('ph.variant'), 't2_hybrid')
        self.assertEqual(lua.eval('ph.squads[1].count'), 8)
        self.assertEqual(lua.eval('ph.squads[2].count'), 8)
        self.assertEqual(lua.eval('ph.total'), 16)
        # Sea: no ladder, fixed counts.
        lua.execute("ss = NewDomainState('Sea')")
        lua.execute("ps = PlanForVariant(ss, 'Sea', 5)")
        self.assertEqual(lua.eval('ps.variant'), 'battleships_destroyers')
        self.assertEqual(lua.eval('ps.squads[1].count'), 2)
        self.assertEqual(lua.eval('ps.squads[2].count'), 8)
        self.assertIsNone(lua.eval('ps.cap'))

    def test_rotation_and_ladder_cycle(self):
        lua = runtime()
        lua.execute("st = NewDomainState('Land')")
        lua.execute("rng = {unit = function() return 0.9 end, int = function(n) return 1 end}")
        seen = []
        for _ in range(5):
            lua.execute("p = PickPlan(st, 'Land', rng); ConsumePlan(st, p)")
            seen.append(lua.eval('p.variant'))
        self.assertEqual(seen, ['t2_tanks', 't2_bots', 't2_flak', 't2_missiles', 't2_tanks'])
        # Ladder advanced 5 times: 1 -> 2 -> 3 -> 4 -> 1 -> 2.
        self.assertEqual(lua.eval('st.ladderIndex'), 2)
        self.assertEqual(lua.eval('st.formed'), 5)

    def test_every_third_randomized(self):
        lua = runtime()
        lua.execute("st = NewDomainState('Air'); st.formed = 2")
        lua.execute("rngHit = {unit = function() return 0.0 end, int = function(n) return 7 end}")
        lua.execute("p = PickPlan(st, 'Air', rngHit)")
        self.assertTrue(lua.eval('p.randomized'))
        self.assertEqual(lua.eval('p.variant'), 't3_gunships')
        lua.execute("rngMiss = {unit = function() return 0.9 end, int = function(n) return 7 end}")
        lua.execute("p = PickPlan(st, 'Air', rngMiss)")
        self.assertFalse(lua.eval('p.randomized'))
        self.assertEqual(lua.eval('p.variant'), 't2_fighters')

    def test_anti_repeat(self):
        lua = runtime()
        lua.execute("st = NewDomainState('Land')")
        lua.execute("st.lastVariant = 't2_tanks'; st.streak = 3; st.nextIndex = 1")
        lua.execute("rng = {unit = function() return 0.9 end, int = function(n) return 1 end}")
        lua.execute("p = PickPlan(st, 'Land', rng)")
        self.assertEqual(lua.eval('p.variant'), 't2_bots')

    def test_ensure_pick_skips_unresolvable(self):
        lua = runtime()
        lua.execute("st = NewDomainState('Land')")
        lua.execute("rng = {unit = function() return 0.9 end, int = function(n) return 1 end}")
        lua.execute("st.nextIndex = 2")  # t2_bots first, but unresolvable below
        lua.execute("function res(cat) if cat == 'T2Bot' then return nil end return 'bp_' .. cat end")
        lua.execute("p = EnsurePick(st, 'Land', rng, res)")
        self.assertEqual(lua.eval('p.variant'), 't2_flak')
        self.assertEqual(lua.eval('p.blueprints[1]'), 'bp_T2Flak')
        self.assertEqual(lua.eval('st.current.variant'), 't2_flak')
        lua.execute("st2 = NewDomainState('Land')")
        lua.execute("function resNone(cat) return nil end")
        self.assertIsNone(lua.eval("EnsurePick(st2, 'Land', rng, resNone)"))

    def test_air_rotation_skips_torpedoes_without_enemy_navy(self):
        lua = runtime()
        lua.execute("""
            ScenarioInfo = {}; categories = {NAVAL='naval'}; Vector=function() return {} end
            count=1; brain={GetArmyIndex=function() return 2 end, GetFactionIndex=function() return 2 end,
              GetNumUnitsAroundPoint=function(_,cat,pos,r,alliance)
                assert(cat=='naval' and alliance=='Enemy'); return count end}
            __blueprints={Unit={uaa0204={Categories={'AIR','MOBILE','TECH2','BOMBER','ANTINAVY','AEON'}},
              uaa0304={Categories={'AIR','MOBILE','TECH3','BOMBER','AEON'}},
              xaa0306={Categories={'AIR','MOBILE','TECH3','BOMBER','ANTINAVY','AEON'}}}}
        """)
        check = lua.eval("function(v) return VariantSelected(brain,'Air',v) end")
        self.assertTrue(check('t2_bombers'))
        lua.execute('count=0')
        self.assertFalse(check('t2_bombers'))
        self.assertTrue(check('t3_bombers'))
        self.assertEqual(lua.eval('ScenarioInfo.CoopDeterministicSquads[2].domains.Air.current.blueprints[1]'), 'uaa0304')
        lua.execute('ScenarioInfo={}; brain.GetNumUnitsAroundPoint=nil; __blueprints.Unit.uaa0304=nil')
        self.assertFalse(check('t3_bombers'))
        self.assertIsNone(lua.eval('ScenarioInfo.CoopDeterministicSquads[2].domains.Air.current'))

    def test_numeric_registry_alias_never_enters_template(self):
        lua = runtime()
        lua.execute(BPS)
        lua.execute("brain = {GetFactionIndex = function() return 1 end}; __blueprints.Unit[17] = __blueprints.Unit.uel0202")
        for index in range(4):
            self.assertEqual(lua.eval("ResolveBlueprint(brain,'T2Tank',{altIndex=%d})" % index), 'uel0202')
        lua.execute('__blueprints.Unit.uel0202 = nil')
        self.assertIsNone(lua.eval("ResolveBlueprint(brain,'T2Tank')"))

    def test_build_check_contains_errors_and_preserves_good_candidate(self):
        lua = runtime()
        hook = (SRC.parents[1] / 'hook/lua/aibrains/campaign-ai.lua').read_text()
        body = hook.split('local function CheckedBuildFactories', 1)[1].split('local CampaignAIBrain', 1)[0]
        lua.execute('function CheckedBuildFactories' + body)
        lua.execute("warnings = {}; WARN = function(s) table.insert(warnings,s) end; brain = {CanBuildPlatoon = function(self,t,f) assert(type(t[3][1]) == 'string'); return f end}; b = {BuilderName='test',PlatoonTemplate={'name','AI',{17,1,1}}}; factories={}")
        for stage in ('candidate','candidate','selected'):
            self.assertIsNone(lua.eval("CheckedBuildFactories(brain,b,factories,'%s')" % stage))
        self.assertEqual(len(lua.globals().warnings), 2)
        self.assertIn('row=3 id_type=number', lua.globals().warnings[1])
        lua.execute("b.PlatoonTemplate[3][1]='uel0202'")
        self.assertTrue(lua.eval("CheckedBuildFactories(brain,b,factories,'candidate') == factories"))

    def test_resolve_blueprint_by_faction(self):
        lua = runtime()
        lua.execute(BPS)
        lua.execute("brainUEF = {GetFactionIndex = function() return 1 end}")
        lua.execute("brainAEON = {GetFactionIndex = function() return 2 end}")
        # 'ual0202' sorts before 'uel0202'; faction filter must skip it for UEF.
        self.assertEqual(lua.eval("ResolveBlueprint(brainUEF, 'T2Tank')"), 'uel0202')
        self.assertEqual(lua.eval("ResolveBlueprint(brainAEON, 'T2Tank')"), 'ual0202')
        self.assertEqual(lua.eval("ResolveBlueprint(brainUEF, 'T2Flak')"), 'uel0205')
        self.assertEqual(lua.eval("ResolveBlueprint(brainUEF, 'T2Missile')"), 'uel0111')
        self.assertIsNone(lua.eval("ResolveBlueprint(brainAEON, 'T2Bot')"))

    def test_selection_rejection_transitions(self):
        lua = runtime()
        lua.execute("ScenarioInfo = {}; __blueprints = {}; messages = {}; LOG = function(s) table.insert(messages,s) end")
        lua.execute("brain = {GetArmyIndex = function() return 3 end, GetFactionIndex = function() return 1 end}")
        check = lua.eval("function(v) return VariantSelected(brain,'Land',v) end")
        self.assertFalse(check('t2_tanks'))
        self.assertFalse(check('t2_bots'))
        self.assertEqual(len(lua.globals().messages), 1)
        self.assertIn('reason=no_plan', lua.globals().messages[1])
        lua.execute(BPS)
        self.assertFalse(check('t2_bots'))
        self.assertIn('other_variant selected=t2_tanks', lua.globals().messages[2])
        lua.execute("EnsurePick = function() error('selector fault') end")
        self.assertFalse(check('t2_tanks'))
        self.assertIn('reason=lua_error', lua.globals().messages[3])
        self.assertIn('selector fault', lua.globals().messages[3])

    def test_variant_selected_and_consume_on_formed(self):
        lua = runtime()
        lua.execute(BPS)
        lua.execute('ScenarioInfo = {}')
        lua.execute("brain = {GetArmyIndex = function() return 3 end, GetFactionIndex = function() return 1 end}")
        self.assertTrue(lua.eval("VariantSelected(brain, 'Land', 't2_tanks')"))
        self.assertFalse(lua.eval("VariantSelected(brain, 'Land', 't2_bots')"))
        lua.execute(r'''
            platoon = {
                PlatoonData = {DeterministicDomain = 'Land', DeterministicVariant = 't2_tanks'},
                GetBrain = function() return brain end,
                SetPlatoonFormationOverride = function() end,
            }
        ''')
        lua.execute('OnPlatoonFormed(platoon)')
        self.assertEqual(
            lua.eval("ScenarioInfo.CoopDeterministicSquads[3].domains.Land.formed"), 1)
        self.assertTrue(lua.eval("VariantSelected(brain, 'Land', 't2_bots')"))

    def test_resolver_traps(self):
        lua = runtime()
        lua.execute(r'''
            __blueprints = { Unit = {
                aaa_trap = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF'}, Weapon = {{WeaponCategory = 'Direct Fire'}} },
                uel0202 = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF','BUILTBYTIER2FACTORY'}, Weapon = {{WeaponCategory = 'Direct Fire'}} },
                uel0203 = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF','BUILTBYTIER2FACTORY'}, Weapon = {{WeaponCategory = 'Direct Fire'}} },
            } }
            brainUEF = {GetFactionIndex = function() return 1 end}
        ''')
        # Known-good vanilla beats an earlier-sorting mod trap.
        self.assertEqual(lua.eval("ResolveBlueprint(brainUEF, 'T2Tank')"), 'uel0202')
        # Blacklist skips to the next known-good candidate.
        lua.execute('bl = {uel0202 = true}')
        self.assertEqual(lua.eval("ResolveBlueprint(brainUEF, 'T2Tank', {blacklist = bl})"), 'uel0203')
        # Buildability: T1 factories cannot build T2 tanks.
        self.assertIsNone(lua.eval("ResolveBlueprint(brainUEF, 'T2Tank', {factoryTiers = {Land = 1}})"))
        self.assertEqual(lua.eval("ResolveBlueprint(brainUEF, 'T2Tank', {factoryTiers = {Land = 2}})"), 'uel0202')

    def test_resolver_sanity_and_weapon(self):
        lua = runtime()
        lua.execute(r'''
            __blueprints = { Unit = {
                exp_tank = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF','EXPERIMENTAL'}, Weapon = {{WeaponCategory = 'Direct Fire'}} },
                civ_tank = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF','CIVILIAN'}, Weapon = {{WeaponCategory = 'Direct Fire'}} },
                noform_tank = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF','NOFORMATION'}, Weapon = {{WeaponCategory = 'Direct Fire'}} },
                nowep_tank = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF'}, Weapon = {} },
                wrongrole_tank = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF'}, Weapon = {{WeaponCategory = 'Anti Air'}} },
                wrongrole_flak = { Categories = {'LAND','MOBILE','TECH2','ANTIAIR','UEF'}, Weapon = {{WeaponCategory = 'Direct Fire'}} },
            } }
            brainUEF = {GetFactionIndex = function() return 1 end}
        ''')
        self.assertIsNone(lua.eval("ResolveBlueprint(brainUEF, 'T2Tank')"))
        self.assertIsNone(lua.eval("ResolveBlueprint(brainUEF, 'T2Flak')"))

    def test_stall_blacklist(self):
        lua = runtime()
        lua.execute(BPS)
        lua.execute("__blueprints.Unit.uel0203 = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF'}, Weapon = {{WeaponCategory = 'Direct Fire'}} }")
        lua.execute('ScenarioInfo = {}')
        lua.execute('nowVal = 1000; GetGameTimeSeconds = function() return nowVal end')
        lua.execute("brain = {GetArmyIndex = function() return 3 end, GetFactionIndex = function() return 1 end}")
        self.assertTrue(lua.eval("VariantSelected(brain, 'Land', 't2_tanks')"))
        cur = "ScenarioInfo.CoopDeterministicSquads[3].domains.Land.current"
        self.assertEqual(lua.eval(cur + '.blueprints[1]'), 'uel0202')
        # System proven (a squad formed before); pick stalls past the window.
        lua.execute('ScenarioInfo.CoopDeterministicSquads[3].formedTotal = 1; nowVal = 2000')
        self.assertTrue(lua.eval("VariantSelected(brain, 'Land', 't2_tanks')"))
        self.assertTrue(lua.eval("ScenarioInfo.CoopDeterministicSquads[3].blacklist.T2Tank.uel0202 == true"))
        self.assertEqual(lua.eval(cur + '.blueprints[1]'), 'uel0203')
        # E-12: the blacklist latch expires instead of freezing the pick
        # for the rest of the match; re-evaluating past the window purges it.
        lua.execute('nowVal = 2000 + 901')
        self.assertTrue(lua.eval("VariantSelected(brain, 'Land', 't2_tanks')"))
        self.assertFalse(lua.eval(
            "(ScenarioInfo.CoopDeterministicSquads[3].blacklist.T2Tank or {}).uel0202 == true"))

    def test_first_pick_stall_repick(self):
        lua = runtime()
        lua.execute(BPS)
        lua.execute("__blueprints.Unit.uel0203 = { Categories = {'LAND','MOBILE','TECH2','TANK','HOVER','UEF'}, Weapon = {{WeaponCategory = 'Direct Fire'}} }")
        lua.execute('ScenarioInfo = {}')
        lua.execute('nowVal = 1000; GetGameTimeSeconds = function() return nowVal end')
        lua.execute("brain = {GetArmyIndex = function() return 3 end, GetFactionIndex = function() return 1 end}")
        self.assertTrue(lua.eval("VariantSelected(brain, 'Land', 't2_tanks')"))
        cur = "ScenarioInfo.CoopDeterministicSquads[3].domains.Land.current"
        self.assertEqual(lua.eval(cur + '.blueprints[1]'), 'uel0202')
        # Nothing formed yet (formedTotal = 0): past 2x240s the pick is
        # recycled to the next candidate WITHOUT blacklisting uel0202.
        lua.execute('nowVal = 1000 + 481')
        self.assertTrue(lua.eval("VariantSelected(brain, 'Land', 't2_tanks')"))
        self.assertEqual(lua.eval(cur + '.blueprints[1]'), 'uel0203')
        self.assertFalse(lua.eval(
            "(ScenarioInfo.CoopDeterministicSquads[3].blacklist.T2Tank or {}).uel0202 == true"))

    def test_stall_blocked_without_factory(self):
        lua = runtime()
        lua.execute(BPS)
        lua.execute("__blueprints.Unit.uel0202 = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF','BUILTBYTIER2FACTORY'} }")
        lua.execute("__blueprints.Unit.uel0203 = { Categories = {'LAND','MOBILE','TECH2','TANK','HOVER','UEF','BUILTBYTIER2FACTORY'}, Weapon = {{WeaponCategory = 'Direct Fire'}} }")
        lua.execute('ScenarioInfo = {}')
        lua.execute('nowVal = 1000; GetGameTimeSeconds = function() return nowVal end')
        lua.execute(r'''
            local catMT = {__mul = function(a, b) return {} end}
            categories = {FACTORY = setmetatable({}, catMT), LAND = setmetatable({}, catMT)}
            categories.TECH1, categories.TECH2, categories.TECH3, categories.EXPERIMENTAL = 1, 2, 3, 4
            EntityCategoryContains = function(cat, unit) return cat == unit.tier end
            factoryUnit = {tier = 2}
            factories = {factoryUnit}
            brain = {
                GetArmyIndex = function() return 3 end,
                GetFactionIndex = function() return 1 end,
                GetListOfUnits = function() return factories end,
            }
        ''')
        # Reproduce Dawn: no blueprint-id method. Distinguish empty/dead,
        # unreadable, and a readable but insufficient T1 from a real T2.
        lua.execute("messages = {}; LOG = function(s) table.insert(messages,s) end")
        for factories, expected in [('{}', 0), ('{{Dead=true, tier=3}}', 0),
                                    ('{{tier=1}}', 1), ('{{}}', -1)]:
            lua.execute('factories = ' + factories + '; __saved = __blueprints; __blueprints = {}')
            self.assertFalse(lua.eval("VariantSelected(brain, 'Land', 't2_tanks')"))
            self.assertIn('max_factory_tier=' + str(expected), lua.eval('messages[table.getn(messages)]'))
            lua.execute('__blueprints = __saved')
        lua.execute('factories = {factoryUnit}')
        self.assertTrue(lua.eval("VariantSelected(brain, 'Land', 't2_tanks')"))
        cur = "ScenarioInfo.CoopDeterministicSquads[3].domains.Land.current"
        self.assertEqual(lua.eval(cur + '.blueprints[1]'), 'uel0202')
        # Factories destroyed: the pick ages past the stall window but
        # must NOT blacklist while no factory of the tier exists.
        lua.execute('ScenarioInfo.CoopDeterministicSquads[3].formedTotal = 1; factories = {}; nowVal = 2000')
        self.assertTrue(lua.eval("VariantSelected(brain, 'Land', 't2_tanks')"))
        self.assertEqual(lua.eval(cur + '.blueprints[1]'), 'uel0202')
        self.assertFalse(lua.eval(
            "(ScenarioInfo.CoopDeterministicSquads[3].blacklist.T2Tank or {}).uel0202 == true"))
        # Factory rebuilt: the same stall is now judged a trap.
        lua.execute('factories = {factoryUnit}')
        self.assertTrue(lua.eval("VariantSelected(brain, 'Land', 't2_tanks')"))
        self.assertTrue(lua.eval("ScenarioInfo.CoopDeterministicSquads[3].blacklist.T2Tank.uel0202 == true"))
        self.assertEqual(lua.eval(cur + '.blueprints[1]'), 'uel0203')

    def test_alternator_resolver(self):
        lua = runtime()
        lua.execute(r'''
            __blueprints = { Unit = {
                uel0202 = { Categories = {'LAND','MOBILE','TECH2','TANK','UEF'} },
                uel0203 = { Categories = {'LAND','MOBILE','TECH2','TANK','HOVER','UEF'} },
                drl0204 = { Categories = {'BOT','CYBRAN','DIRECTFIRE','LAND','MOBILE','TECH2'} },
                xrl0302 = { Categories = {'BOMB','BOT','CYBRAN','DIRECTFIRE','LAND','MOBILE','TARGETCHASER','TECH2'} },
                xss0201 = { Categories = {'ANTINAVY','ANTITORPEDO','DESTROYER','DIRECTFIRE','MOBILE','NAVAL','SERAPHIM','SUBMERSIBLE','TECH2'} },
                xss0203 = { Categories = {'ANTINAVY','ANTITORPEDO','DIRECTFIRE','MOBILE','NAVAL','SERAPHIM','SUBMERSIBLE','T1SUBMARINE','TECH1'} },
                xss0304 = { Categories = {'ANTINAVY','ANTITORPEDO','MOBILE','NAVAL','SERAPHIM','SUBMERSIBLE','TECH3'} },
            } }
            brainUEF = {GetFactionIndex = function() return 1 end}
            brainCYB = {GetFactionIndex = function() return 3 end}
            brainSER = {GetFactionIndex = function() return 4 end}
        ''')
        # Round-robin over ranked candidates of the same class.
        got = [lua.eval("ResolveBlueprint(brainUEF, 'T2Tank', {altIndex = %d})" % i) for i in (0, 1, 2, 3)]
        self.assertEqual(got, ['uel0202', 'uel0203', 'uel0202', 'uel0203'])
        # Kamikaze mobile bomb (BOMB tag) never enters the bot pool.
        got = [lua.eval("ResolveBlueprint(brainCYB, 'T2Bot', {altIndex = %d})" % i) for i in (0, 1)]
        self.assertEqual(got, ['drl0204', 'drl0204'])
        # Surface hull with SUBMERSIBLE tag excluded from the submarine pool.
        got = [lua.eval("ResolveBlueprint(brainSER, 'Submarine', {altIndex = %d})" % i) for i in (0, 1, 2)]
        self.assertEqual(got, ['xss0203', 'xss0304', 'xss0203'])

    def test_alternator_integration(self):
        lua = runtime()
        lua.execute(BPS)
        lua.execute("__blueprints.Unit.uel0203 = { Categories = {'LAND','MOBILE','TECH2','TANK','HOVER','UEF'} }")
        lua.execute('ScenarioInfo = {}')
        lua.execute('math.random = function(n) if n then return n end return 0.9 end')
        lua.execute("brain = {GetArmyIndex = function() return 3 end, GetFactionIndex = function() return 1 end}")
        lua.execute(r'''
            tankBps = {}
            for i, vname in ipairs({'t2_tanks', 't2_bots', 't2_flak', 't2_missiles', 't2_tanks'}) do
                if not VariantSelected(brain, 'Land', vname) then error('pick failed: ' .. vname) end
                if vname == 't2_tanks' then
                    table.insert(tankBps, ScenarioInfo.CoopDeterministicSquads[3].domains.Land.current.blueprints[1])
                end
                local platoon = {
                    PlatoonData = {DeterministicDomain = 'Land', DeterministicVariant = vname},
                    GetBrain = function() return brain end,
                    SetPlatoonFormationOverride = function() end,
                }
                OnPlatoonFormed(platoon)
            end
        ''')
        # Second t2_tanks formation uses the alternate candidate (Wagner).
        self.assertEqual(lua.eval('tankBps[1]'), 'uel0202')
        self.assertEqual(lua.eval('tankBps[2]'), 'uel0203')


class BuilderNamingTests(unittest.TestCase):
    """Regression (game 28344412): builder names must be unique per army.

    Stock PBMAddPlatoon errors when the same BuilderName is already in the
    SHARED ScenarioInfo.BuilderTable[CurrentPlan] (all campaign brains on
    one mission share the plan), so with plain names only the first army
    got deterministic builders and every later army logged register_failed
    for all 17 variants.
    """

    def test_builder_names_carry_army_suffix(self):
        self.assertIn("variant.name .. '_' .. tostring(army)", SRC.read_text(encoding='utf-8'))
        self.assertIn('BuilderName = builderName,', SRC.read_text(encoding='utf-8'))
        self.assertNotIn("'CoopDeterministic_' .. domain .. '_' .. variant.name, 'CoopDeterministicAI'", SRC.read_text(encoding='utf-8'))
        self.assertNotIn("BuilderName = 'CoopDeterministic_' .. domain .. '_' .. variant.name,", SRC.read_text(encoding='utf-8'))

    def test_builder_has_no_fixed_location_type(self):
        # Regression (game_28344434): builders carried a fixed MAIN
        # location type, but campaign PBM locations are named per base
        # (M1_Order_MainBase ...), so the location filter excluded the
        # builders at every base and no squad was ever ordered.
        self.assertNotIn("LocationType = 'MAIN'", SRC.read_text(encoding='utf-8'))

    def test_register_failure_logs_the_error(self):
        self.assertIn("' err=' .. tostring(err)", SRC.read_text(encoding='utf-8'))

    def test_shared_plan_registration_for_four_armies(self):
        lua = runtime()
        # Stock-fidelity PBMAddPlatoon: duplicate name in the shared plan
        # table of the same platoon type raises the stock error.
        lua.execute(r"""
            sharedPlan = {Land = {}, Air = {}, Sea = {}}
            local function pbmAdd(domain, name)
                if sharedPlan[domain][name] then
                    error('AI DEBUG: BUILDER DUPLICATE NAME FOUND - ' .. name)
                end
                sharedPlan[domain][name] = {}
            end
            registered = 0
            for army = 2, 5 do
                for _, domain in ipairs({'Land', 'Air', 'Sea'}) do
                    for v = 1, 17 do
                        local builderName = 'CoopDeterministic_' .. domain .. '_v' .. v .. '_' .. tostring(army)
                        pbmAdd(domain, builderName)
                        registered = registered + 1
                    end
                end
            end
        """)
        self.assertEqual(lua.eval('registered'), 4 * 3 * 17)


# Native scenario patrol data, mirroring the pinned faf-coop-maps
# X1CA_Coop_006 (M1 Seraphim air OpAI PatrolChains) and the stock
# DefaultOSBasePatrol chain naming. Empty Markers means an unusable
# route; ChainToPositions would raise on a name absent from Chains.
CHAIN_SETUP = r"""
Scenario = {Chains = {
    M1_Seraph_Base_AirAttack_1_Chain = {Markers = {'A1'}},
    M1_Seraph_Base_AirAttack_2_Chain = {Markers = {'A2'}},
    M1_Seraph_Base_AirAttack_3_Chain = {Markers = {'A3'}},
    M1_Seraph_Base_AirAttack_Empty_Chain = {Markers = {}},
    M1_Seraph_Base_LandAttack_1_Chain = {Markers = {'L1'}},
    M1_Seraph_Base_AirDef_Chain = {Markers = {'D1'}},
    M2_Rhiza_NavalAttack_Chain = {Markers = {'N1'}},
    BRAIN_MAIN_BasePatrolChain = {Markers = {'B1'}},
}}
ScenarioInfo = {CoopDeterministicSquads = {}}
Random = function(lo, hi) error('engine Random used by chain rotation') end
math.random = function(n) error('unsynced math.random used by chain rotation') end
table.random = function(t) error('table.random used by chain rotation') end
brainStub = {Name = 'BRAIN', GetArmyIndex = function() return 3 end,
    AttackData = {Platoons = {
        {PlatoonType = 'Air', AIThread = {'/lua/ScenarioPlatoonAI.lua', 'PatrolChainPickerThread'},
            PlatoonData = {PatrolChains = {
                'M1_Seraph_Base_AirAttack_3_Chain',
                'M1_Seraph_Base_AirAttack_1_Chain',
                'M1_Seraph_Base_AirAttack_2_Chain',
                'M1_Seraph_Base_AirAttack_4_Chain',  -- absent from Scenario.Chains
            }}},
        {PlatoonType = 'Sea', PlatoonData = {PatrolChains = {
            'M2_Rhiza_NavalAttack_Chain',
        }}},
    }}}
otherBrain = {Name = 'BRAIN', GetArmyIndex = function() return 4 end,
    AttackData = {Platoons = {}}}
"""

AIR_CHAINS = ['BRAIN_MAIN_BasePatrolChain',
              'M1_Seraph_Base_AirAttack_1_Chain',
              'M1_Seraph_Base_AirAttack_2_Chain',
              'M1_Seraph_Base_AirAttack_3_Chain']


class NativePatrolRotationTests(unittest.TestCase):
    """v62: native scenario patrol chains feed a deterministic rotator.

    Stubs only: these tests prove the pure Lua inventory/rotation logic,
    not in-game patrol orders or PBM/AM formation.
    """

    def chain_runtime(self):
        lua = runtime()
        lua.execute(CHAIN_SETUP)
        return lua

    def candidates(self, lua, domain, brain='brainStub'):
        fn = lua.eval("function(b, d) return table.concat(det.PatrolChainCandidates(b, d), ',') end")
        text = fn(lua.globals()[brain], domain)
        return text.split(',') if text else []

    def pick(self, lua, domain, brain='brainStub'):
        fn = lua.eval('function(b, d) '
                      'local c = det.PickPatrolChain(b, d); '
                      'det.AdvancePatrolChain(b, d, c); return c end')
        return fn(lua.globals()[brain], domain)

    def test_chain_matches_domain(self):
        lua = self.chain_runtime()
        fn = lua.eval('function(n, d) return det.ChainMatchesDomain(n, d) end')
        cases = {
            'BRAIN_MAIN_BasePatrolChain': ('Land', 'Air'),
            'M1_Seraph_Base_AirAttack_1_Chain': ('Air',),
            'M1_Seraph_Base_LandAttack_1_Chain': ('Land',),
            'M2_Rhiza_NavalAttack_Chain': ('Sea',),
            'M1_Seraph_Base_AirDef_Chain': (),
            'M1_Fletcher_Orbital_Def_Chain': (),
            'M2_Seraph_AirDef_Chain': (),
            'M2_Order_NavalDef_2_Chain': (),
            'M1_Seraph_Base_ExpDef_Patrol_Chain': (),
            'M2_Fletcher_AirScout_Chain': (),
            'not a chain': (),
        }
        for name, expected in cases.items():
            for domain in ('Land', 'Air', 'Sea'):
                self.assertEqual(fn(name, domain), domain in expected, (name, domain))
        self.assertFalse(fn(None, 'Air'))
        self.assertFalse(fn('M1_Seraph_Base_AirAttack_1_Chain', 'Nope'))

    def test_candidates_are_native_sorted_deduped_and_usable(self):
        lua = self.chain_runtime()
        self.assertEqual(self.candidates(lua, 'Air'), AIR_CHAINS)
        self.assertEqual(self.candidates(lua, 'Land'),
                         ['BRAIN_MAIN_BasePatrolChain', 'M1_Seraph_Base_LandAttack_1_Chain'])
        self.assertEqual(self.candidates(lua, 'Sea'), ['M2_Rhiza_NavalAttack_Chain'])
        # Native AM PatrolChains alone (no Scenario.Chains entry) is unusable:
        # ChainToPositions would raise in the stock PatrolThread.
        self.assertNotIn('M1_Seraph_Base_AirAttack_4_Chain', self.candidates(lua, 'Air'))
        # A chain with an explicitly empty marker list is not a route.
        self.assertNotIn('M1_Seraph_Base_AirAttack_Empty_Chain', self.candidates(lua, 'Air'))
        # Stock DefaultOSBasePatrol lookup is folded into the same pool.
        self.assertEqual(lua.eval("det.FindScenarioPatrolChain(brainStub, 'MAIN', 'BasicLandAttack_X')"),
                         'BRAIN_MAIN_BasePatrolChain')
        self.assertIn('BRAIN_MAIN_BasePatrolChain', self.candidates(lua, 'Land'))
        self.assertNotIn('BRAIN_MAIN_BasePatrolChain', self.candidates(lua, 'Sea'))

    def test_rotation_is_round_robin_per_army_and_domain(self):
        lua = self.chain_runtime()
        # RNG globals above raise on use; rotation must never touch them.
        self.assertEqual([self.pick(lua, 'Air') for _ in range(6)],
                         (AIR_CHAINS * 2)[:6])
        # A second army has its own cursor and starts from the first chain.
        self.assertEqual(self.pick(lua, 'Air', 'otherBrain'), AIR_CHAINS[0])
        self.assertEqual(self.pick(lua, 'Air', 'otherBrain'), AIR_CHAINS[1])
        self.assertEqual(self.pick(lua, 'Air'), AIR_CHAINS[2])
        # Domain cursors are independent.
        self.assertEqual(self.pick(lua, 'Sea'), 'M2_Rhiza_NavalAttack_Chain')
        self.assertEqual(self.pick(lua, 'Air'), AIR_CHAINS[3])
        self.assertEqual(lua.eval('ScenarioInfo.CoopDeterministicSquads[3].chainCursors.Air'), 4)
        self.assertEqual(lua.eval('ScenarioInfo.CoopDeterministicSquads[3].chainCursors.Sea'), 1)
        self.assertEqual(lua.eval('ScenarioInfo.CoopDeterministicSquads[4].chainCursors.Air'), 2)

    def test_rotation_handles_pool_growth_without_rng(self):
        lua = self.chain_runtime()
        self.assertEqual(self.pick(lua, 'Air'), AIR_CHAINS[0])
        lua.execute("Scenario.Chains.M1_Seraph_Base_AirAttack_0_Chain = {Markers = {'A0'}}")
        pool = sorted(AIR_CHAINS + ['M1_Seraph_Base_AirAttack_0_Chain'])
        self.assertEqual(self.candidates(lua, 'Air'), pool)
        # Cursor is an index into the current sorted pool, not a stale name.
        self.assertEqual(self.pick(lua, 'Air'), pool[1])
        self.assertEqual(self.pick(lua, 'Air'), pool[2])

    def test_attack_thread_rotates_stock_patrol_thread(self):
        lua = self.chain_runtime()
        lua.execute(r"""
            patrolCalls = 0
            patrolChains = {}
            logs = {}
            moved = false
            LOG = function(s) table.insert(logs, s) end
            import = function(path) return {PatrolThread = function(p)
                patrolCalls = patrolCalls + 1
                table.insert(patrolChains, p.PlatoonData.PatrolChain)
            end} end
            categories = {ALLUNITS = 1, COMMAND = 2, STRUCTURE = 3, MOBILE = 4}
            unitStub = {GetPosition = function() return {0, 0, 0} end}
            platoonStub = {
                PlatoonData = {DeterministicDomain = 'Air', LocationType = 'MAIN',
                               BuilderName = 'CoopDeterministic_Air_X_3'},
                GetBrain = function() return brainStub end,
                GetPlatoonUnits = function() return {unitStub} end,
                SetPlatoonFormationOverride = function() end,
                AggressiveMoveToLocation = function() moved = true end,
            }
        """)
        for _ in range(5):
            lua.execute('det.AttackThread(platoonStub)')
        self.assertEqual(lua.eval('patrolCalls'), 5)
        self.assertEqual(lua.eval('table.concat(patrolChains, ",")'),
                         ','.join((AIR_CHAINS * 2)[:5]))
        self.assertFalse(lua.eval('moved'))
        self.assertEqual(lua.eval('platoonStub.PlatoonData.PatrolChain'), AIR_CHAINS[0])
        self.assertEqual(lua.eval('table.getn(logs)'), 5)
        for index, chain in enumerate((AIR_CHAINS * 2)[:5]):
            self.assertIn('attack_route', lua.eval('logs')[index + 1])
            self.assertIn('chain=' + chain, lua.eval('logs')[index + 1])

    def test_attack_thread_falls_back_when_no_native_chain(self):
        lua = self.chain_runtime()
        lua.execute(r"""
            Scenario.Chains = {}
            brainStub.AttackData.Platoons = {}
            patrolCalls = 0
            moved = false
            import = function(path) return {PatrolThread = function(p) patrolCalls = patrolCalls + 1 end} end
            categories = {ALLUNITS = 1, COMMAND = 2, STRUCTURE = 3, MOBILE = 4}
            unitStub = {GetPosition = function() return {0, 0, 0} end}
            platoonStub = {
                PlatoonData = {DeterministicDomain = 'Land', LocationType = 'MAIN',
                               BuilderName = 'CoopDeterministic_Land_X_3'},
                GetBrain = function() return brainStub end,
                GetPlatoonUnits = function() return {unitStub} end,
                SetPlatoonFormationOverride = function() end,
                AggressiveMoveToLocation = function() moved = true end,
            }
        """)
        lua.execute('det.AttackThread(platoonStub)')
        self.assertEqual(lua.eval('patrolCalls'), 0)
        self.assertTrue(lua.eval('moved'))
        self.assertEqual(self.candidates(lua, 'Land'), [])

    def test_rotation_source_has_no_rng(self):
        src = SRC.read_text(encoding='utf-8')
        section = src[src.index('-- Native patrol chain inventory.'):src.index('function AttackThread(')]
        code = '\n'.join(line.split('--', 1)[0] for line in section.splitlines()
                         if line.split('--', 1)[0].strip())
        for forbidden in ('table.random', 'math.random', 'Random(', 'engineRng', 'SimRandomInt'):
            self.assertNotIn(forbidden, code)
        self.assertIn('table.sort(names)', code)
        self.assertIn('math.mod(cursor, n) + 1', code)
        self.assertIn('brain.AttackData.Platoons', code)
        self.assertIn('PatrolChains', code)
        self.assertIn("'/lua/ScenarioPlatoonAI.lua'", src)
        self.assertIn('platoon.PlatoonData.PatrolChain = chainName', src)


if __name__ == '__main__':
    unittest.main()
