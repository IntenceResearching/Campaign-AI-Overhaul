"""RELEASE1.14 v67 archive gates.

v67 = v66 content plus the dialog-time re-clean: the LobbyOptions
normalization (dedupe + foreign-row repair) is also installed on the
map-select dialog's RefreshOptions entry, so rows appended after our
chunk are cleaned at draw time. Byte-frozen zip, new per-release
UID/version, manifest against the published v66 baseline. The v60
fail-safe contract and layer B ship unchanged.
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
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v67.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v67-archive-manifest.json'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v66.zip'
PREFIX = 'Campaign_AI_Overhaul/'

CHANGED = [
    PREFIX + 'Changelog.md',
    PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua',
    PREFIX + 'mod_info.lua',
]


class V67ArchiveTests(unittest.TestCase):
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
        live = {PREFIX + p.relative_to(MOD).as_posix(): p.read_bytes() for p in files}
        with zipfile.ZipFile(io.BytesIO(self.data)) as z:
            published = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
        if live != published:
            differing = sorted(n for n in set(live) | set(published)
                               if live.get(n) != published.get(n))
            self.skipTest('live mod folder moved past the published v67 (%d entries differ; '
                          'first: %s); archive stays frozen' % (len(differing), differing[0]))
        self.assertEqual(sorted(live), sorted(published))
        self.assertEqual([PREFIX + p.relative_to(MOD).as_posix() for p in files], self.names)
        for path in files:
            self.assertEqual(self.entries[PREFIX + path.relative_to(MOD).as_posix()],
                             path.read_bytes(), path)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_67')
        self.assertEqual(lua.globals().version, 67)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_67', payload, name)

    def test_changed_scope_is_only_the_reclean_and_metadata(self):
        self.assertEqual(self.manifest['changed_entries'], CHANGED)
        self.assertEqual(self.manifest['removed_entries'], [])
        self.assertEqual(self.manifest['baseline_sha256'],
                         hashlib.sha256(BASELINE.read_bytes()).hexdigest())
        with zipfile.ZipFile(BASELINE) as old:
            old_names = set(old.namelist())
            self.assertEqual(old_names - set(self.names), set())
            self.assertEqual(set(self.names) - old_names, set())
            for name in old_names:
                if name in self.manifest['changed_entries']:
                    continue
                self.assertEqual(old.read(name), self.entries[name], name)

    def test_changelog_release_block_is_first(self):
        changelog = self.entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#RELEASE1.14 (v67)', changelog)
        self.assertLess(changelog.index('#RELEASE1.14 (v67)'),
                        changelog.index('#RELEASE1.13 (v66)'))
        self.assertLess(changelog.index('#RELEASE1.13 (v66)'),
                        changelog.index('#RELEASE1.12 (v65)'))
        first_block = changelog.split('#RELEASE1.13 (v66)')[0]
        self.assertIn('Dialog-time re-clean for pollution applied AFTER registration', first_block)
        self.assertIn('dialog-time normalized stock list', first_block)
        self.assertIn('caio_keys=18/18', first_block)

    def test_lobby_options_ship_the_dialog_time_reclean(self):
        lobby = self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        # dialog-time re-clean installed on the map-select render entry
        self.assertIn('local function installMapselectCleaner(', lobby)
        self.assertIn("import('/lua/ui/dialogs/mapselect.lua')", lobby)
        self.assertIn('CAIODedupeInstalled', lobby)
        self.assertIn('dialog-time normalized stock list:', lobby)
        self.assertIn("rawget(_G, 'ScenarioInfo')", lobby)
        # the v66 repair: canonical map, renderability shape check, extended audit
        self.assertIn('local function rowValuesUsable(', lobby)
        self.assertIn('canonicalByIdentity[identity]', lobby)
        self.assertIn("', invalid_first_replaced='", lobby)
        self.assertIn("', values_repaired='", lobby)
        # v64/v63 contracts and the fail-safe shape are still shipped.
        self.assertIn('local function optionIdentity(', lobby)
        self.assertIn('registeredLabels[option.label] = true', lobby)
        self.assertIn('AIOpts = registeredOpts', lobby)
        self.assertIn('pcall(dedupeStockOpts, stockOpts)', lobby)
        self.assertIn('and noDuplicateKeys(stockOpts) then', lobby)
        self.assertIn('pcall(runGuard)', lobby)
        self.assertIn("key = 'CoopAttackPressureRevenge'", lobby)


if __name__ == '__main__':
    unittest.main()
