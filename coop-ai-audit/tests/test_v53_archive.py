"""RELEASE1.0 v53 archive gates.

v53 packages the live mod folder after the revenge fixes: it must be
byte-identical to the folder, carry the new per-release UID/version,
keep the prefix UID self-lookup (no exact matches anywhere else), and
ship the deterministic-squad and base-reclaim modules including the
transport-assisted seed delivery.
"""
import hashlib
import io
import json
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v53.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v53-archive-manifest.json'
PREFIX = 'Campaign_AI_Overhaul/'


class V53ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ZIP.read_bytes()
        with zipfile.ZipFile(io.BytesIO(cls.data)) as z:
            cls.names = z.namelist()
            cls.entries = {n: z.read(n) for n in cls.names if not n.endswith('/')}
        cls.manifest = json.loads(MANIFEST.read_text())

    def test_archive_is_byte_frozen(self):
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), self.manifest['output_sha256'])
        self.assertEqual(len(self.data), self.manifest['output_bytes'])
        for name, payload in self.entries.items():
            self.assertEqual(hashlib.sha256(payload).hexdigest(),
                             self.manifest['entries'][name]['output'], name)

    def test_entries_match_manifest(self):
        # v53 is superseded by v54; the live folder has moved on, so this
        # archive is verified against its own manifest only.
        self.assertEqual(sorted(self.entries), sorted(self.manifest['entries']))
        self.assertEqual(self.names, sorted(self.names))
        self.assertFalse([n for n in self.names if '__pycache__' in n or n.endswith('.pyc')])

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_53')
        self.assertEqual(lua.globals().version, 53)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_53', payload, name)
                self.assertNotIn(b"uid == 'campaign_ai_overhaul", payload, name)

    def test_changelog_release_block_is_first(self):
        changelog = self.entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#RELEASE1.0 (v53)', changelog)
        self.assertLess(changelog.index('#RELEASE1.0 (v53)'),
                        changelog.index('#BASERECLAIM1.0'))

    def test_new_modules_ship(self):
        for rel in ('lua/CoopBaseReclaim.lua', 'lua/CoopDeterministicSquads.lua',
                    'lua/CoopRevengeBuilder.lua', 'lua/CoopRevengePolicy.lua'):
            self.assertIn(PREFIX + rel, self.entries, rel)

    def test_transport_seed_delivery_ships(self):
        reclaim = self.entries[PREFIX + 'lua/CoopBaseReclaim.lua'].decode()
        self.assertIn('SendPlatoonWithTransports', reclaim)
        self.assertIn('TRANSPORT_THRESHOLD_SECONDS = 120', reclaim)
        self.assertIn('seed_transport_try', reclaim)
        bonus = self.entries[PREFIX + 'lua/CoopBonusFactoryEngineers.lua'].decode()
        self.assertIn('function BorrowSeedHelper(brain, excludeBaseName, nearPos)', bonus)


if __name__ == '__main__':
    unittest.main()
