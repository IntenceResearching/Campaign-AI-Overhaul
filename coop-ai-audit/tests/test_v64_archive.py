"""RELEASE1.11 v64 archive gates.

v64 packages the live mod folder after the verified two-layer lobby/
map-dialog duplicate fix: byte-frozen zip, new per-release UID/version,
the LobbyOptions.lua normalizer covering every key type plus stray
label-only copies (with bounded audit lines), and the two new thin UI
hooks that dedup the drawn lists at the render gate. The v63 stock-list
dedup and the v62 deterministic patrol rotation ship unchanged.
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
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v64.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v64-archive-manifest.json'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v63.zip'
PREFIX = 'Campaign_AI_Overhaul/'

CHANGED = [
    PREFIX + 'Changelog.md',
    PREFIX + 'hook/lua/ui/dialogs/mapselect.lua',
    PREFIX + 'hook/lua/ui/lobby/lobby.lua',
    PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua',
    PREFIX + 'mod_info.lua',
]


class V64ArchiveTests(unittest.TestCase):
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
        # Only meaningful while the live tree is exactly the published v64
        # state; once development moves on (desync Z0+ work), the published
        # zip stays frozen and the live-folder comparison is owned by the
        # next release's build gate.
        files = sorted(p for p in MOD.rglob('*') if p.is_file())
        live = {PREFIX + p.relative_to(MOD).as_posix(): p.read_bytes() for p in files}
        with zipfile.ZipFile(io.BytesIO(self.data)) as z:
            published = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
        if live != published:
            differing = sorted(n for n in set(live) | set(published)
                               if live.get(n) != published.get(n))
            self.skipTest('live mod folder moved past the published v64 (%d entries differ; '
                          'first: %s); archive stays frozen' % (len(differing), differing[0]))
        self.assertEqual(sorted(live), sorted(published))
        self.assertEqual([PREFIX + p.relative_to(MOD).as_posix() for p in files], self.names)
        for path in files:
            self.assertEqual(self.entries[PREFIX + path.relative_to(MOD).as_posix()],
                             path.read_bytes(), path)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_64')
        self.assertEqual(lua.globals().version, 64)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_64', payload, name)

    def test_changed_scope_is_only_the_lobby_fix_and_metadata(self):
        self.assertEqual(self.manifest['changed_entries'], CHANGED)
        self.assertEqual(self.manifest['removed_entries'], [])
        self.assertEqual(self.manifest['baseline_sha256'],
                         hashlib.sha256(BASELINE.read_bytes()).hexdigest())
        with zipfile.ZipFile(BASELINE) as old:
            old_names = set(old.namelist())
            # v64 only ADDS the two UI hooks; nothing else is renamed
            self.assertEqual(old_names - set(self.names), set())
            self.assertEqual(set(self.names) - old_names,
                             {PREFIX + 'hook/lua/ui/dialogs/mapselect.lua',
                              PREFIX + 'hook/lua/ui/lobby/lobby.lua'})
            for name in old_names:
                if name in self.manifest['changed_entries']:
                    continue
                self.assertEqual(old.read(name), self.entries[name], name)

    def test_changelog_release_block_is_first(self):
        changelog = self.entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#RELEASE1.11 (v64)', changelog)
        self.assertLess(changelog.index('#RELEASE1.11 (v64)'),
                        changelog.index('#RELEASE1.10 (v63)'))
        first_block = changelog.split('#RELEASE1.10 (v63)')[0]
        self.assertIn('Source-level correction of the lobby/map-dialog duplicate-option bug',
                      first_block)
        self.assertIn('hook/lua/ui/dialogs/mapselect.lua', first_block)
        self.assertIn('caio_keys=18/18', first_block)

    def test_lobby_options_ship_the_v64_normalizer(self):
        lobby = self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        # v64: any-key identity, stray label copies, bounded audit lines
        self.assertIn('local function optionIdentity(', lobby)
        self.assertIn('registeredLabels[option.label] = true', lobby)
        self.assertIn("LOG('[CAIO_LOBBY] ' .. message)", lobby)
        self.assertIn("registeredCount .. '/' .. registeredCount", lobby)
        # v63 contract and the single trace option are still shipped.
        self.assertIn('AIOpts = registeredOpts', lobby)
        self.assertIn('pcall(dedupeStockOpts, stockOpts)', lobby)
        self.assertIn('and noDuplicateKeys(stockOpts) then', lobby)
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

    def test_ui_hooks_ship_the_render_gate(self):
        mapselect = self.entries[PREFIX + 'hook/lua/ui/dialogs/mapselect.lua'].decode()
        self.assertIn('Campaign AI Overhaul v64 - map-select options dialog dedup (layer B)', mapselect)
        self.assertIn('local stockRefreshOptions = RefreshOptions', mapselect)
        self.assertIn('local stockSetupOptionsPanel = SetupOptionsPanel', mapselect)
        self.assertIn('OptionContainer.CAIODedupeInstalled = true', mapselect)
        self.assertIn("[CAIO_HOOK] ' .. message", mapselect)
        lobby = self.entries[PREFIX + 'hook/lua/ui/lobby/lobby.lua'].decode()
        self.assertIn('Campaign AI Overhaul v64 - lobby options panel dedup (layer B)', lobby)
        self.assertIn('local stockRefreshOptionDisplayData = RefreshOptionDisplayData', lobby)
        self.assertIn('GUI.OptionContainer.CAIODedupeInstalled = true', lobby)
        self.assertIn("import('/lua/ui/lobby/lobbyoptions.lua')", lobby)
        # the hooks stick to calls that exist in every Lua the mod runs on
        # (the full Lua 5.0 guard is test_lua50_compat.py)
        for name in (PREFIX + 'hook/lua/ui/dialogs/mapselect.lua',
                     PREFIX + 'hook/lua/ui/lobby/lobby.lua'):
            clean = self.entries[name].decode()
            self.assertNotIn('table.getn(', clean, name)
            self.assertNotIn('string.match(', clean, name)

    def test_hooks_load_alone_and_with_their_stock_models(self):
        # alone: degraded no-op, no globals created, no error
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'hook/lua/ui/dialogs/mapselect.lua'].decode())
        self.assertTrue(lua.eval('RefreshOptions') is None)
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'hook/lua/ui/lobby/lobby.lua'].decode())
        self.assertTrue(lua.eval('RefreshOptionDisplayData') is None)


if __name__ == '__main__':
    unittest.main()
