"""TRACEBUDGET1.0 v48 archive gates.

v48 changes only the diagnostic, so the gate that matters most is that nothing
ELSE changed: the gameplay code from v47 must ship byte-identical.
"""
import hashlib
import io
import json
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
ZIP = ROOT / 'downloads/Campaign_AI_Overhaul-v48.zip'
V47 = ROOT / 'downloads/Campaign_AI_Overhaul-v47.zip'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit/evidence/tracebudget-archive-manifest.json'
FROZEN = ROOT / 'campaign-ai-overhaul-audit/fixtures/tracebudget1.0'
PREFIX = 'Campaign_AI_Overhaul/'
TOUCHED = {
    'Changelog.md',
    'lua/CoopProductionTrace.lua',
    'mod_info.lua',
}
# v47 files that carry gameplay and must not move in a diagnostic-only release.
GAMEPLAY = {
    'hook/lua/AI/OpAI/BaseManager.lua',
    'lua/CoopBonusFactoryEngineers.lua',
    'hook/lua/aibrains/campaign-ai.lua',
    'lua/AI/LobbyOptions/LobbyOptions.lua',
}


class TraceBudgetArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ZIP.read_bytes()
        with zipfile.ZipFile(io.BytesIO(cls.data)) as z:
            cls.zip_entries = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
        with zipfile.ZipFile(V47) as z:
            cls.old = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}

    def test_archive_is_byte_frozen(self):
        manifest = json.loads(MANIFEST.read_text())
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), manifest['output_sha256'])
        self.assertEqual(len(self.data), manifest['output_bytes'])

    def test_release_is_v47_plus_the_trace_change_only(self):
        changed = {n for n in self.zip_entries
                   if n not in self.old or self.zip_entries[n] != self.old[n]}
        self.assertEqual(changed, {PREFIX + rel for rel in TOUCHED})
        self.assertEqual(set(self.old) - set(self.zip_entries), set())
        self.assertEqual(set(self.zip_entries) - set(self.old), set())

    def test_gameplay_code_is_untouched(self):
        # The whole point of v48 being a diagnostic release.
        for rel in GAMEPLAY:
            name = PREFIX + rel
            self.assertEqual(self.zip_entries[name], self.old[name], rel)

    def test_shipped_files_match_the_frozen_snapshot(self):
        for rel in TOUCHED:
            self.assertEqual(self.zip_entries[PREFIX + rel], (FROZEN / rel).read_bytes(), rel)

    def test_metadata_carries_the_new_uid_and_version(self):
        lua = LuaRuntime()
        lua.execute(self.zip_entries[PREFIX + 'mod_info.lua'].decode())
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')
        self.assertEqual(lua.globals().uid, 'campaign_ai_overhaul_48')
        self.assertEqual(lua.globals().version, 48)

    def test_changelog_has_the_trace_budget_entry_first(self):
        changelog = self.zip_entries[PREFIX + 'Changelog.md'].decode()
        self.assertIn('#TRACEBUDGET1.0 (v48)', changelog)
        self.assertLess(changelog.index('#TRACEBUDGET1.0 (v48)'),
                        changelog.index('#FACTORYBATCH1.0 (v47)'))

    def test_trace_budget_is_per_base_and_larger(self):
        trace = self.zip_entries[PREFIX + 'lua/CoopProductionTrace.lua'].decode()
        self.assertIn('MAX_LINES_PER_BASE = 1200', trace)
        self.assertNotIn('MAX_LINES_PER_ARMY', trace)
        self.assertIn('EMPTY_LINE_LIMIT', trace)
        # The budget key must include the base name, or it is per army again.
        self.assertIn("tostring(brain:GetArmyIndex()) .. '/' .. tostring(baseName", trace)

    def test_empty_base_skips_the_rest_of_its_traces(self):
        trace = self.zip_entries[PREFIX + 'lua/CoopProductionTrace.lua'].decode()
        # A manager-less base must not run the factories/bonus/builders traces.
        self.assertIn('LogEmptyBase(brain, baseName, \'manager\')', trace)

    def test_uid_is_matched_by_prefix_not_exact_equality(self):
        for name, payload in self.zip_entries.items():
            if name.startswith(PREFIX) and name.endswith('.lua'):
                self.assertNotIn(b"uid == 'campaign_ai_overhaul_48'", payload, name)


if __name__ == '__main__':
    unittest.main()
