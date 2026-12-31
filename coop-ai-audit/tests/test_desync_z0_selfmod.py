"""Z0: deterministic self-mod resolve (T1/T2).

The ResolveSelfMod helper ships verbatim in every file that used to walk
pairs(__active_mods) and take the first uid-prefix match. T1: with two
enabled copies the helper must always select the highest NUMERIC version
(_9 < _50, _99 < _126) regardless of the array order of __active_mods and
emit exactly one WARN per call. T2: zero copies -> nil without an error.
"""
import re
import unittest
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
CAO = ROOT / 'Campaign_AI_Overhaul'

HELPER_RE = re.compile(
    r'-- \[DESYNC-FIX Z0\].*?\nlocal function ResolveSelfMod.*?\nend\n', re.S)


def helper_files():
    found = {}
    for path in sorted(CAO.rglob('*.lua')):
        try:
            src = path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            continue
        match = HELPER_RE.search(src)
        if match:
            found[str(path.relative_to(ROOT))] = match.group(0)
    return found


class HelperIdentityTests(unittest.TestCase):
    def test_one_identical_helper_in_every_resolving_file(self):
        found = helper_files()
        # 11 sites per the Z0 zone list across 11 files. v72 cut the
        # attack pressure / revenge mechanic: its module and the six
        # OpAI child-count hooks (plus GenerateNaval) no longer resolve
        # the mod location, so their dead helper copies went with them.
        self.assertEqual(len(found), 11, sorted(found))
        self.assertEqual(len(set(found.values())), 1,
                         'ResolveSelfMod copies must stay byte-identical')

    def test_no_first_match_loops_remain(self):
        for path in CAO.rglob('*.lua'):
            try:
                src = path.read_text(encoding='utf-8')
            except UnicodeDecodeError:
                continue
            self.assertNotIn('pairs(__active_mods', src, str(path))


class ResolveSelfModTests(unittest.TestCase):
    """Run the shipped helper text in a Lua VM with a __active_mods array."""

    def setUp(self):
        helper = next(iter(helper_files().values()))
        self.lua = LuaRuntime()
        self.lua.execute('''
            table.getn = table.getn or function(t)
                local n = 0
                for _ in ipairs(t) do n = n + 1 end
                return n
            end
            __warns = {}
            function WARN(msg) table.insert(__warns, tostring(msg)) end
        ''')
        # resolve() is defined in the SAME chunk as the helper so it keeps
        # ResolveSelfMod as an upvalue (the helper is a chunk-local).
        self.lua.execute(helper + '''
            function resolve(active, prefix, tag)
                __active_mods = active
                __warns = {}
                return ResolveSelfMod(prefix, tag)
            end
            function warnCount() return #__warns end
            function lastWarn() return __warns[#__warns] end
        ''')

    def mod(self, uid, version, location):
        return self.lua.eval('{uid = %s, version = %s, location = %s}'
                             % (repr(uid).replace("'", '"'),
                                repr(version).replace("'", '"'),
                                repr(location).replace("'", '"')))

    def resolve(self, mods):
        arr = self.lua.table(*mods) if mods else self.lua.eval('{}')
        return self.lua.eval('resolve')(arr, 'campaign_ai_overhaul', 'Coop AI')

    def test_t1_highest_numeric_version_wins_in_both_array_orders(self):
        old = self.mod('campaign_ai_overhaul_49', 49, '/mods/caio_old')
        new = self.mod('campaign_ai_overhaul_50', 50, '/mods/caio_new')
        for order in ([old, new], [new, old]):
            best = self.resolve(order)
            self.assertEqual(str(best['uid']), 'campaign_ai_overhaul_50')
            self.assertEqual(str(best['location']), '/mods/caio_new')
            self.assertEqual(int(self.lua.eval('warnCount')()), 1)
            self.assertIn('copies of the mod are enabled',
                          str(self.lua.eval('lastWarn')()))
            self.assertIn('campaign_ai_overhaul_50 v50',
                          str(self.lua.eval('lastWarn')()))

    def test_t1_numeric_not_lexicographic(self):
        # string max would pick _9 over _50 and _99 over _126
        small = self.mod('campaign_ai_overhaul_9', 9, '/mods/nine')
        big = self.mod('campaign_ai_overhaul_50', 50, '/mods/fifty')
        best = self.resolve([small, big])
        self.assertEqual(str(best['uid']), 'campaign_ai_overhaul_50')
        best = self.resolve([big, small])
        self.assertEqual(str(best['uid']), 'campaign_ai_overhaul_50')

        tiny = self.mod('campaign_ai_overhaul_99', 99, '/mods/ninenine')
        huge = self.mod('campaign_ai_overhaul_126', 126, '/mods/onetwosix')
        best = self.resolve([tiny, huge])
        self.assertEqual(str(best['uid']), 'campaign_ai_overhaul_126')
        best = self.resolve([huge, tiny])
        self.assertEqual(str(best['uid']), 'campaign_ai_overhaul_126')

    def test_t1_version_field_beats_uid_tail(self):
        # mod_info version field is authoritative when it disagrees with the
        # uid suffix (the helper's documented rule: version first, tail else).
        a = self.mod('campaign_ai_overhaul_50', 7, '/mods/uid50_ver7')
        b = self.mod('campaign_ai_overhaul_8', 12, '/mods/uid8_ver12')
        best = self.resolve([a, b])
        self.assertEqual(str(best['uid']), 'campaign_ai_overhaul_8')

    def test_t1_equal_versions_break_ties_by_uid_string(self):
        a = self.mod('campaign_ai_overhaul_50a', 50, '/mods/aaa')
        b = self.mod('campaign_ai_overhaul_50b', 50, '/mods/bbb')
        best = self.resolve([b, a])
        self.assertEqual(str(best['location']), '/mods/bbb')
        best = self.resolve([a, b])
        self.assertEqual(str(best['location']), '/mods/bbb')

    def test_t1_prefix_boundary_is_enforced(self):
        # a uid whose suffix does not start with '_' after the prefix is not
        # a copy of this mod (and the match is case-insensitive)
        fake = self.mod('campaign_ai_overhaulx', 99, '/mods/fake')
        real = self.mod('CAMPAIGN_AI_OVERHAUL_50', 50, '/mods/real')
        best = self.resolve([fake, real])
        self.assertEqual(str(best['location']), '/mods/real')
        self.assertEqual(int(self.lua.eval('warnCount')()), 0)

    def test_t2_zero_copies_returns_nil_without_error(self):
        best = self.resolve([])
        self.assertTrue(best is None)
        self.assertEqual(int(self.lua.eval('warnCount')()), 0)

    def test_t2_active_mods_not_a_table_returns_nil(self):
        best = self.lua.eval('resolve')(self.lua.eval('nil'),
                                        'campaign_ai_overhaul', 'Coop AI')
        self.assertTrue(best is None)

    def test_single_copy_warns_nothing(self):
        single = self.mod('campaign_ai_overhaul_64', 64, '/mods/caio')
        best = self.resolve([single])
        self.assertEqual(str(best['uid']), 'campaign_ai_overhaul_64')
        self.assertEqual(int(self.lua.eval('warnCount')()), 0)

    def test_uid_tail_used_when_version_field_missing(self):
        a = self.mod('campaign_ai_overhaul_9', None, '/mods/tail9')
        b = self.mod('campaign_ai_overhaul_50', None, '/mods/tail50')
        best = self.resolve([a, b])
        self.assertEqual(str(best['uid']), 'campaign_ai_overhaul_50')


if __name__ == '__main__':
    unittest.main()
