"""README1.0 v41 archive gates.

v41 is the published v40 folder ZIP with one documentation change: the shipped
`README.md` stops being the placeholder text of the imported repository and
becomes a real README (what the mod is, an explicit independent-fork statement
with the upstream author, the licence/credit split, the AI disclosure,
installation and compatibility). Metadata moves only in `version`, the changelog
gains the v41 section, and no Lua file or game logic changes.
"""
import hashlib
import importlib.util
import io
import json
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'
V40 = ROOT / 'downloads/Campaign_AI_Overhaul-v40.zip'
V41 = ROOT / 'downloads/Campaign_AI_Overhaul-v41.zip'
FROZEN = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v41'
PREFIX = 'Campaign_AI_Overhaul/'

EXPECTED_V40_SHA = '4e7d1498b81557a88964a7175242c71e49ff9ed17871ae1eb6f08e18be5119ea'


def builder():
    path = ROOT / 'campaign-ai-overhaul-audit/tools/build_readme_archive.py'
    spec = importlib.util.spec_from_file_location('readme_builder', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ReadmeArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = builder()
        cls.result, cls.manifest = cls.module.build()

    def test_baseline_guard(self):
        module = builder()
        with self.assertRaises(SystemExit):
            module.BASE_SHA = '0' * 64
            try:
                module.build()
            finally:
                module.BASE_SHA = EXPECTED_V40_SHA

    def test_published_v40_immutable_and_scope(self):
        self.assertEqual(hashlib.sha256(V40.read_bytes()).hexdigest(), EXPECTED_V40_SHA)
        with zipfile.ZipFile(V40) as old, zipfile.ZipFile(io.BytesIO(self.result)) as new:
            self.assertEqual(set(old.namelist()), set(new.namelist()))
            changed = sorted(n.split('/', 1)[1] for n in new.namelist()
                             if new.read(n) != old.read(n))
            self.assertEqual(changed, ['Changelog.md', 'README.md', 'mod_info.lua'])

    def test_no_lua_entry_changes(self):
        with zipfile.ZipFile(V40) as old, zipfile.ZipFile(io.BytesIO(self.result)) as new:
            for name in old.namelist():
                if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                    self.assertEqual(old.read(name), new.read(name), name)

    def test_metadata_moves_only_the_version(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            meta = new.read(PREFIX + 'mod_info.lua').decode()
        lua = LuaRuntime()
        lua.execute(meta)
        self.assertEqual(lua.globals().version, 41)
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul')
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')
        # Every other field is identical to v40's metadata: only version moved.
        old = LuaRuntime()
        with zipfile.ZipFile(V40) as z:
            old.execute(z.read(PREFIX + 'mod_info.lua').decode())
        for field in ('name', 'uid', 'copyright', 'description', 'author',
                      'selectable', 'enabled', 'exclusive', 'ui_only'):
            self.assertEqual(lua.globals()[field], old.globals()[field], field)

    def test_shipped_readme_is_a_real_readme(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            readme = new.read(PREFIX + 'README.md').decode()
            self.assertEqual(readme, (FROZEN / 'README.md').read_bytes().decode())
        # The imported placeholder identity must be gone.
        self.assertNotIn('FAF-Campaign-Experiments', readme)
        self.assertNotIn('used to test changes/fixes', readme)
        # What the README must say.
        self.assertTrue(readme.startswith('# Campaign AI Overhaul'))
        self.assertIn('independent fork', readme)
        self.assertIn('Dhomie42', readme)
        self.assertIn('maintained', readme)
        self.assertIn('MIT', readme)
        self.assertIn('AI disclosure', readme)
        self.assertIn('Do not run this mod together with the original', readme)
        self.assertIn('remove the old install folder', readme)

    def test_readme_matches_the_frozen_v41_input(self):
        # v41 is immutable: later releases edit the live README, so the shipped
        # entry is compared with the fixture, never with the moving tree.
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            self.assertEqual(new.read(PREFIX + 'README.md'),
                             (FROZEN / 'README.md').read_bytes())

    def test_reproducible_with_manifest(self):
        self.assertEqual(self.result, V41.read_bytes())
        manifest = json.loads(
            (ROOT / 'campaign-ai-overhaul-audit/evidence/readme-archive-manifest.json').read_text())
        self.assertEqual(manifest['output_sha256'],
                         hashlib.sha256(V41.read_bytes()).hexdigest())
        self.assertEqual(manifest['changed_entries'], self.manifest['changed_entries'])
        for name, entry in manifest['entries'].items():
            with zipfile.ZipFile(V41) as z:
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(), entry['output'])

    def test_changelog_documents_the_release(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            changelog = new.read(PREFIX + 'Changelog.md').decode()
        self.assertIn('#README1.0 (v41)', changelog)
        # History is kept: v40 stays documented below the new section.
        self.assertIn('#UIDCLEANUP1.0 (v40)', changelog)
        self.assertLess(changelog.index('#README1.0 (v41)'),
                        changelog.index('#UIDCLEANUP1.0 (v40)'))


if __name__ == '__main__':
    unittest.main()
