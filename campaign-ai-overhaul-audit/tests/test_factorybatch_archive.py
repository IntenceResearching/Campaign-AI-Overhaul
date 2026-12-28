"""FACTORYBATCH1.0 v47 archive gates.

v47 is the first release since v43 to ship gameplay, so the gates check that it
is exactly v43 plus the four intended changes and nothing else - a release that
silently drops or adds a file is worse than no release.
"""
import hashlib
import io
import json
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
ZIP = ROOT / 'downloads/Campaign_AI_Overhaul-v47.zip'
V43 = ROOT / 'downloads/Campaign_AI_Overhaul-v43.zip'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit/evidence/factorybatch-archive-manifest.json'
FROZEN = ROOT / 'campaign-ai-overhaul-audit/fixtures/factorybatch1.0'
PREFIX = 'Campaign_AI_Overhaul/'
TOUCHED = {
    'Changelog.md',
    'hook/lua/AI/OpAI/BaseManager.lua',
    'hook/lua/aibrains/campaign-ai.lua',
    'lua/AI/LobbyOptions/LobbyOptions.lua',
    'lua/CoopBonusFactoryEngineers.lua',
    'mod_info.lua',
}
ADDED = {'lua/CoopAirUnitTrace.lua', 'lua/CoopProductionTrace.lua'}


class FactoryBatchArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ZIP.read_bytes()
        with zipfile.ZipFile(io.BytesIO(cls.data)) as z:
            cls.zip_entries = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
        with zipfile.ZipFile(V43) as z:
            cls.old = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}

    def test_archive_is_byte_frozen(self):
        manifest = json.loads(MANIFEST.read_text())
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), manifest['output_sha256'])
        self.assertEqual(len(self.data), manifest['output_bytes'])

    def test_release_is_v43_plus_the_intended_changes_only(self):
        changed = {n for n in self.zip_entries
                   if n not in self.old or self.zip_entries[n] != self.old[n]}
        self.assertEqual(changed, {PREFIX + rel for rel in TOUCHED | ADDED})
        self.assertEqual(set(self.old) - set(self.zip_entries), set())

    def test_shipped_files_match_the_frozen_snapshot(self):
        for rel in TOUCHED | ADDED:
            self.assertEqual(self.zip_entries[PREFIX + rel], (FROZEN / rel).read_bytes(), rel)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.zip_entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_47')
        self.assertEqual(lua.globals().version, 47)

    def test_marked_as_a_release_not_a_test_build(self):
        meta = self.zip_entries[PREFIX + 'mod_info.lua'].decode()
        self.assertNotIn('TEST', meta)
        self.assertNotIn('[PRODTRACE', meta)

    def test_changelog_has_the_factory_batch_entry(self):
        changelog = self.zip_entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#FACTORYBATCH1.0 (v47)', changelog)
        # Newest first: the v47 entry must precede every older one.
        self.assertLess(changelog.index('#FACTORYBATCH1.0 (v47)'),
                        changelog.index('#PRODTRACE1.1 (v46)'))

    def test_bonus_template_orders_per_factory_and_ignores_the_limit_option(self):
        # The template is static; PBM rewrites the size per order from the
        # factories that can build the engineer. A T2/T3 factory must therefore be
        # able to serve a T1 order without the template knowing about options.
        base = self.zip_entries[PREFIX + 'hook/lua/AI/OpAI/BaseManager.lua'].decode()
        self.assertIn('copy[3][2] = -1', base)
        self.assertNotIn('CreateSingleBonusEngineerTemplate', base)

    def test_batch_adoption_accepts_more_than_one_unit(self):
        bonus = self.zip_entries[PREFIX + 'lua/CoopBonusFactoryEngineers.lua'].decode()
        self.assertNotIn('table.getn(units) ~= 1', bonus)
        self.assertIn('adopted', bonus)
        self.assertIn('claimed', bonus)

    def test_uid_is_matched_by_prefix_not_exact_equality(self):
        for name, payload in self.zip_entries.items():
            if name.startswith(PREFIX) and name.endswith('.lua'):
                self.assertNotIn(b"uid == 'campaign_ai_overhaul_47'", payload, name)


if __name__ == '__main__':
    unittest.main()
