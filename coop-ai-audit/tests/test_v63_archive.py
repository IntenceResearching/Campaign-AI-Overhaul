"""RELEASE1.10 v63 archive gates.

v63 packages the live mod folder after the lobby stock-list dedup fix:
byte-frozen zip, new per-release UID/version, and the shipped
LobbyOptions.lua that normalizes duplicate AIOpts rows before deciding
whether it can return an empty list. The v62 deterministic patrol
rotation ship unchanged.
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
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v63.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v63-archive-manifest.json'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v62.zip'
PREFIX = 'Campaign_AI_Overhaul/'


class V63ArchiveTests(unittest.TestCase):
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
        # This gate only holds while v63 is the live release; the current
        # release's archive test owns the live-folder comparison.
        live_info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        if 'campaign_ai_overhaul_63' not in live_info:
            self.skipTest('live mod folder is a newer release; gate moved there')
        files = sorted(p for p in MOD.rglob('*') if p.is_file())
        self.assertEqual([PREFIX + p.relative_to(MOD).as_posix() for p in files], self.names)
        for path in files:
            self.assertEqual(self.entries[PREFIX + path.relative_to(MOD).as_posix()],
                             path.read_bytes(), path)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_63')
        self.assertEqual(lua.globals().version, 63)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_63', payload, name)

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
        # Nothing else in the shipped mod changed vs the frozen v62 zip.
        with zipfile.ZipFile(BASELINE) as old:
            for name in old.namelist():
                if name in self.manifest['changed_entries']:
                    continue
                self.assertEqual(old.read(name), self.entries[name], name)

    def test_changelog_release_block_is_first(self):
        changelog = self.entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#RELEASE1.10 (v63)', changelog)
        self.assertLess(changelog.index('#RELEASE1.10 (v63)'),
                        changelog.index('#RELEASE1.9 (v62)'))
        self.assertIn('Honest correction to the v61 lobby-duplicate fix',
                      changelog.split('#RELEASE1.9 (v62)')[0])

    def test_lobby_options_ship_the_stock_list_dedup(self):
        lobby = self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        self.assertIn('local function dedupeStockOpts(', lobby)
        self.assertIn('local function noDuplicateKeys(', lobby)
        self.assertIn('pcall(dedupeStockOpts, stockOpts)', lobby)
        self.assertIn('and noDuplicateKeys(stockOpts) then', lobby)
        # v61 contract and the single trace option are still shipped.
        self.assertIn('AIOpts = registeredOpts', lobby)
        self.assertIn('pcall(runGuard)', lobby)
        self.assertIn("key = 'CAIOTraceMode'", lobby)
        self.assertIn("key = 'CoopAttackPressureRevenge'", lobby)
        self.assertNotIn("key = 'CoopAirUnitTrace'", lobby)
        # v62 deterministic patrol rotation is unchanged in this build.
        squads = self.entries[PREFIX + 'lua/CoopDeterministicSquads.lua'].decode()
        self.assertIn('function PatrolChainCandidates(', squads)
        self.assertIn('math.mod(cursor, n) + 1', squads)
        with zipfile.ZipFile(BASELINE) as old:
            self.assertEqual(old.read(PREFIX + 'lua/CoopDeterministicSquads.lua').decode(), squads)


if __name__ == '__main__':
    unittest.main()
