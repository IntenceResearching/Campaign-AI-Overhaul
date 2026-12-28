"""AIRTRACE1.0 gates for the diagnostics-only test build.

The claim this build makes is narrow, so the gates are narrow too: the ZIP must
differ from the published v43 by one new file plus the three call sites that use
it, and must not touch anything the simulation reads for behaviour.
"""
import hashlib
import io
import json
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
# The build's input is frozen: the archive must reproduce from the snapshot, not
# from whatever the tree looks like today.
SNAPSHOT = ROOT / 'campaign-ai-overhaul-audit/fixtures/airtrace1.0/Campaign_AI_Overhaul'
ZIP = ROOT / 'downloads/Campaign_AI_Overhaul-airtrace1.0-test.zip'
V43 = ROOT / 'downloads/Campaign_AI_Overhaul-v43.zip'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit/evidence/airtrace-archive-manifest.json'
NEW_PREFIX = 'Campaign_AI_Overhaul/'
OLD_PREFIX = 'Campaign_AI_Overhaul/'
NEW_MODULE = 'lua/CoopAirUnitTrace.lua'
# Files allowed to differ from v43 apart from the new module: the hook that calls
# it, the lobby option that gates it, its changelog entry and the UID/version.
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


class AirTraceArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ZIP.read_bytes()
        cls.zip_entries = {}
        with zipfile.ZipFile(io.BytesIO(cls.data)) as z:
            for name in z.namelist():
                cls.zip_entries[name] = z.read(name)
        cls.old = {}
        with zipfile.ZipFile(V43) as z:
            for name in z.namelist():
                cls.old[name] = z.read(name)

    def test_archive_is_byte_frozen_in_the_manifest(self):
        manifest = json.loads(MANIFEST.read_text())
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), manifest['output_sha256'])
        self.assertEqual(len(self.data), manifest['output_bytes'])

    def test_archive_reproduces_from_the_frozen_snapshot(self):
        tree = snapshot_entries()
        self.assertEqual(sorted(self.zip_entries), sorted(tree))
        for name, payload in tree.items():
            if name.endswith('mod_info.lua'):
                continue  # the build rewrites name/description only
            self.assertEqual(self.zip_entries[name], payload, name)

    def test_snapshot_is_the_shipped_code_plus_the_trace(self):
        # Only the module, its call sites, the option, changelog and metadata may
        # differ from what shipped in v43; the rest of the snapshot must be the
        # published code, byte for byte.
        for name, payload in snapshot_entries().items():
            rel = name[len(NEW_PREFIX):]
            if rel in TOUCHED or rel == NEW_MODULE:
                continue
            self.assertEqual(payload, self.old[OLD_PREFIX + rel], rel)

    def test_metadata_carries_the_test_marker(self):
        lua = LuaRuntime()
        lua.execute(self.zip_entries[NEW_PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul [AIRTRACE1.0 TEST]')
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_44')
        self.assertEqual(lua.globals().version, 44)
        self.assertIn('AIRTRACE1.0 TEST BUILD', lua.globals().description)
        self.assertIn('Diagnostics only', lua.globals().description)
        self.assertIn('remove the old install folder', lua.globals().description)

    def test_only_the_trace_and_its_call_sites_differ_from_v43(self):
        names = {n[len(NEW_PREFIX):] for n in self.zip_entries}
        old_names = {n[len(OLD_PREFIX):] for n in self.old}
        self.assertEqual(names - old_names, {NEW_MODULE})
        self.assertEqual(old_names - names, set())
        changed = set()
        for rel in sorted(names - {NEW_MODULE}):
            new = self.zip_entries[NEW_PREFIX + rel]
            old = self.old[OLD_PREFIX + rel]
            if new != old:
                changed.add(rel)
        self.assertEqual(changed, TOUCHED)

    def test_hook_change_is_only_the_trace_calls(self):
        new = self.zip_entries[NEW_PREFIX + 'hook/lua/aibrains/campaign-ai.lua'].decode()
        old = self.old[OLD_PREFIX + 'hook/lua/aibrains/campaign-ai.lua'].decode()
        old_lines = old.splitlines()
        added = [line for line in new.splitlines() if line not in old_lines]
        removed = [line for line in old_lines if line not in new.splitlines()]
        self.assertEqual(removed, [], 'the hook may only gain lines')
        # Every gain is the trace call itself or the continuation of its argument
        # list; nothing else in the file moved.
        continuation = {"                                                "
                        "v.LocationType, self:GetPlatoonUniquelyNamed('ArmyPool'))"}
        for line in added:
            self.assertTrue('CoopAirTrace' in line or line in continuation, line)
        self.assertIn("self:GetPlatoonUniquelyNamed('ArmyPool')", '\n'.join(added))
        # 1 local, 1 import, the OnOrder guard, two argument lines, OnFormed, Beat.
        self.assertEqual(len(added), 7, added)

    def test_option_change_is_only_one_disabled_option(self):
        new = self.zip_entries[NEW_PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        old = self.old[OLD_PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        start = new.index('    {\n        default = 1,\n'
                          '        label = "CAIO:DEBUG Air unit trace",')
        # Anchor on the newline so the inner `},` of `values` cannot match:
        # '    },' is a substring of '        },'.
        end = new.index('\n    },\n', start) + len('\n    },\n')
        block = new[start:end]
        self.assertIn("key = 'CoopAirUnitTrace'", block)
        self.assertIn('{ text = "Disabled"', block)
        self.assertIn('{ text = "Enabled"', block)
        # Exactly one contiguous option block was inserted; the rest of the file,
        # including every other `default`, is byte-identical to v43.
        self.assertEqual(new[:start] + new[end:], old)
        self.assertEqual(block.count('default ='), 1)


if __name__ == '__main__':
    unittest.main()
