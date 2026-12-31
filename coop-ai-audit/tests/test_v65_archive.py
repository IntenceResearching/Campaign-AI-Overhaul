"""RELEASE1.12 v65 archive gates.

v65 packages the live mod folder after the desync-fix package: Z0 replaces
every first-match self-mod loop with one verbatim ResolveSelfMod helper
(highest numeric version, one bounded WARN on duplicates), the Z6 core adds
lua/CoopRandom.lua as the single engine-RNG entry point and replaces the
TableRandom/Random call sites (the scouting RNG ships unchanged per the TZ),
and the bonus-factory limits ship unchanged (test-visibility export only).
The v64 lobby/map-dialog duplicate fix and the v62 deterministic patrol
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
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v65.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v65-archive-manifest.json'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v64.zip'
PREFIX = 'Campaign_AI_Overhaul/'

CHANGED = [
    'Campaign_AI_Overhaul/Changelog.md',
    'Campaign_AI_Overhaul/hook/lua/AI/AttackManager.lua',
    'Campaign_AI_Overhaul/hook/lua/AI/OpAI/AirAttacks_EditorFunctions.lua',
    'Campaign_AI_Overhaul/hook/lua/AI/OpAI/BaseManager.lua',
    'Campaign_AI_Overhaul/hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua',
    'Campaign_AI_Overhaul/hook/lua/AI/OpAI/BasicLandAttack_EditorFunctions.lua',
    'Campaign_AI_Overhaul/hook/lua/AI/OpAI/GenerateNaval.lua',
    'Campaign_AI_Overhaul/hook/lua/AI/OpAI/LandAssault_EditorFunctions.lua',
    'Campaign_AI_Overhaul/hook/lua/AI/OpAI/NavalAttacks_EditorFunctions.lua',
    'Campaign_AI_Overhaul/hook/lua/AI/OpAI/aiarchetype-balanced.lua',
    'Campaign_AI_Overhaul/hook/lua/AI/OpAI/lightairattack_EditorFunctions.lua',
    'Campaign_AI_Overhaul/hook/lua/ScenarioPlatoonAI.lua',
    'Campaign_AI_Overhaul/hook/lua/SimObjectives.lua',
    'Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua',
    'Campaign_AI_Overhaul/hook/lua/editor/BaseManagerBuildConditions.lua',
    'Campaign_AI_Overhaul/hook/lua/editor/MiscBuildConditions.lua',
    'Campaign_AI_Overhaul/hook/lua/sim/units/FactoryUnit.lua',
    'Campaign_AI_Overhaul/hook/lua/sim/units/StructureUnit.lua',
    'Campaign_AI_Overhaul/lua/CoopAttackPressure.lua',
    'Campaign_AI_Overhaul/lua/CoopBonusFactoryEngineers.lua',
    'Campaign_AI_Overhaul/lua/CoopDeterministicSquads.lua',
    'Campaign_AI_Overhaul/lua/CoopRandom.lua',
    'Campaign_AI_Overhaul/lua/CoopStructureAutoUpgrade.lua',
    'Campaign_AI_Overhaul/mod_info.lua',
]


class V65ArchiveTests(unittest.TestCase):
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
        # Built from the tip this release packages: the live folder must stay
        # byte-identical to the published state (unlike the v64 gate, which
        # only skips; drift after v65 owns its own release).
        files = sorted(p for p in MOD.rglob('*') if p.is_file())
        live = {PREFIX + p.relative_to(MOD).as_posix(): p.read_bytes() for p in files}
        published = {n: self.entries[n] for n in self.entries}
        self.assertEqual(live, published)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_65')
        self.assertEqual(lua.globals().version, 65)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_65', payload, name)

    def test_changed_scope_is_only_the_desync_package_and_metadata(self):
        self.assertEqual(self.manifest['changed_entries'], CHANGED)
        self.assertEqual(self.manifest['removed_entries'], [])
        self.assertEqual(self.manifest['baseline_sha256'],
                         hashlib.sha256(BASELINE.read_bytes()).hexdigest())
        with zipfile.ZipFile(BASELINE) as old:
            old_names = set(old.namelist())
            # v65 only ADDS lua/CoopRandom.lua; nothing else is renamed.
            self.assertEqual(old_names - set(self.names), set())
            self.assertEqual(set(self.names) - old_names, {PREFIX + 'lua/CoopRandom.lua'})
            for name in old_names:
                if name in self.manifest['changed_entries']:
                    continue
                self.assertEqual(old.read(name), self.entries[name], name)

    def test_changelog_release_block_is_first(self):
        changelog = self.entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#RELEASE1.12 (v65)', changelog)
        self.assertLess(changelog.index('#RELEASE1.12 (v65)'),
                        changelog.index('#RELEASE1.11 (v64)'))
        first_block = changelog.split('#RELEASE1.11 (v64)')[0]
        self.assertIn('desync-fix package', first_block)
        self.assertIn('lua/CoopRandom.lua', first_block)
        self.assertIn('copies of the mod are enabled', first_block)
        self.assertIn('ships WITHOUT call sites', first_block)

    def test_shipped_hooks_carry_the_z0_resolver(self):
        for name in (PREFIX + 'hook/lua/aibrains/campaign-ai.lua',
                     PREFIX + 'hook/lua/SimObjectives.lua',
                     PREFIX + 'hook/lua/AI/OpAI/BaseManager.lua',
                     PREFIX + 'lua/CoopBonusFactoryEngineers.lua'):
            source = self.entries[name].decode()
            self.assertIn('local function ResolveSelfMod(prefix, logTag)', source, name)
            self.assertIn('[DESYNC-FIX Z0]', source, name)
        # No first-match self-mod loop survives anywhere in the package.
        for name, payload in self.entries.items():
            if name.endswith('.lua'):
                self.assertNotIn(b'pairs(__active_mods', payload, name)

    def test_shipped_z6_core_is_the_single_rng_entry_point(self):
        coop_random = self.entries[PREFIX + 'lua/CoopRandom.lua'].decode()
        self.assertIn('function CoopRandom.Int(lo, hi)', coop_random)
        self.assertIn('function CoopRandom.OfArray(array)', coop_random)
        self.assertIn('function CoopRandom.Report(army)', coop_random)
        self.assertIn('CoopRandom.Debug = false', coop_random)
        self.assertIn('rawget(getfenv(), "GetGameTick")', coop_random)
        for name in (PREFIX + 'hook/lua/AI/OpAI/aiarchetype-balanced.lua',
                     PREFIX + 'hook/lua/editor/MiscBuildConditions.lua',
                     PREFIX + 'hook/lua/aibrains/campaign-ai.lua',
                     PREFIX + 'hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua'):
            source = self.entries[name].decode('utf-8', errors='replace')
            self.assertIn('CoopRandom', source, name)
            self.assertNotIn('local TableRandom = table.random', source, name)
        self.assertNotIn('local TableRandom = table.random',
                         self.entries[PREFIX + 'hook/lua/ScenarioPlatoonAI.lua'].decode())
        # The scouting RNG ships unchanged (TZ Z6a/Z6b are a separate change).
        bmpt = self.entries[PREFIX + 'hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua'].decode()
        self.assertIn('local pickNum = Random(1, numPoints)', bmpt)
        self.assertNotIn('CoopRandom.Int(1, numPoints)', bmpt)
        # The v62 deterministic patrol rotation is still shipped.
        squads = self.entries[PREFIX + 'lua/CoopDeterministicSquads.lua'].decode()
        self.assertIn('function PatrolChainCandidates(', squads)
        self.assertIn('math.mod(cursor, n) + 1', squads)

    def test_bonus_factory_limits_ship_unchanged_logic(self):
        bonus = self.entries[PREFIX + 'lua/CoopBonusFactoryEngineers.lua'].decode()
        self.assertIn('if inspected > 16 then return false end', bonus)
        self.assertIn('if inspected > 8 then return 0 end', bonus)
        # The only delta vs v64 is the test-visibility export.
        self.assertIn('ProjectRoom = ProjectRoom,', bonus)
        self.assertIn('AvailableAtHome = AvailableAtHome,', bonus)
        self.assertIn('[DESYNC-FIX Z5] test visibility only', bonus)


if __name__ == '__main__':
    unittest.main()
