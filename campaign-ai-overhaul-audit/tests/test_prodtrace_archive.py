"""PRODTRACE1.0 archive gates.

The build ships one new module and three touch points. The gates check that, and
that the new module really is the Compact-capable one - shipping a Full-only
trace under a name that promises Compact would waste another game round.
"""
import hashlib
import io
import json
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
ZIP = ROOT / 'downloads/Campaign_AI_Overhaul-prodtrace1.1-test.zip'
V43 = ROOT / 'downloads/Campaign_AI_Overhaul-v43.zip'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit/evidence/prodtrace-archive-manifest.json'
SNAPSHOT = ROOT / 'campaign-ai-overhaul-audit/fixtures/prodtrace1.0/Campaign_AI_Overhaul'
MODULE = ROOT / 'Campaign_AI_Overhaul/lua/CoopProductionTrace.lua'
NEW_PREFIX = 'Campaign_AI_Overhaul/'
OLD_PREFIX = 'Campaign_AI_Overhaul/'
NEW_MODULES = {'lua/CoopProductionTrace.lua', 'lua/CoopAirUnitTrace.lua'}
TOUCHED = {'hook/lua/aibrains/campaign-ai.lua',
           'lua/AI/LobbyOptions/LobbyOptions.lua',
           'Changelog.md',
           'mod_info.lua'}


def snapshot_entries():
    out = {}
    for path in sorted(SNAPSHOT.rglob('*')):
        if path.is_dir() or '__pycache__' in path.parts:
            continue
        out[NEW_PREFIX + path.relative_to(SNAPSHOT).as_posix()] = path.read_bytes()
    return out


class ProdTraceArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ZIP.read_bytes()
        with zipfile.ZipFile(io.BytesIO(cls.data)) as z:
            cls.zip_entries = {n: z.read(n) for n in z.namelist()}
        with zipfile.ZipFile(V43) as z:
            cls.old = {n: z.read(n) for n in z.namelist()}

    def test_archive_is_byte_frozen(self):
        manifest = json.loads(MANIFEST.read_text())
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), manifest['output_sha256'])
        self.assertEqual(len(self.data), manifest['output_bytes'])

    def test_archive_reproduces_from_snapshot(self):
        tree = snapshot_entries()
        self.assertEqual(sorted(self.zip_entries), sorted(tree))
        for name, payload in tree.items():
            if name.endswith('mod_info.lua'):
                continue  # the builder rewrites name/description only
            self.assertEqual(self.zip_entries[name], payload, name)

    def test_metadata_is_marked_as_a_test_build(self):
        lua = LuaRuntime()
        lua.execute(self.zip_entries[NEW_PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul [PRODTRACE1.1 TEST]')
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_46')
        self.assertEqual(lua.globals().version, 46)
        self.assertIn('PRODTRACE1.1 TEST BUILD', lua.globals().description)
        self.assertIn('logs at Compact', lua.globals().description)
        self.assertIn('Diagnostics only', lua.globals().description)
        self.assertIn('remove the old install folder', lua.globals().description)

    def test_only_the_traces_and_their_call_sites_differ_from_v43(self):
        names = {n[len(NEW_PREFIX):] for n in self.zip_entries}
        old_names = {n[len(OLD_PREFIX):] for n in self.old}
        self.assertEqual(names - old_names, NEW_MODULES)
        self.assertEqual(old_names - names, set())
        changed = set()
        for rel in sorted(names - NEW_MODULES):
            if self.zip_entries[NEW_PREFIX + rel] != self.old[OLD_PREFIX + rel]:
                changed.add(rel)
        self.assertEqual(changed, TOUCHED)

    def test_hook_gains_only_trace_calls(self):
        new = self.zip_entries[NEW_PREFIX + 'hook/lua/aibrains/campaign-ai.lua'].decode()
        old = self.old[OLD_PREFIX + 'hook/lua/aibrains/campaign-ai.lua'].decode()
        old_lines = old.splitlines()
        added = [line for line in new.splitlines() if line not in old_lines]
        removed = [line for line in old_lines if line not in new.splitlines()]
        self.assertEqual(removed, [], 'the hook may only gain lines')
        allowed_fragments = ('CoopAirTrace', 'CoopProd', 'v.LocationType')
        for line in added:
            self.assertTrue(any(f in line for f in allowed_fragments), line)

    def test_both_traces_are_wired_once(self):
        new = self.zip_entries[NEW_PREFIX + 'hook/lua/aibrains/campaign-ai.lua'].decode()
        for call in ('CoopProd.OnOrder(', 'CoopProd.Snapshot(',
                     'CoopAirTrace.OnOrder(', 'CoopAirTrace.OnFormed(', 'CoopAirTrace.Beat('):
            self.assertEqual(new.count(call), 1, call)

    def test_shipped_module_actually_logs_at_compact(self):
        # The whole point of this build. A Full-only gate here would make the
        # build useless for the logs it was made for.
        lua = LuaRuntime()
        lua.execute('''
            table.getn = function(t) return #t end
            ScenarioInfo = {Options = {CAIOLogLevel = 2, CoopAIDiagnostics = 2,
                                      CoopProductionTrace = 2}}
            logs = {}
            LOG = function(s) table.insert(logs, s) end
            GetGameTimeSeconds = function() return 5 end
            categories = {ALLUNITS = 1}
            brain = {GetArmyIndex = function() return 1 end, BaseManagers = {},
                     PBM = {Locations = {}, Platoons = {}}}
        ''')
        lua.execute(self.zip_entries[NEW_PREFIX + 'lua/CoopProductionTrace.lua'].decode())
        lua.execute('Snapshot(brain)')
        self.assertEqual(lua.eval('#logs'), 1)
        self.assertIn('level=2', lua.eval('logs[1]'))

    def test_install_folder_is_the_fork_not_the_original(self):
        # The install folder must be Campaign_AI_Overhaul, matching the published
        # releases and the user's mods/ directory. `Coop_AI_Mod` is the ORIGINAL
        # mod this fork declares a conflict with - the historic
        # Campaign_AI_Overhaul-*-test.zip builds are that original, not this fork, so
        # inheriting their folder name makes the fork look like the mod it blocks.
        folders = {n.split('/')[0] for n in self.zip_entries}
        self.assertEqual(folders, {'Campaign_AI_Overhaul'})
        self.assertFalse([n for n in self.zip_entries if n.startswith('Coop_AI_Mod/')])

    def test_module_issues_no_orders(self):
        body = self.zip_entries[NEW_PREFIX + 'lua/CoopProductionTrace.lua'].decode()
        for forbidden in ('GiveOrder', 'IssueGuard', 'IssueFactoryAssist', 'BuildUnit',
                          'WaitSeconds', 'WaitTicks', 'ForkThread', 'CreateUnit', 'math.random'):
            self.assertNotIn(forbidden, body, forbidden)


if __name__ == '__main__':
    unittest.main()
