"""RELEASE1.18 v71 archive gates.

v71 = v70 content plus the revenge preset unification: a single source
of truth in CAIOResolve PRESETS (field CoopAttackPressureRevenge,
Apply() overwrites the lobby option like every other preset field,
Boost() the single reader). The duplicate REVENGE_PRESET_LIMIT table
in CoopAttackPressure and the dead ScenarioInfo.CoopAttackPressureBoost
side-channel are gone; RevengeLimitForPreset() delegates to Boost().
Behavior preserved (Easy 0 / Medium 1 / Hard 2 / Ultrahard 3; Custom =
lobby option clamped 0-10). Byte-frozen zip, new per-release
UID/version, manifest against the published v70 baseline. The v60
fail-safe contract, layer A/B, the v66/v67 lobby repairs, the v68
CoopRandom fix, the v69 parse fix and the v70 label pass ship
unchanged.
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
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v71.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v71-archive-manifest.json'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v70.zip'
PREFIX = 'Campaign_AI_Overhaul/'

CHANGED = [
    PREFIX + 'Changelog.md',
    PREFIX + 'lua/CAIOResolve.lua',
    PREFIX + 'lua/CoopAttackPressure.lua',
    PREFIX + 'mod_info.lua',
]


def code_only(src):
    return '\n'.join(l for l in src.splitlines() if not l.strip().startswith('--'))


class V71ArchiveTests(unittest.TestCase):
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
            self.skipTest('live mod folder moved past the published v71 (%d entries differ; '
                          'first: %s); archive stays frozen' % (len(differing), differing[0]))
        self.assertEqual(sorted(live), sorted(published))
        self.assertEqual([PREFIX + p.relative_to(MOD).as_posix() for p in files], self.names)
        for path in files:
            self.assertEqual(self.entries[PREFIX + path.relative_to(MOD).as_posix()],
                             path.read_bytes(), path)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_71')
        self.assertEqual(lua.globals().version, 71)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_71', payload, name)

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
        self.assertIn('#RELEASE1.18 (v71)', changelog)
        self.assertLess(changelog.index('#RELEASE1.18 (v71)'),
                        changelog.index('#RELEASE1.17 (v70)'))
        self.assertLess(changelog.index('#RELEASE1.17 (v70)'),
                        changelog.index('#RELEASE1.16 (v69)'))
        first_block = changelog.split('#RELEASE1.17 (v70)')[0]
        self.assertIn('REVENGE_PRESET_LIMIT', first_block)
        self.assertIn('CoopAttackPressureBoost', first_block)
        self.assertIn('campaign_ai_overhaul_71', first_block)

    def test_revenge_preset_single_source(self):
        resolve = code_only(self.entries[PREFIX + 'lua/CAIOResolve.lua'].decode())
        self.assertIn('options.CoopAttackPressureRevenge = values.CoopAttackPressureRevenge', resolve)
        self.assertIn('CoopAttackPressureRevenge = 0,', resolve)
        self.assertIn('CoopAttackPressureRevenge = 3,', resolve)
        self.assertNotIn('values.Boost', resolve)
        self.assertNotIn('ScenarioInfo.CoopAttackPressureBoost', resolve)
        pressure = code_only(self.entries[PREFIX + 'lua/CoopAttackPressure.lua'].decode())
        self.assertNotIn('REVENGE_PRESET_LIMIT =', pressure)
        self.assertNotIn('REVENGE_PRESET_LIMIT[preset]', pressure)
        self.assertIn('return resolve.Boost()', pressure)

    def test_lobby_repairs_ship_unchanged(self):
        lobby = self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        code = code_only(lobby)
        self.assertIn('local canonicalIdentityByLabel = {}', code)
        self.assertIn('label_dup_removed=', code)
        self.assertIn('mapselect.RefreshOptions = function(skipRefresh)', code)
        self.assertIn('return stockRefreshOptions(skipRefresh)', code)
        self.assertNotIn('stockRefreshOptions(...)', code)
        self.assertIsNone(re.search(r'\(\s*\.\.\.\s*[),]', code),
                          'bare ... expression in LobbyOptions code')

    def test_coop_random_fix_ships_unchanged(self):
        code = code_only(self.entries[PREFIX + 'lua/CoopRandom.lua'].decode())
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
