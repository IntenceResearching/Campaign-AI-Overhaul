"""CREDITS1.0 v36 archive gates: lobby author and fork notice metadata.

The v36 ZIP is the exact published v35 folder repack with one reviewed change:
mod_info shows MacJoystick as the author and the description opens with a fork
notice naming the original Coop AI Adjustments by Dhomie42 while keeping all
existing credits. Game logic is byte-identical to v35. Historical v30-v35
archives stay byte-identical.
"""
import hashlib
import importlib.util
import json
import unittest
import zipfile

from lupa import LuaRuntime

from test_structure_auto_upgrade import ROOT, MOD

V36 = ROOT / 'downloads/Campaign_AI_Overhaul-v36.zip'
V35 = ROOT / 'downloads/Campaign_AI_Overhaul-v35.zip'


class CreditsArchiveTests(unittest.TestCase):
    def test_builder_reproducible_and_rejects_wrong_baseline(self):
        spec = importlib.util.spec_from_file_location(
            'credits_builder', ROOT / 'campaign-ai-overhaul-audit/tools/build_credits_archive.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        output, manifest = builder.build(builder.BASELINE.read_bytes())
        self.assertEqual(output, V36.read_bytes())
        self.assertEqual(
            manifest,
            json.loads((ROOT / 'campaign-ai-overhaul-audit/evidence/credits-archive-manifest.json').read_text()))
        with self.assertRaises(ValueError):
            builder.build(b'wrong baseline')

    def test_scope_is_metadata_only(self):
        with zipfile.ZipFile(V36) as new, zipfile.ZipFile(V35) as old:
            self.assertEqual(set(new.namelist()), set(old.namelist()))
            changed = sorted(n for n in new.namelist() if new.read(n) != old.read(n))
            self.assertEqual([c.split('/', 1)[1] for c in changed],
                             ['Changelog.md', 'mod_info.lua'])
            # v36 is frozen: pin its metadata instead of tracking the live tree,
            # which continues past v36 in later release tests.
            meta = new.read('Campaign_AI_Overhaul/mod_info.lua').decode()
            self.assertIn('version = 36', meta)
            self.assertIn('author = "MacJoystick"', meta)
            self.assertIn('Fork of the original Coop AI Adjustments by Dhomie42.', meta)

    def test_metadata_shows_author_and_keeps_requested_credits(self):
        with zipfile.ZipFile(V36) as z:
            lua = LuaRuntime()
            lua.execute(z.read('Campaign_AI_Overhaul/mod_info.lua').decode())
            self.assertEqual(lua.globals().author, 'MacJoystick')
            self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_v34')
            self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')
            self.assertEqual(lua.globals().version, 36)
            description = lua.globals().description
            self.assertTrue(description.isascii())
            self.assertTrue(description.startswith(
                'Fork of the original Coop AI Adjustments by Dhomie42. '))
            for text in ['Dhomie42', 'power526 (Discord) / MacJoystick (FAF)', 'AI tools']:
                self.assertIn(text, description)

    def test_published_archives_v30_to_v35_are_immutable(self):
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
            'Campaign_AI_Overhaul-v34.zip':
                '822921ea33b498770d592c1e463102387e74dd86f90d5c7c87fe90f94981bc3b',
            'Campaign_AI_Overhaul-v35.zip':
                '94bdd36e99daf3019dd66dc2572f19b2cb8323efe79cd69f2636792f0a9fb175',
        }
        for name, expect in pinned.items():
            with self.subTest(name=name):
                self.assertEqual(
                    hashlib.sha256((ROOT / 'downloads' / name).read_bytes()).hexdigest(), expect)


if __name__ == '__main__':
    unittest.main()
