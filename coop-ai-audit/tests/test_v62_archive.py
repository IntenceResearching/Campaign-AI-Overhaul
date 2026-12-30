"""RELEASE1.9 v62 archive gates.

v62 packages the live mod folder after the deterministic native patrol
rotation: byte-frozen zip, new per-release UID/version, and the shipped
CoopDeterministicSquads inventory/rotation that replaces the v54
first-match BasePatrolChain lookup with a sorted round-robin over the
native Scenario.Chains and AM PatrolChains data.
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
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v62.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v62-archive-manifest.json'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v61.zip'
PREFIX = 'Campaign_AI_Overhaul/'


class V62ArchiveTests(unittest.TestCase):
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
        self.assertEqual(sorted(self.manifest['entries']), self.names)
        self.assertEqual(self.names, sorted(self.names))
        self.assertFalse([n for n in self.names if '__pycache__' in n or n.endswith('.pyc')])

    def test_zip_matches_live_mod_folder(self):
        files = sorted(p for p in MOD.rglob('*') if p.is_file())
        self.assertEqual([PREFIX + p.relative_to(MOD).as_posix() for p in files], self.names)
        for path in files:
            self.assertEqual(self.entries[PREFIX + path.relative_to(MOD).as_posix()],
                             path.read_bytes(), path)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_62')
        self.assertEqual(lua.globals().version, 62)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_62', payload, name)

    def test_changed_scope_is_only_the_patrol_rotation_and_metadata(self):
        self.assertEqual(self.manifest['changed_entries'], [
            PREFIX + 'Changelog.md',
            PREFIX + 'lua/CoopDeterministicSquads.lua',
            PREFIX + 'mod_info.lua',
        ])
        self.assertEqual(self.manifest['removed_entries'], [])
        self.assertEqual(self.manifest['baseline_sha256'],
                         hashlib.sha256(BASELINE.read_bytes()).hexdigest())
        with zipfile.ZipFile(BASELINE) as old:
            self.assertEqual(old.namelist(), self.names)
        # Nothing else in the shipped mod changed vs the frozen v61 zip.
        with zipfile.ZipFile(BASELINE) as old:
            for name in old.namelist():
                if name in self.manifest['changed_entries']:
                    continue
                self.assertEqual(old.read(name), self.entries[name], name)

    def test_changelog_release_block_is_first(self):
        changelog = self.entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#RELEASE1.9 (v62)', changelog)
        self.assertLess(changelog.index('#RELEASE1.9 (v62)'),
                        changelog.index('#RELEASE1.8 (v61)'))
        self.assertIn('Deterministic native scenario patrol rotation',
                      changelog.split('#RELEASE1.8 (v61)')[0])

    def test_squads_ship_the_deterministic_native_patrol_rotation(self):
        squads = self.entries[PREFIX + 'lua/CoopDeterministicSquads.lua'].decode()
        # Native stock lookup and the stock patrol dispatcher stay shipped.
        self.assertIn('FindScenarioPatrolChain', squads)
        self.assertIn('BasePatrolChain', squads)
        self.assertIn("'/lua/ScenarioPlatoonAI.lua'", squads)
        self.assertIn('platoon.PlatoonData.PatrolChain = chainName', squads)
        # New inventory / rotation / sim-side cursor.
        self.assertIn('function PatrolChainCandidates(', squads)
        self.assertIn('function PickPatrolChain(', squads)
        self.assertIn('function AdvancePatrolChain(', squads)
        self.assertIn('brain.AttackData.Platoons', squads)
        self.assertIn('PatrolChains', squads)
        self.assertIn('table.sort(names)', squads)
        self.assertIn('math.mod(cursor, n) + 1', squads)
        self.assertIn('chainCursors', squads)
        # No random chain picker in the shipped code (comments may name it).
        code = '\n'.join(line.split('--', 1)[0] for line in squads.splitlines()
                         if line.split('--', 1)[0].strip())
        self.assertNotIn('table.random(', code)
        self.assertNotIn('PatrolChainPickerThread(platoon)', code)
        # v61 lobby fix is still present in this build.
        lobby = self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        self.assertIn('AIOpts = registeredOpts', lobby)
        self.assertIn('key = \'CAIOTraceMode\'', lobby)


if __name__ == '__main__':
    unittest.main()
