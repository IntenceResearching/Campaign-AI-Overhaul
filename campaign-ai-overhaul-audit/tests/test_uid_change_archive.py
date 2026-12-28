"""UIDCHANGE1.0 v35 archive gates: independent mod identity.

The v35 ZIP is the exact published v34 folder repack with one reviewed change:
every shipped entry that carries the inherited UID switches by byte replacement
to the independent UID campaign_ai_overhaul_v34 (mod_info from source with
version 35), plus the Changelog section. Byte replacement keeps all released
behavior, including the attackpressure integration that lives only in the
archive chain. No coop_ai_mod_v21 reference may remain in shipped code or
metadata. Historical v30-v34 archives stay byte-identical.
"""
import hashlib
import importlib.util
import json
import unittest
import zipfile

from lupa import LuaRuntime

from test_structure_auto_upgrade import ROOT, MOD

V35 = ROOT / 'downloads/Campaign_AI_Overhaul-v35.zip'
V34 = ROOT / 'downloads/Campaign_AI_Overhaul-v34.zip'
OLD = b'coop_ai_mod_v21'
NEW = b'campaign_ai_overhaul_v34'

UID_CODE = ['hook/lua/AI/AttackManager.lua', 'hook/lua/AI/OpAI/AirAttacks_EditorFunctions.lua',
            'hook/lua/AI/OpAI/BaseManager.lua', 'hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua',
            'hook/lua/AI/OpAI/BasicLandAttack_EditorFunctions.lua', 'hook/lua/AI/OpAI/GenerateNaval.lua',
            'hook/lua/AI/OpAI/LandAssault_EditorFunctions.lua', 'hook/lua/AI/OpAI/NavalAttacks_EditorFunctions.lua',
            'hook/lua/AI/OpAI/lightairattack_EditorFunctions.lua', 'hook/lua/SimObjectives.lua',
            'hook/lua/aibrains/campaign-ai.lua', 'hook/lua/editor/BaseManagerBuildConditions.lua',
            'hook/lua/sim/units/FactoryUnit.lua', 'hook/lua/sim/units/StructureUnit.lua',
            'lua/CoopBonusFactoryEngineers.lua', 'lua/CoopStructureAutoUpgrade.lua']


class UidChangeArchiveTests(unittest.TestCase):
    def test_builder_reproducible_and_rejects_wrong_baseline(self):
        spec = importlib.util.spec_from_file_location(
            'uid_builder', ROOT / 'campaign-ai-overhaul-audit/tools/build_uid_change_archive.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        output, manifest = builder.build(builder.BASELINE.read_bytes())
        self.assertEqual(output, V35.read_bytes())
        self.assertEqual(
            manifest,
            json.loads((ROOT / 'campaign-ai-overhaul-audit/evidence/uid-change-archive-manifest.json').read_text()))
        with self.assertRaises(ValueError):
            builder.build(b'wrong baseline')

    def test_scope_is_uid_swap_plus_changelog_with_exact_byte_replacement(self):
        with zipfile.ZipFile(V35) as new, zipfile.ZipFile(V34) as old:
            self.assertEqual(set(new.namelist()), set(old.namelist()))
            self.assertTrue(all(n.startswith('Campaign_AI_Overhaul/') for n in new.namelist()))
            changed = sorted(n for n in new.namelist() if new.read(n) != old.read(n))
            self.assertEqual([c.split('/', 1)[1] for c in changed],
                             sorted(['Changelog.md', 'mod_info.lua'] + UID_CODE))
            for file in UID_CODE:
                self.assertEqual(new.read('Campaign_AI_Overhaul/' + file),
                                 old.read('Campaign_AI_Overhaul/' + file).replace(OLD, NEW), file)
            self.assertEqual(new.read('Campaign_AI_Overhaul/mod_info.lua'),
                             (ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v35/mod_info.lua').read_bytes())

    def test_shipped_mod_has_no_old_uid_left(self):
        # Documentation may name the legacy UID; the shipped code may not.
        with zipfile.ZipFile(V35) as z:
            for name in z.namelist():
                if name.endswith('Changelog.md'):
                    continue
                self.assertNotIn(OLD, z.read(name), name)

    def test_metadata_keeps_identity_and_requested_credits(self):
        with zipfile.ZipFile(V35) as z:
            lua = LuaRuntime()
            lua.execute(z.read('Campaign_AI_Overhaul/mod_info.lua').decode())
            self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_v34')
            self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')
            self.assertEqual(lua.globals().version, 35)
            self.assertTrue(lua.globals().description.isascii())
            for text in ['Dhomie42', 'power526 (Discord) / MacJoystick (FAF)', 'AI tools']:
                self.assertIn(text, lua.globals().description)

    def test_published_archives_v30_to_v34_are_immutable(self):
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
        }
        for name, expect in pinned.items():
            with self.subTest(name=name):
                self.assertEqual(
                    hashlib.sha256((ROOT / 'downloads' / name).read_bytes()).hexdigest(), expect)


if __name__ == '__main__':
    unittest.main()
