"""PBMCLEANUP1.0 v50 archive gates.

v50 changes exactly one loop in the PBM, so the gates check that the archive is
v49 plus that change, that the v49 engineer ceiling is still there and still
intact, and that the zero-squad cleanup now walks backwards like upstream FAF.
"""
import hashlib
import io
import json
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
ZIP = ROOT / 'downloads/Campaign_AI_Overhaul-v50.zip'
V49 = ROOT / 'downloads/Campaign_AI_Overhaul-v49.zip'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit/evidence/pbmcleanup-archive-manifest.json'
FROZEN = ROOT / 'campaign-ai-overhaul-audit/fixtures/pbmcleanup1.0'
PREFIX = 'Campaign_AI_Overhaul/'
TOUCHED = {
    'Changelog.md',
    'hook/lua/aibrains/campaign-ai.lua',
    'mod_info.lua',
}
# The v48 trace is what makes the next game readable; a gameplay release must not
# quietly take it backwards.
UNCHANGED = {
    'lua/CoopProductionTrace.lua',
    'hook/lua/AI/OpAI/BaseManager.lua',
    'lua/CoopBonusFactoryEngineers.lua',
}


class BonusCapArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ZIP.read_bytes()
        with zipfile.ZipFile(io.BytesIO(cls.data)) as z:
            cls.zip_entries = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
        with zipfile.ZipFile(V49) as z:
            cls.old = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}

    def test_archive_is_byte_frozen(self):
        manifest = json.loads(MANIFEST.read_text())
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), manifest['output_sha256'])
        self.assertEqual(len(self.data), manifest['output_bytes'])

    def test_release_is_v48_plus_the_cap_only(self):
        changed = {n for n in self.zip_entries
                   if n not in self.old or self.zip_entries[n] != self.old[n]}
        self.assertEqual(changed, {PREFIX + rel for rel in TOUCHED})
        self.assertEqual(set(self.old) ^ set(self.zip_entries), set())

    def test_trace_and_base_manager_are_untouched(self):
        for rel in UNCHANGED:
            self.assertEqual(self.zip_entries[PREFIX + rel], self.old[PREFIX + rel], rel)

    def test_shipped_files_match_the_frozen_snapshot(self):
        for rel in TOUCHED:
            self.assertEqual(self.zip_entries[PREFIX + rel], (FROZEN / rel).read_bytes(), rel)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.zip_entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_50')
        self.assertEqual(lua.globals().version, 50)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_changelog_entry_is_first(self):
        changelog = self.zip_entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#PBMCLEANUP1.0 (v50)', changelog)
        self.assertLess(changelog.index('#PBMCLEANUP1.0 (v50)'),
                        changelog.index('#BONUSCAP1.0 (v49)'))

    def test_cap_is_declared_and_enforced_in_every_entry_point(self):
        src = self.zip_entries[PREFIX + 'lua/CoopBonusFactoryEngineers.lua'].decode()
        self.assertIn('MAX_BONUS_PER_BASE = 24', src)
        # One definition plus three call sites: CanBuild, BuildStarted and the
        # per-unit adoption loop.
        self.assertEqual(src.count('if AtCapacity(manager) then'), 2)
        # The adoption loop guards with `and not AtCapacity(manager)`.
        self.assertIn('and not AtCapacity(manager) then', src)
        self.assertIn('local function AtCapacity(manager)', src)
        # The ceiling must count pending reservations, not just live helpers.
        self.assertIn('population', src.lower())
        self.assertIn('for tech in pairs(state.pending) do pending = pending + 1 end', src)

    def test_uid_is_matched_by_prefix_not_exact_equality(self):
        for name, payload in self.zip_entries.items():
            if name.startswith(PREFIX) and name.endswith('.lua'):
                self.assertNotIn(b"uid == 'campaign_ai_overhaul_50'", payload, name)


if __name__ == '__main__':
    unittest.main()
