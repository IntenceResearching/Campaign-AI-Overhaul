"""Revenge policy prototype: pure decisions on Lua 5.x-compatible code (lupa).

Does NOT prove native FAF behaviour; only that the policy follows the spec.
"""
import unittest
from pathlib import Path
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT.parent / 'Campaign_AI_Overhaul' / 'lua' / 'CoopRevengePolicy.lua'


def runtime():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SRC.read_text(encoding='utf-8'))
    return lua


class RevengePolicyTests(unittest.TestCase):
    def test_presets_match_spec(self):
        lua = runtime()
        self.assertEqual([lua.eval(f"RevengeLimit('{d}')") for d in ['Easy', 'Medium', 'Hard', 'Ultrahard']], [0, 1, 2, 3])

    def test_custom_is_clamped_to_zero_ten(self):
        lua = runtime()
        self.assertEqual(lua.eval("RevengeLimit('Custom', 7)"), 7)
        self.assertEqual(lua.eval("RevengeLimit('Custom', 99)"), 10)
        self.assertEqual(lua.eval("RevengeLimit('Custom', -3)"), 0)
        self.assertEqual(lua.eval("RevengeLimit('Custom', nil)"), 0)

    def test_only_full_combat_loss_is_eligible(self):
        lua = runtime()
        lua.execute('''
            ok = {fullyDestroyed=true, combatDeath=true}
            partial = {fullyDestroyed=false, combatDeath=true}
            disband = {fullyDestroyed=true, combatDeath=true, disbanded=true}
            reassigned = {fullyDestroyed=true, combatDeath=true, reassigned=true}
            noncombat = {fullyDestroyed=true, combatDeath=false}
            revenge = {fullyDestroyed=true, combatDeath=true, isRevenge=true}
        ''')
        self.assertTrue(lua.eval("RevengeEligible(ok, 2)"))
        for name in ['partial', 'disband', 'reassigned', 'noncombat', 'revenge']:
            self.assertFalse(lua.eval(f"RevengeEligible({name}, 2)"), name)

    def test_per_platoon_limit_is_respected(self):
        lua = runtime()
        lua.execute("rec = {fullyDestroyed=true, combatDeath=true, spawned=2}")
        self.assertFalse(lua.eval("RevengeEligible(rec, 2)"))
        self.assertTrue(lua.eval("RevengeEligible(rec, 3)"))

    def test_target_priority_confirmed_then_structure_unit_commander(self):
        lua = runtime()
        lua.execute('''
            origin = {0, 0, 0}
            conf = {pos={50, 0, 0}, name='conf'}
            near_struct = {pos={3, 0, 0}, name='s'}
            unit_in = {pos={5, 0, 0}, name='u'}
            cmd = {pos={200, 0, 0}, name='cmd'}
        ''')
        kind = lambda expr: lua.eval(f"select(2, PickTarget(origin, 30, {expr}))")
        # confirmed point wins even when a structure is closer
        self.assertEqual(kind("{conf}, {near_struct}, {unit_in}, cmd"), 'confirmed')
        self.assertEqual(kind("{}, {near_struct}, {unit_in}, cmd"), 'structure')
        self.assertEqual(kind("{}, {}, {unit_in}, cmd"), 'unit')
        self.assertEqual(kind("{}, {}, {}, cmd"), 'commander')
        self.assertIsNone(kind("{}, {}, {}, nil"))

    def test_confirmed_point_nearest_is_chosen_and_ignores_radius(self):
        lua = runtime()
        lua.execute('''
            far = {pos={900, 0, 0}, name='far'}
            near = {pos={80, 0, 0}, name='near'}
        ''')
        self.assertEqual(lua.eval("PickTarget({0,0,0}, 30, {far, near}, {}, {}, nil).name"), 'near')

    def test_composition_check_is_advisory(self):
        lua = runtime()
        self.assertTrue(lua.eval("CompositionCheck({uel0201=8, uel0103=8}).ok"))
        self.assertFalse(lua.eval("CompositionCheck({a=5}).ok"))          # odd count
        self.assertEqual(lua.eval("CompositionCheck({a=5}).oddBps[1]"), 'a')
        self.assertFalse(lua.eval("CompositionCheck({a=2,b=2,c=2,d=2,e=2}).ok"))  # 5 types
        self.assertEqual(lua.eval("CompositionCheck({a=5}).types"), 1)

    def test_mix_keeps_size_even_counts_and_at_most_four_types(self):
        lua = runtime()
        lua.execute("m = RevengeMix({a=5})")  # one type, odd size
        self.assertEqual(lua.eval("m.types"), 1)
        self.assertTrue(lua.eval("m.odd"))
        self.assertEqual(lua.eval("#m.sequence"), 5)
        lua.execute("m2 = RevengeMix({a=8, b=8})")
        self.assertEqual(lua.eval("m2.counts.a"), 8)
        self.assertEqual(lua.eval("m2.counts.b"), 8)
        self.assertFalse(lua.eval("m2.odd"))
        lua.execute("m3 = RevengeMix({a=3, b=3, c=3, d=3, e=3, f=3})")
        self.assertEqual(lua.eval("m3.types"), 6)
        self.assertTrue(lua.eval("m3.overMax"))
        self.assertEqual(lua.eval("#m3.sequence"), 18)

    def test_mix_soft_limit_keeps_all_types(self):
        lua = runtime()
        lua.execute("m = RevengeMix({a=1, b=1, c=1, d=1, e=1})")  # 5 types, 5 units
        self.assertEqual(lua.eval("m.types"), 5)
        self.assertEqual(lua.eval("#m.sequence"), 5)
        for bp in 'abcde':
            self.assertGreaterEqual(lua.eval(f"m.counts.{bp}"), 1)
        self.assertTrue(lua.eval("m.overMax"))
        self.assertFalse(lua.eval("RevengeMix({a=8,b=8}).overMax"))

    def test_mix_interleaves_types(self):
        lua = runtime()
        lua.execute("m = RevengeMix({a=4, b=4})")
        seq = [lua.eval(f"m.sequence[{i}]") for i in range(1, 9)]
        self.assertEqual(seq, ['a', 'b', 'a', 'b', 'a', 'b', 'a', 'b'])

    def test_plan_is_attack_move_in_attack_formation(self):
        lua = runtime()
        lua.execute('''
            rec = {fullyDestroyed=true, combatDeath=true, spawned=0, pos={0,0,0},
                   score={uel0201=4, uel0103=4}}
            conf = {{pos={100,0,0}}}
            plan = RevengePlan(rec, 'Hard', nil, conf, {}, {}, nil, 30)
        ''')
        self.assertEqual(lua.eval("plan.formation"), 'AttackFormation')
        self.assertEqual(lua.eval("plan.order"), 'AttackMove')
        self.assertEqual(lua.eval("plan.targetKind"), 'confirmed')
        self.assertEqual(lua.eval("plan.target[1]"), 100)
        self.assertEqual(lua.eval("#plan.mix.sequence"), 8)

    def test_plan_refuses_with_reasons(self):
        lua = runtime()
        lua.execute('''
            ok = {fullyDestroyed=true, combatDeath=true, spawned=0, pos={0,0,0}, score={a=2}}
            spent = {fullyDestroyed=true, combatDeath=true, spawned=2, pos={0,0,0}, score={a=2}}
            nopos = {fullyDestroyed=true, combatDeath=true, spawned=0, score={a=2}}
            notwhole = {fullyDestroyed=false, combatDeath=true, spawned=0, pos={0,0,0}, score={a=2}}
        ''')
        self.assertEqual(lua.eval("select(2, RevengePlan(ok, 'Easy', nil, {}, {}, {}, nil, 30))"), 'limit_zero')
        self.assertEqual(lua.eval("select(2, RevengePlan(spent, 'Hard', nil, {}, {}, {}, nil, 30))"), 'not_eligible')
        self.assertEqual(lua.eval("select(2, RevengePlan(nopos, 'Hard', nil, {}, {}, {}, nil, 30))"), 'no_origin')
        self.assertEqual(lua.eval("select(2, RevengePlan(notwhole, 'Hard', nil, {}, {}, {}, nil, 30))"), 'not_eligible')
        self.assertEqual(lua.eval("select(2, RevengePlan(ok, 'Hard', nil, {}, {}, {}, nil, 30))"), 'no_target')
        self.assertEqual(lua.eval("RevengePlan(ok, 'Hard', nil, {}, {}, {}, {pos={5,0,0}}, 30).targetKind"), 'commander')

    def test_global_cap_is_100_per_army(self):
        lua = runtime()
        self.assertTrue(lua.eval("RevengeGlobalAllowed(0)"))
        self.assertTrue(lua.eval("RevengeGlobalAllowed(99)"))
        self.assertFalse(lua.eval("RevengeGlobalAllowed(100)"))
        self.assertFalse(lua.eval("RevengeGlobalAllowed(250)"))
        self.assertEqual(lua.eval("REVENGE_GLOBAL_CAP"), 100)
        lua.execute('''
            ok = {fullyDestroyed=true, combatDeath=true, spawned=0, pos={0,0,0}, score={a=2}}
            conf = {{pos={50,0,0}}}
        ''')
        self.assertEqual(lua.eval("select(2, RevengePlan(ok, 'Hard', nil, conf, {}, {}, nil, 30, 100))"), 'global_cap')
        self.assertEqual(lua.eval("RevengePlan(ok, 'Hard', nil, conf, {}, {}, nil, 30, 99).formation"), 'AttackFormation')

    def test_builder_spec_matches_plan_composition(self):
        from lupa import LuaRuntime as _LR
        lua = _LR(unpack_returned_tuples=True)
        lua.execute("function ParseEntityCategory(s) return 'CAT:' .. s end")
        lua.execute((ROOT.parent / 'Campaign_AI_Overhaul/lua/CoopRevengeBuilder.lua').read_text(encoding='utf-8'))
        lua.execute('''
            plan = {formation='AttackFormation', order='AttackMove', target={1,0,2},
                    mix = {counts = {uel0201=4, uel0103=4}}}
            tpl = RevengeTemplate('T1', plan, ParseEntityCategory)
            b = RevengeBuilder('B1', plan, 'MainBase', 2)
        ''')
        self.assertEqual(lua.eval("tpl.Name"), 'T1')
        self.assertEqual(lua.eval("tpl.GlobalSquads[1][1]"), 'CAT:uel0103')
        self.assertEqual(lua.eval("tpl.GlobalSquads[1][2]"), 4)
        self.assertEqual(lua.eval("tpl.GlobalSquads[1][3]"), 4)
        self.assertEqual(lua.eval("tpl.GlobalSquads[1][5]"), 'AttackFormation')
        self.assertEqual(lua.eval("tpl.GlobalSquads[2][1]"), 'CAT:uel0201')
        self.assertEqual(lua.eval("b.BuilderData.UseFormation"), 'AttackFormation')
        self.assertEqual(lua.eval("b.BuilderData.RevengeOrder"), 'AttackMove')
        self.assertEqual(lua.eval("b.InstanceCount"), 1)
        self.assertEqual(lua.eval("b.Priority"), 2)

    def test_composition_score_and_order(self):
        lua = runtime()
        lua.execute('''
            units = {{bp='uel0201', count=2}, {bp='uel0103', count=1}, {bp='uel0201', count=3}, {bp='x', count=0}}
            score = RecordComposition(units)
        ''')
        self.assertEqual(lua.eval("score.uel0201"), 5)
        self.assertEqual(lua.eval("score.uel0103"), 1)
        self.assertIsNone(lua.eval("score.x"))
        self.assertEqual(lua.eval("RevengeOrder(score)[1].bp"), 'uel0103')
        self.assertEqual(lua.eval("RevengeOrder(score)[2].count"), 5)
        self.assertEqual(lua.eval("#RevengeOrder({})"), 0)

    def test_nearest_is_chosen_within_a_category(self):
        lua = runtime()
        lua.execute('''
            a={pos={10,0,0},name='a'}; b={pos={4,0,0},name='b'}
        ''')
        self.assertEqual(lua.eval("PickTarget({0,0,0}, 30, {a, b}, {}, nil).name"), 'b')

    def test_prototype_parses_as_lua50_when_available(self):
        import subprocess
        binary = ROOT.parent / '.cache/lua-762c7370376dbd13cd8aeb4d8c8da0bb153269c3/lua'
        if not binary.exists():
            binary = Path('/tmp/lua50')
        if not binary.exists():
            self.skipTest('requires Lua 5.0')
        result = subprocess.run([str(binary), '-e', f"assert(loadfile({str(SRC)!r}))"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
