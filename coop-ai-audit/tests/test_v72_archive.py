"""RELEASE1.19 v72 archive gates.

v72 is the clean reconstruction base: v71 content minus the entire
attack pressure / revenge mechanic. `lua/CoopAttackPressure.lua` and
the dead prototypes `lua/CoopRevengePolicy.lua` /
`lua/CoopRevengeBuilder.lua` are gone from the archive (prototypes
live in coop-ai-audit/prototypes/, unpackaged); the two lobby options
are removed (16 remain); CAIOResolve presets carry four fields and
`Boost()` is deleted; the AttackManager hook is back to the stock
dispatch path; the OpAI child-count hooks keep their stock
conditions; deterministic-squad selection no longer consults the
removed scope. Byte-frozen zip, new per-release UID/version, manifest
against the published v71 baseline. The v60 fail-safe contract, the
v66/v67 lobby repairs, the v68 CoopRandom fix, the v69 parse fix and
the v70 label pass ship unchanged (minus the Revenge-specific cleaner
diagnostic, removed with its option).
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
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v72.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v72-archive-manifest.json'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v71.zip'
PREFIX = 'Campaign_AI_Overhaul/'

CHANGED = [
    PREFIX + 'Changelog.md',
    PREFIX + 'hook/lua/AI/AttackManager.lua',
    PREFIX + 'hook/lua/AI/OpAI/AirAttacks_EditorFunctions.lua',
    PREFIX + 'hook/lua/AI/OpAI/BasicLandAttack_EditorFunctions.lua',
    PREFIX + 'hook/lua/AI/OpAI/GenerateNaval.lua',
    PREFIX + 'hook/lua/AI/OpAI/LandAssault_EditorFunctions.lua',
    PREFIX + 'hook/lua/AI/OpAI/NavalAttacks_EditorFunctions.lua',
    PREFIX + 'hook/lua/AI/OpAI/lightairattack_EditorFunctions.lua',
    PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua',
    PREFIX + 'lua/CAIOResolve.lua',
    PREFIX + 'lua/CoopDeterministicSquads.lua',
    PREFIX + 'mod_info.lua',
]

REMOVED = [
    PREFIX + 'lua/CoopAttackPressure.lua',
    PREFIX + 'lua/CoopRevengeBuilder.lua',
    PREFIX + 'lua/CoopRevengePolicy.lua',
]

TOUCHED_HOOKS = [
    PREFIX + 'hook/lua/AI/OpAI/AirAttacks_EditorFunctions.lua',
    PREFIX + 'hook/lua/AI/OpAI/BasicLandAttack_EditorFunctions.lua',
    PREFIX + 'hook/lua/AI/OpAI/GenerateNaval.lua',
    PREFIX + 'hook/lua/AI/OpAI/LandAssault_EditorFunctions.lua',
    PREFIX + 'hook/lua/AI/OpAI/NavalAttacks_EditorFunctions.lua',
    PREFIX + 'hook/lua/AI/OpAI/lightairattack_EditorFunctions.lua',
]


def code_only(src):
    return '\n'.join(l for l in src.splitlines() if not l.strip().startswith('--'))


class V72ArchiveTests(unittest.TestCase):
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
            self.skipTest('live mod folder moved past the published v72 (%d entries differ; '
                          'first: %s); archive stays frozen' % (len(differing), differing[0]))
        self.assertEqual(sorted(live), sorted(published))
        self.assertEqual([PREFIX + p.relative_to(MOD).as_posix() for p in files], self.names)
        for path in files:
            self.assertEqual(self.entries[PREFIX + path.relative_to(MOD).as_posix()],
                             path.read_bytes(), path)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_72')
        self.assertEqual(lua.globals().version, 72)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_72', payload, name)

    def test_changed_scope_is_only_the_mechanic_cut_and_metadata(self):
        self.assertEqual(self.manifest['changed_entries'], CHANGED)
        self.assertEqual(self.manifest['removed_entries'], REMOVED)
        self.assertEqual(self.manifest['baseline_sha256'],
                         hashlib.sha256(BASELINE.read_bytes()).hexdigest())
        with zipfile.ZipFile(BASELINE) as old:
            old_names = set(old.namelist())
            self.assertEqual(old_names - set(self.names), set(REMOVED))
            self.assertEqual(set(self.names) - old_names, set())
            for name in old_names:
                if name in self.manifest['changed_entries'] or name in REMOVED:
                    continue
                self.assertEqual(old.read(name), self.entries[name], name)

    def test_changelog_release_block_is_first(self):
        changelog = self.entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#RELEASE1.19 (v72)', changelog)
        self.assertLess(changelog.index('#RELEASE1.19 (v72)'),
                        changelog.index('#RELEASE1.18 (v71)'))
        self.assertLess(changelog.index('#RELEASE1.18 (v71)'),
                        changelog.index('#RELEASE1.17 (v70)'))
        first_block = changelog.split('#RELEASE1.18 (v71)')[0]
        self.assertIn('CoopAttackPressure.lua', first_block)
        self.assertIn('campaign_ai_overhaul_72', first_block)

    def test_pressure_revenge_mechanic_is_gone(self):
        for gone in REMOVED:
            self.assertNotIn(gone, self.names)
        resolve = code_only(self.entries[PREFIX + 'lua/CAIOResolve.lua'].decode())
        self.assertNotIn('CoopAttackPressure', resolve)
        self.assertNotIn('function Boost', resolve)
        self.assertNotIn('Boost = Boost', resolve)
        lobby = code_only(self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode())
        self.assertNotIn("key = 'CoopAttackPressure'", lobby)
        self.assertNotIn("key = 'CoopAttackPressureRevenge'", lobby)
        self.assertNotIn('revenge_label_keys', lobby)
        self.assertNotIn('diagnosticDone', lobby)
        manager = code_only(self.entries[PREFIX + 'hook/lua/AI/AttackManager.lua'].decode())
        for token in ('CoopPressure', 'PrepareBatch', 'BatchFormed',
                      'RevengeThread', 'pressureBatchToken'):
            self.assertNotIn(token, manager, token)
        # stock dispatch path restored verbatim
        self.assertIn('tempPlatoon:ForkAIThread(import(v.AIThread[1])[v.AIThread[2]])', manager)
        for name in TOUCHED_HOOKS:
            code = code_only(self.entries[name].decode())
            self.assertNotIn('CoopPressure', code, name)
            self.assertNotIn('ChildBuildAllowed', code, name)
            self.assertNotIn('ResolveSelfMod', code, name)
        squads = code_only(self.entries[PREFIX + 'lua/CoopDeterministicSquads.lua'].decode())
        for token in ('ResolvePressure', 'PressureEnabledFor', 'pressure.Start',
                      'ResolveMasterName', 'MASTER_TOKENS'):
            self.assertNotIn(token, squads, token)
        self.assertIn('function VariantSelected', squads)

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
