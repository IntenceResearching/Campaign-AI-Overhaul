"""LICENSENOTICE1.0 v42 archive gates.

v42 is a copyright-notice release: the shipped `LICENSE` keeps its single MIT
body but credits both holders - Dhomie (2023, original Coop AI Adjustments) and
Editor+ (2026, fork changes) - the mod description says the same, and the root
`LICENSE` of the repository is byte-identical to the shipped one. That is one
licence with two holders, not a second licence and not a licence choice. No Lua
file, no game logic, no UID change.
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
V41 = ROOT / 'downloads/Campaign_AI_Overhaul-v41.zip'
V42 = ROOT / 'downloads/Campaign_AI_Overhaul-v42.zip'
FROZEN = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v42'
PREFIX = 'Campaign_AI_Overhaul/'

EXPECTED_V41_SHA = '91e3b6bdcd4a927c6d4cf1d01560033b8c5b334b71f847ad8ae55ec0af62c5bf'
ORIGINAL = 'Copyright (c) 2023 Dhomie (original Coop AI Adjustments)'
FORK = 'Copyright (c) 2026 Editor+ (fork changes)'


def builder():
    path = ROOT / 'campaign-ai-overhaul-audit/tools/build_licensenotice_archive.py'
    spec = importlib.util.spec_from_file_location('licensenotice_builder', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LicenseNoticeArchiveTests(unittest.TestCase):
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
                module.BASE_SHA = EXPECTED_V41_SHA

    def test_published_v41_immutable_and_scope(self):
        self.assertEqual(hashlib.sha256(V41.read_bytes()).hexdigest(), EXPECTED_V41_SHA)
        with zipfile.ZipFile(V41) as old, zipfile.ZipFile(io.BytesIO(self.result)) as new:
            self.assertEqual(set(old.namelist()), set(new.namelist()))
            changed = sorted(n.split('/', 1)[1] for n in new.namelist()
                             if new.read(n) != old.read(n))
            self.assertEqual(changed, ['Changelog.md', 'LICENSE', 'mod_info.lua'])

    def test_no_lua_entry_changes(self):
        with zipfile.ZipFile(V41) as old, zipfile.ZipFile(io.BytesIO(self.result)) as new:
            for name in old.namelist():
                if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                    self.assertEqual(old.read(name), new.read(name), name)

    def test_one_licence_two_holders(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            licence = new.read(PREFIX + 'LICENSE').decode()
        lines = licence.splitlines()
        # Single MIT body, no second grant, no "or" choice between licences.
        self.assertEqual(lines[0], 'MIT License')
        self.assertEqual(licence.count('Permission is hereby granted'), 1)
        self.assertEqual(licence.count('THE SOFTWARE IS PROVIDED'), 1)
        self.assertLess(len(lines), 30)
        # Both holders, original credited first.
        self.assertIn(ORIGINAL, lines)
        self.assertIn(FORK, lines)
        self.assertLess(lines.index(ORIGINAL), lines.index(FORK))
        # The old single-holder line must not survive next to the new ones.
        self.assertNotIn('Copyright (c) 2023 Dhomie\n', licence)
        self.assertEqual(licence.count('Copyright (c) 2023 Dhomie'), 1)
        self.assertEqual(licence.count('Copyright (c) 2026'), 1)

    def test_license_matches_fixture_and_repository_root(self):
        shipped = (FROZEN / 'LICENSE').read_bytes()
        self.assertEqual((MOD / 'LICENSE').read_bytes(), shipped)
        self.assertEqual((ROOT / 'LICENSE').read_bytes(), shipped)
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            self.assertEqual(new.read(PREFIX + 'LICENSE'), shipped)

    def test_metadata_moves_only_the_version_and_the_description(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            meta = new.read(PREFIX + 'mod_info.lua').decode()
        lua = LuaRuntime()
        lua.execute(meta)
        self.assertEqual(lua.globals().version, 42)
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul')
        description = lua.globals().description
        self.assertIn('Copyright (c) 2026 Editor+', description)
        self.assertIn('MIT License', description)
        self.assertTrue(description.isascii())
        # The description must not claim a second licence either.
        self.assertNotIn('dual', description.lower())
        # v42 is immutable: compare with its own fixture, not the moving tree.
        live = LuaRuntime()
        live.execute((ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v42/mod_info.lua').read_text())
        for field in ('name', 'uid', 'copyright', 'author', 'selectable',
                      'enabled', 'exclusive', 'ui_only'):
            self.assertEqual(lua.globals()[field], live.globals()[field], field)

    def test_reproducible_with_manifest(self):
        self.assertEqual(self.result, V42.read_bytes())
        manifest = json.loads(
            (ROOT / 'campaign-ai-overhaul-audit/evidence/licensenotice-archive-manifest.json').read_text())
        self.assertEqual(manifest['output_sha256'],
                         hashlib.sha256(V42.read_bytes()).hexdigest())
        self.assertEqual(manifest['changed_entries'], self.manifest['changed_entries'])
        self.assertEqual(manifest['license_holders'], [ORIGINAL, FORK])
        for name, entry in manifest['entries'].items():
            with zipfile.ZipFile(V42) as z:
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(), entry['output'])

    def test_changelog_documents_the_release(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            changelog = new.read(PREFIX + 'Changelog.md').decode()
        self.assertIn('#LICENSENOTICE1.0 (v42)', changelog)
        self.assertIn('#README1.0 (v41)', changelog)
        self.assertLess(changelog.index('#LICENSENOTICE1.0 (v42)'),
                        changelog.index('#README1.0 (v41)'))


if __name__ == '__main__':
    unittest.main()
