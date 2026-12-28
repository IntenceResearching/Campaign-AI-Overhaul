"""UIDCLEANUP1.0 v40 archive gates: version-free mod UID.

v40 is the exact published v39 folder ZIP with one identifier change:
`campaign_ai_overhaul_v34` -> `campaign_ai_overhaul`, so no release has to touch
code references again. Every code entry shrinks by exactly the suffix length per
replacement, metadata and changelog come from the live tree, and the published
v30-v39 archives stay byte-identical.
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
V39 = ROOT / 'downloads/Campaign_AI_Overhaul-v39.zip'
V40 = ROOT / 'downloads/Campaign_AI_Overhaul-v40.zip'

EXPECTED_V39_SHA = 'f542b1d06420d4267f8dcc9bd978e3683208f5276901ebc78e66a0a154296c2c'
OLD_UID = 'campaign_ai_overhaul_v34'
NEW_UID = 'campaign_ai_overhaul'
PREFIX = 'Campaign_AI_Overhaul/'


FROZEN = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v40'


def builder():
    path = ROOT / 'campaign-ai-overhaul-audit/tools/build_uidcleanup_archive.py'
    spec = importlib.util.spec_from_file_location('uidcleanup_builder', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class UidCleanupArchiveTests(unittest.TestCase):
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
                module.BASE_SHA = EXPECTED_V39_SHA

    def test_published_v39_immutable_and_scope(self):
        self.assertEqual(hashlib.sha256(V39.read_bytes()).hexdigest(), EXPECTED_V39_SHA)
        with zipfile.ZipFile(V39) as old, zipfile.ZipFile(io.BytesIO(self.result)) as new:
            self.assertEqual(set(old.namelist()), set(new.namelist()))
            changed = sorted(n.split('/', 1)[1] for n in new.namelist()
                             if new.read(n) != old.read(n))
            expected = sorted(self.manifest['uid_code_entries'] +
                              ['Changelog.md', 'mod_info.lua'])
            self.assertEqual(changed, expected)

    def test_change_is_the_identifier_only(self):
        # Each patched entry is the v39 bytes with one identifier swap.
        with zipfile.ZipFile(V39) as old, zipfile.ZipFile(io.BytesIO(self.result)) as new:
            for rel in self.manifest['uid_code_entries']:
                name = PREFIX + rel
                self.assertEqual(new.read(name),
                                 old.read(name).replace(OLD_UID.encode(), NEW_UID.encode()), rel)
                self.assertNotIn(OLD_UID.encode(), new.read(name), rel)
            # v40 is immutable: its own fixture, not the live tree (v43 changed the
            # identifier matcher in every module).
            self.assertEqual(new.read(PREFIX + 'lua/CoopStructureAutoUpgrade.lua'),
                             (FROZEN / 'CoopStructureAutoUpgrade.lua').read_bytes())

    def test_no_versioned_uid_survives_in_shipped_code(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            offenders = []
            for name in new.namelist():
                if not name.endswith(('.lua', '.md')):
                    continue
                text = new.read(name).decode('utf-8', 'replace')
                if OLD_UID in text and name != PREFIX + 'Changelog.md':
                    offenders.append(name)
            self.assertEqual(offenders, [])

    def test_metadata_and_every_self_lookup_use_the_new_uid(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            meta = new.read(PREFIX + 'mod_info.lua').decode()
            lua = LuaRuntime()
            lua.execute(meta)
            self.assertEqual(lua.globals().uid, NEW_UID)
            self.assertEqual(lua.globals().version, 40)
            self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')
            # The original mod uid stays declared as the conflict.
            self.assertIn('conflicts = { "coop_ai_mod_v21" }', meta)
            lookups = 0
            for name in new.namelist():
                if name.endswith('.lua'):
                    text = new.read(name).decode('utf-8', 'replace')
                    lookups += text.count("uid == '" + NEW_UID + "'")
            self.assertEqual(lookups, 20)  # same number of self-lookups as v39

    def test_reproducible_with_manifest(self):
        self.assertEqual(self.result, V40.read_bytes())
        manifest = json.loads(
            (ROOT / 'campaign-ai-overhaul-audit/evidence/uidcleanup-archive-manifest.json').read_text())
        self.assertEqual(manifest['output_sha256'],
                         hashlib.sha256(V40.read_bytes()).hexdigest())
        self.assertEqual(manifest['uid'], NEW_UID)
        self.assertEqual(manifest['changed_entries'], self.manifest['changed_entries'])

    def test_changelog_documents_the_cleanup(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            changelog = new.read(PREFIX + 'Changelog.md').decode()
            self.assertIn('#UIDCLEANUP1.0 (v40)', changelog)
            self.assertIn(OLD_UID + '` to `' + NEW_UID, changelog)
            self.assertIn('#VAULTDESC1.0 (v39)', changelog)


if __name__ == '__main__':
    unittest.main()
