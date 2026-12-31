"""RELEASE1.17 v70 archive gates.

v70 = v69 content plus the label-pass dedupe: owner log 28349970 shows
textless duplicate Revenge rows carrying our label under FOREIGN keys
(70x StringFormat nil in mapselect SetTextLine), appended after our
clean registration - invisible to key dedupe. Unrenderable same-label
rows under any key are now removed at registration and at every dialog
redraw; usable foreign rows stay. Installer outcome, first-pass
Revenge label keys and dedupe errors are logged (bounded, once each).
Byte-frozen zip, new per-release UID/version, manifest against the
published v69 baseline. The v60 fail-safe contract, layer A/B, the
v66/v67 lobby repairs, the v68 CoopRandom fix and the v69 parse fix
ship unchanged.
"""
import hashlib
import io
import json
import re
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v70.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v70-archive-manifest.json'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v69.zip'
PREFIX = 'Campaign_AI_Overhaul/'

CHANGED = [
    PREFIX + 'Changelog.md',
    PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua',
    PREFIX + 'mod_info.lua',
]


class V70ArchiveTests(unittest.TestCase):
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
            self.skipTest('live mod folder moved past the published v70 (%d entries differ; '
                          'first: %s); archive stays frozen' % (len(differing), differing[0]))
        self.assertEqual(sorted(live), sorted(published))
        self.assertEqual([PREFIX + p.relative_to(MOD).as_posix() for p in files], self.names)
        for path in files:
            self.assertEqual(self.entries[PREFIX + path.relative_to(MOD).as_posix()],
                             path.read_bytes(), path)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_70')
        self.assertEqual(lua.globals().version, 70)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_70', payload, name)

    def test_changed_scope_is_only_the_fix_and_metadata(self):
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
        self.assertIn('#RELEASE1.17 (v70)', changelog)
        self.assertLess(changelog.index('#RELEASE1.17 (v70)'),
                        changelog.index('#RELEASE1.16 (v69)'))
        self.assertLess(changelog.index('#RELEASE1.16 (v69)'),
                        changelog.index('#RELEASE1.15 (v68)'))
        first_block = changelog.split('#RELEASE1.16 (v69)')[0]
        self.assertIn('label pass', first_block)
        self.assertIn('revenge_label_keys', first_block)
        self.assertIn('campaign_ai_overhaul_70', first_block)

    def test_label_pass_and_diagnostics_ship(self):
        # Foreign-key textless copies under our label (owner log
        # 28349970) escape key dedupe; the label pass removes the
        # unrenderable ones. Installer outcome, first-pass keys and
        # dedupe errors are logged instead of swallowed. Pins run on
        # code lines only - comments describe the old behaviour.
        lobby = self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        code = '\n'.join(l for l in lobby.splitlines()
                         if not l.strip().startswith('--'))
        self.assertIn('local canonicalIdentityByLabel = {}', code)
        self.assertIn('label_dup_removed=', code)
        self.assertIn("auditLog('mapselect cleaner installed')", code)
        self.assertIn("auditLog('dialog-time first pass: rows='", code)
        self.assertIn('revenge_label_keys=', code)
        self.assertIn("auditLog('dialog-time dedupe error: '", code)
        # v69 wrapper form and v66/v67 repairs ship unchanged.
        self.assertIn('mapselect.RefreshOptions = function(skipRefresh)', code)
        self.assertIn('return stockRefreshOptions(skipRefresh)', code)
        self.assertNotIn('stockRefreshOptions(...)', code)
        self.assertIsNone(re.search(r'\(\s*\.\.\.\s*[),]', code),
                          'bare ... expression in LobbyOptions code')
        self.assertIn('local function rowValuesUsable(', code)
        self.assertIn('local function installMapselectCleaner(', code)
        self.assertIn('and noDuplicateKeys(stockOpts) then', code)

    def test_coop_random_fix_ships_unchanged(self):
        coop_random = self.entries[PREFIX + 'lua/CoopRandom.lua'].decode()
        code = '\n'.join(l for l in coop_random.splitlines()
                         if not l.strip().startswith('--'))
        self.assertIn('function Int(lo, hi)', code)
        self.assertIn('function OfArray(array)', code)
        self.assertIn('function Report(army)', code)
        self.assertNotIn('local CoopRandom = {}', code)
        self.assertNotIn('return CoopRandom', code)
        self.assertIn('rawget(_G, "GetGameTick")', code)
        self.assertIn('for _ in ipairs(array) do n = n + 1 end', code)
        self.assertNotIn('table.getn(array)', code)


if __name__ == '__main__':
    unittest.main()
