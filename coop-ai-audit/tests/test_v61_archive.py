"""RELEASE1.8 v61 archive gates.

v61 packages the live mod folder after the lobby-options duplicate fix:
byte-frozen zip, new per-release UID/version, and the option file that
registers into the stock list with its own key dedup instead of guessing
whether a previous import already registered the options.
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
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v61.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v61-archive-manifest.json'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v60.zip'
PREFIX = 'Campaign_AI_Overhaul/'


class V61ArchiveTests(unittest.TestCase):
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
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_61')
        self.assertEqual(lua.globals().version, 61)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_61', payload, name)

    def test_changed_scope_is_only_the_lobby_fix_and_metadata(self):
        self.assertEqual(self.manifest['changed_entries'], [
            PREFIX + 'Changelog.md',
            PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua',
            PREFIX + 'mod_info.lua',
        ])
        self.assertEqual(self.manifest['removed_entries'], [])
        self.assertEqual(self.manifest['baseline_sha256'],
                         hashlib.sha256(BASELINE.read_bytes()).hexdigest())
        with zipfile.ZipFile(BASELINE) as old:
            self.assertEqual(old.namelist(), self.names)

    def test_changelog_release_block_is_first(self):
        changelog = self.entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#RELEASE1.8 (v61)', changelog)
        self.assertLess(changelog.index('#RELEASE1.8 (v61)'),
                        changelog.index('#RELEASE1.7 (v60)'))
        self.assertIn('Revenge batches', changelog.split('#RELEASE1.7 (v60)')[0])

    def test_lobby_options_ship_the_direct_registration(self):
        lobby = self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        self.assertIn("'/lua/ui/lobby/lobbyOptions.lua'", lobby)
        self.assertIn("'/lua/ui/lobby/lobbyoptions.lua'", lobby)
        self.assertIn('AIOpts = registeredOpts', lobby)
        self.assertIn('pcall(runGuard)', lobby)
        self.assertIn('local function hasKey(stockOpts, key)', lobby)
        self.assertIn('local function allKeysPresent(stockOpts)', lobby)
        self.assertIn('table.insert(stockOpts, option)', lobby)
        self.assertIn('key = \'CAIOTraceMode\'', lobby)
        self.assertIn("key = 'CoopAttackPressureRevenge'", lobby)
        self.assertNotIn("key = 'CoopAirUnitTrace'", lobby)
        # Legacy register-once guard used the stock list only as a marker:
        # v61 must merge into it instead.
        self.assertIn('if okList and type(stockOpts) == \'table\' then', lobby)
        self.assertNotIn('if type(option) == \'table\' and seenKeys[option.key] then\n                    return true', lobby)


if __name__ == '__main__':
    unittest.main()
