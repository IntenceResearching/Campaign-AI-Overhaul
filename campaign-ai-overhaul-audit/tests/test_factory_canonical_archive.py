"""FACTORYUPGRADE1.0 v34 archive gates: reviewed factory canonical fallback scope.

The v34 ZIP is the exact published v33 folder repack plus four reviewed entries:
the factory canonical upgrade fallback, the failsafe warning unit blueprint
instrumentation, mod_info and Changelog. Historical v30-v33 archives stay
byte-identical; live parity covers the two changed logic files and metadata.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest
import zipfile

from lupa import LuaRuntime

from test_structure_auto_upgrade import ROOT, MOD

V34 = ROOT / 'downloads/Campaign_AI_Overhaul-v34.zip'
V33 = ROOT / 'downloads/Campaign_AI_Overhaul-v33.zip'


class FactoryCanonicalArchiveTests(unittest.TestCase):
    def test_builder_reproducible_and_rejects_wrong_baseline(self):
        spec = importlib.util.spec_from_file_location(
            'factory_builder', ROOT / 'campaign-ai-overhaul-audit/tools/build_factory_canonical_archive.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        output, manifest = builder.build(builder.BASELINE.read_bytes())
        self.assertEqual(output, V34.read_bytes())
        self.assertEqual(
            manifest,
            json.loads((ROOT / 'campaign-ai-overhaul-audit/evidence/factory-canonical-archive-manifest.json').read_text()))
        with self.assertRaises(ValueError):
            builder.build(b'wrong baseline')

    def test_scope_is_exactly_four_reviewed_entries_with_live_parity(self):
        # Historical parity: the v34 archive matches its frozen release inputs
        # (v35 changes the UID inside every active-mod lookup). Live parity for
        # the changed files follows in the v35 archive tests.
        fixtures = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v34'
        with zipfile.ZipFile(V34) as new, zipfile.ZipFile(V33) as old:
            self.assertEqual(set(new.namelist()), set(old.namelist()))
            self.assertTrue(all(n.startswith('Campaign_AI_Overhaul/') for n in new.namelist()))
            changed = sorted(n for n in new.namelist() if new.read(n) != old.read(n))
            self.assertEqual([c.split('/', 1)[1] for c in changed],
                             ['Changelog.md', 'hook/lua/AI/OpAI/BaseManager.lua',
                              'lua/CoopBonusFactoryEngineers.lua', 'mod_info.lua'])
            for file in ['lua/CoopBonusFactoryEngineers.lua', 'hook/lua/AI/OpAI/BaseManager.lua',
                         'mod_info.lua']:
                self.assertEqual(new.read('Campaign_AI_Overhaul/' + file),
                                 (fixtures / Path(file).name).read_bytes(), file)

    def test_metadata_keeps_requested_identity(self):
        with zipfile.ZipFile(V34) as z:
            lua = LuaRuntime()
            lua.execute(z.read('Campaign_AI_Overhaul/mod_info.lua').decode())
            self.assertEqual(lua.globals().uid, 'coop_ai_mod_v21')
            self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')
            self.assertEqual(lua.globals().version, 34)
            self.assertTrue(lua.globals().description.isascii())
            for text in ['Dhomie42', 'power526 (Discord) / MacJoystick (FAF)', 'AI tools']:
                self.assertIn(text, lua.globals().description)

    def test_published_archives_v30_to_v33_are_immutable(self):
        pinned = {
            'Campaign_AI_Overhaul-bonus-factory-engineers-test.zip':
                '667696322d474ae017a5cfb2579acc30198b447841d86d97fb1a85c01e78222e',
            'Campaign_AI_Overhaul-bonus-guard-loans-test.zip':
                '14af49e0aba2d2b5a697762f6f0bcf938fe7f24447e1bcbe0b7b5d1af0c10a09',
            'Campaign_AI_Overhaul-structure-upgrades-test.zip':
                '64f50bf14dbaf5921d8716df0d94754e7eec88a763c4f48a0a26f9d0732aa15f',
            'Campaign_AI_Overhaul-v33-structure-admission-test.zip':
                'e738db4124e22c8d0510c430372f3edd1e7995a66dd83855290015d31e742641',
            'Campaign_AI_Overhaul-v33.zip':
                'e317d327b31485468a490b3a9b76aa54ce8816b2a6ba4f591e70c862b364c1aa',
        }
        for name, expect in pinned.items():
            with self.subTest(name=name):
                self.assertEqual(
                    hashlib.sha256((ROOT / 'downloads' / name).read_bytes()).hexdigest(), expect)


if __name__ == '__main__':
    unittest.main()
