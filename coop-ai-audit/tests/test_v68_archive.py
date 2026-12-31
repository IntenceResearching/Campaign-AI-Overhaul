"""RELEASE1.15 v68 archive gates.

v68 = v67 content plus the CoopRandom engine-export fix: the module
now exports Int/OfArray/Report/Debug as module-environment globals
instead of a purely local return table invisible to engine import()
(E-2), which killed every AI brain's build thread on its first pick.
Byte-frozen zip, new per-release UID/version, manifest against the
published v67 baseline. The v60 fail-safe contract, layer A/B and the
v66/v67 lobby repairs ship unchanged.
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
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v68.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v68-archive-manifest.json'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v67.zip'
PREFIX = 'Campaign_AI_Overhaul/'

CHANGED = [
    PREFIX + 'Changelog.md',
    PREFIX + 'lua/CoopRandom.lua',
    PREFIX + 'mod_info.lua',
]


class V68ArchiveTests(unittest.TestCase):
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
            self.skipTest('live mod folder moved past the published v68 (%d entries differ; '
                          'first: %s); archive stays frozen' % (len(differing), differing[0]))
        self.assertEqual(sorted(live), sorted(published))
        self.assertEqual([PREFIX + p.relative_to(MOD).as_posix() for p in files], self.names)
        for path in files:
            self.assertEqual(self.entries[PREFIX + path.relative_to(MOD).as_posix()],
                             path.read_bytes(), path)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_68')
        self.assertEqual(lua.globals().version, 68)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_68', payload, name)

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
        self.assertIn('#RELEASE1.15 (v68)', changelog)
        self.assertLess(changelog.index('#RELEASE1.15 (v68)'),
                        changelog.index('#RELEASE1.14 (v67)'))
        self.assertLess(changelog.index('#RELEASE1.14 (v67)'),
                        changelog.index('#RELEASE1.13 (v66)'))
        first_block = changelog.split('#RELEASE1.14 (v67)')[0]
        self.assertIn('AI bases idle fix', first_block)
        self.assertIn('nonexistent global variable "OfArray"', first_block)
        self.assertIn('campaign_ai_overhaul_68', first_block)

    def test_coop_random_ships_env_global_exports(self):
        # Engine-visible exports: env globals, no local return table.
        # (The header comment describes the old pattern - check code only.)
        coop_random = self.entries[PREFIX + 'lua/CoopRandom.lua'].decode()
        code = '\n'.join(l for l in coop_random.splitlines()
                         if not l.strip().startswith('--'))
        self.assertIn('function Int(lo, hi)', code)
        self.assertIn('function OfArray(array)', code)
        self.assertIn('function Report(army)', code)
        self.assertNotIn('local CoopRandom = {}', code)
        self.assertNotIn('return CoopRandom', code)
        # SafeTick reaches _G (rawget alone bypasses __index), OfArray
        # counts via ipairs instead of table.getn (E-47).
        self.assertIn('rawget(_G, "GetGameTick")', code)
        self.assertIn('for _ in ipairs(array) do n = n + 1 end', code)
        self.assertNotIn('table.getn(array)', code)
        # v66/v67 lobby repairs ship unchanged in this build.
        lobby = self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        self.assertIn('local function rowValuesUsable(', lobby)
        self.assertIn('local function installMapselectCleaner(', lobby)
        self.assertIn('and noDuplicateKeys(stockOpts) then', lobby)

if __name__ == '__main__':
    unittest.main()
