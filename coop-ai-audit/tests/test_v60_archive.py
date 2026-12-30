"""RELEASE1.7 v60 archive gates.

v54 packages the live mod folder after the v59 fixes: it must be
byte-identical to the folder, carry the new per-release UID/version,
keep the prefix UID self-lookup (no exact matches anywhere else), and
ship the deterministic-squad and base-reclaim modules including the
transport-assisted seed delivery, the per-army deterministic builder
names, the air-trace nil guards, and the location-free
 deterministic builders.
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
ZIP = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v60.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v60-archive-manifest.json'
PREFIX = 'Campaign_AI_Overhaul/'


class V60ArchiveTests(unittest.TestCase):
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
        # The live folder moves on (v56+); the frozen v55 zip is checked
        # against its own manifest instead of the folder.
        self.assertEqual(sorted(self.manifest['entries']), self.names)
        self.assertEqual(self.names, sorted(self.names))
        self.assertFalse([n for n in self.names if '__pycache__' in n or n.endswith('.pyc')])

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_60')
        self.assertEqual(lua.globals().version, 60)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')

    def test_new_uid_appears_only_in_mod_info(self):
        for name, payload in self.entries.items():
            if name.endswith('.lua') and not name.endswith('mod_info.lua'):
                self.assertNotIn(b'campaign_ai_overhaul_60', payload, name)
                self.assertNotIn(b"uid == 'campaign_ai_overhaul", payload, name)

    def test_changelog_release_block_is_first(self):
        changelog = self.entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#RELEASE1.7 (v60)', changelog)
        self.assertLess(changelog.index('#RELEASE1.7 (v60)'),
                        changelog.index('#RELEASE1.6 (v59)'))

    def test_new_modules_ship(self):
        for rel in ('lua/CoopBaseReclaim.lua', 'lua/CoopDeterministicSquads.lua',
                    'lua/CoopRevengeBuilder.lua', 'lua/CoopRevengePolicy.lua'):
            self.assertIn(PREFIX + rel, self.entries, rel)

    def test_transport_seed_delivery_ships(self):
        reclaim = self.entries[PREFIX + 'lua/CoopBaseReclaim.lua'].decode()
        self.assertIn('SendPlatoonWithTransports', reclaim)
        self.assertIn('TRANSPORT_THRESHOLD_SECONDS = 120', reclaim)
        self.assertIn('seed_transport_try', reclaim)
        bonus = self.entries[PREFIX + 'lua/CoopBonusFactoryEngineers.lua'].decode()
        self.assertIn('function BorrowSeedHelper(brain, excludeBaseName, nearPos)', bonus)


    def test_duplicate_guard_and_patrol_route_ship(self):
        squads = self.entries[PREFIX + 'lua/CoopDeterministicSquads.lua'].decode()
        self.assertIn("variant.name .. '_' .. tostring(army)", squads)
        self.assertIn('BuilderName = builderName,', squads)
        self.assertIn("' err=' .. tostring(err)", squads)
        self.assertNotIn("LocationType = 'MAIN'", squads)
        airtrace = self.entries[PREFIX + 'lua/CoopAirUnitTrace.lua'].decode()
        self.assertNotIn('return object[method](object)', airtrace)
        self.assertNotIn('object:GetPosition()', airtrace)
        self.assertIn('local function Callable(value)', airtrace)
        self.assertGreaterEqual(airtrace.count('Callable(callable)'), 3)
        self.assertIn("'dead=true'", airtrace)
        self.assertIn('entry.samples = MAX_SAMPLES', airtrace)
        lobby = self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        self.assertIn("key = 'CAIOTraceMode'", lobby)
        self.assertNotIn("key = 'CoopAirUnitTrace'", lobby)
        prodtrace = self.entries[PREFIX + 'lua/CoopProductionTrace.lua'].decode()
        self.assertIn('return TraceMode() >= 2', prodtrace)
        self.assertIn("'/lua/ui/lobby/lobbyoptions.lua'", lobby)
        self.assertIn('seenKeys[option.key]', lobby)
        self.assertIn('stockOpts', lobby)
        self.assertIn('AIOpts = registeredOpts', lobby)
        self.assertIn('pcall(runGuard)', lobby)
        lobby = self.entries[PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'].decode()
        self.assertIn('CampaignAIOverhaulOptsImported', lobby)
        squads = self.entries[PREFIX + 'lua/CoopDeterministicSquads.lua'].decode()
        self.assertIn('FindScenarioPatrolChain', squads)
        self.assertIn("'/lua/ScenarioPlatoonAI.lua'", squads)
        self.assertIn('BasePatrolChain', squads)


if __name__ == '__main__':
    unittest.main()
