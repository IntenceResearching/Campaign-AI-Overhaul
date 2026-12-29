"""Revenge policy prototype: pure decisions on Lua 5.x-compatible code (lupa).

Does NOT prove native FAF behaviour; only that the policy follows the spec.
"""
import unittest
from pathlib import Path
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'prototypes' / 'revenge_policy.lua'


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

    def test_target_priority_structure_then_unit_then_commander(self):
        lua = runtime()
        lua.execute('''
            origin = {0, 0, 0}
            near_struct = {pos={3, 0, 0}, name='s'}
            far_struct = {pos={80, 0, 0}, name='far'}
            unit_in = {pos={5, 0, 0}, name='u'}
            cmd = {pos={200, 0, 0}, name='cmd'}
        ''')
        self.assertEqual(lua.eval("select(2, PickTarget(origin, 30, {near_struct, far_struct}, {unit_in}, cmd))"), 'structure')
        self.assertEqual(lua.eval("select(2, PickTarget(origin, 30, {far_struct}, {unit_in}, cmd))"), 'unit')
        self.assertEqual(lua.eval("select(2, PickTarget(origin, 30, {far_struct}, {}, cmd))"), 'commander')
        self.assertIsNone(lua.eval("select(2, PickTarget(origin, 30, {}, {}, nil))"))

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
