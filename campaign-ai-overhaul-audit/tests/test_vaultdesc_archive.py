"""VAULTDESC1.0 + STRUCTUREFACTORYSKIP1.1 v39 archive gates.

v39 is the exact published v38 folder ZIP with two reviewed changes: the
non-factory auto-upgrade module stops latching on factory upgrades
(game_28250996) and the description is rewritten to the FAF vault rules
(description of the content first, visible AI-assistance disclosure, full
attribution, no version in the name). Published v30-v38 archives stay
byte-identical.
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
V38 = ROOT / 'downloads/Campaign_AI_Overhaul-v38.zip'
V39 = ROOT / 'downloads/Campaign_AI_Overhaul-v39.zip'
FROZEN = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v39'

EXPECTED_V38_SHA = 'f95abd408d3210e145fa42d80b512e9e45511c9a98e310f1287714a06af2205c'

VAULT_RULES = 'https://wiki.faforever.com/en/Development/Vault/Rules'


def builder():
    path = ROOT / 'campaign-ai-overhaul-audit/tools/build_vaultdesc_archive.py'
    spec = importlib.util.spec_from_file_location('vaultdesc_builder', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class VaultDescArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = builder()
        cls.result, cls.manifest = cls.module.build()

    def test_baseline_guard(self):
        module = builder()
        with self.assertRaises(SystemExit):
            module.EXPECTED_BASE_SHA = '0' * 64
            try:
                module.build()
            finally:
                module.EXPECTED_BASE_SHA = EXPECTED_V38_SHA

    def test_scope_and_published_v38_immutable(self):
        self.assertEqual(hashlib.sha256(V38.read_bytes()).hexdigest(), EXPECTED_V38_SHA)
        with zipfile.ZipFile(V38) as old, zipfile.ZipFile(io.BytesIO(self.result)) as new:
            self.assertEqual(set(old.namelist()), set(new.namelist()))
            changed = sorted(n.split('/', 1)[1] for n in new.namelist()
                             if new.read(n) != old.read(n))
            self.assertEqual(changed, ['Changelog.md', 'lua/CoopStructureAutoUpgrade.lua',
                                       'mod_info.lua'])

    def test_reproducible_and_manifest(self):
        self.assertEqual(self.result, V39.read_bytes())
        manifest = json.loads(
            (ROOT / 'campaign-ai-overhaul-audit/evidence/vaultdesc-archive-manifest.json').read_text())
        self.assertEqual(manifest['output_sha256'],
                         hashlib.sha256(V39.read_bytes()).hexdigest())
        self.assertEqual(self.manifest['changed_entries'], manifest['changed_entries'])

    def test_name_and_description_follow_vault_rules(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            meta = new.read('Campaign_AI_Overhaul/mod_info.lua').decode()
            self.assertIn('version = 39', meta)
            lua = LuaRuntime()
            lua.execute(meta)
            name = lua.globals().name
            description = lua.globals().description
            # Naming: no version in the name (vault meta requirement).
            self.assertEqual(name, 'Campaign AI Overhaul')
            self.assertFalse(any(ch.isdigit() for ch in name))
            self.assertTrue(description.isascii())
            # The description describes the content, not a shopping list of gaps.
            self.assertTrue(description.startswith(
                'Campaign AI Overhaul improves the AI of cooperative campaign missions'))
            # AI generated or assisted content must be visibly disclosed.
            self.assertIn('AI disclosure: this fork was produced with extensive AI assistance',
                          description)
            # Full attribution of the original mod, contributors and included content.
            for text in ['It is a fork of the original Coop AI Adjustments by Dhomie42',
                         'Dhomie42 (Grandpa Sawyer)',
                         'keeps that mod\'s MIT License for the fork\'s own code',
                         'Gas Powered Games / FAF',
                         'power526 (Discord) / MacJoystick (FAF)']:
                self.assertIn(text, description)
            # The fork must not claim a license over the hooked FAF/GPG files.
            self.assertNotIn('follows the same MIT License', description)
            # Temporary test markers must not leak into vault metadata.
            self.assertNotIn('TEST', description)
            self.assertNotIn('v39', description)
            self.assertNotIn('v38', description)
            # Compatibility warning is kept, at the end.
            self.assertIn('WARNING - do not enable this mod together with the original',
                          description)
            self.assertIn('conflicts = { "coop_ai_mod_v21" }', meta)

    def test_fix_ships_in_the_archive_and_matches_frozen_v39_input(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            shipped = new.read('Campaign_AI_Overhaul/lua/CoopStructureAutoUpgrade.lua')
            # v39 is immutable: it is compared with its own frozen fixture, not
            # with the live tree (v40 changed the UID identifier in the module).
            self.assertEqual(shipped, (FROZEN / 'CoopStructureAutoUpgrade.lua').read_bytes())
            source = shipped.decode()
            # Factory upgrades must not latch the non-factory pass any more.
            self.assertIn('and not EntityCategoryContains(categories.FACTORY, unit) then', source)
            self.assertIn('scan.upgrading = (scan.upgrading or 0) + 1', source)

    def test_changelog_documents_both_sections(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            changelog = new.read('Campaign_AI_Overhaul/Changelog.md').decode()
            self.assertIn('#VAULTDESC1.0 (v39)', changelog)
            self.assertIn('#STRUCTUREFACTORYSKIP1.1 (v39)', changelog)
            self.assertIn('#CONFLICTWARN1.0 TEST (v38)', changelog)
            self.assertIn('Not the cause: mass shortage', changelog)


if __name__ == '__main__':
    unittest.main()
