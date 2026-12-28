"""Dependency gate: `requires = {}` is a claim, so it is verified.

`mod_info.lua` declares `requires = {}`, which means "this mod needs nothing
outside the game itself". That is only true while the mod imports stock FAF Lua
files and never reaches for another mod. The tests below check the claim against
the shipped archive, and they pin the upstream documentation the claim rests on.

Sources (fetched 2026-12-11, read-only):
  * FAF `lua/MODS.LUA` at the pinned base f643861f - `requires` is only for
    "this mod only works if another mod is also present"; the game refuses to
    enable two mods that declare each other in `conflicts`; the mod `uid` must
    change on update while `name` stays identical.
  * Vault Guidelines (edited 08/12/2026) - "Mods should avoid copying unmodified
    binary files from the base game instead of referencing them."
  * Vault Rules - "Require other mods when reasonable to avoid copying others'
    work" (quoted in MODS.LUA).
"""
import re
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'
ARCHIVE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v42.zip'
PREFIX = 'Campaign_AI_Overhaul/'

# Every stock file the mod imports. Pinned: if a future release imports a new
# one, this list and the file's availability in the FAF base must be re-checked.
GAME_IMPORTS = {
    '/lua/scenariotriggers.lua',
    '/lua/scenarioframework.lua',
    '/lua/upgradetemplates.lua',
    '/lua/platoontemplates.lua',
    '/lua/factions.lua',
    '/lua/ai/aiutilities.lua',
    '/lua/ai/aibuildunits.lua',
    '/lua/ui/game/objectives2.lua',
    '/lua/ui/game/commandmode.lua',
}

# No binary asset may ship: the mod references stock files instead of copying them.
BINARY_EXTENSIONS = {'.dds', '.scd', '.bp', '.nxt', '.wav', '.mp3', '.png', '.jpg',
                     '.ttf', '.fx'}


def lua_entries(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist()
                if n.startswith(PREFIX) and not n.endswith('/')}


class DependencyGateTests(unittest.TestCase):
    def setUp(self):
        self.entries = lua_entries(ARCHIVE)
        self.meta = (MOD / 'mod_info.lua').read_text()

    def test_no_mod_dependency_is_declared(self):
        self.assertIn('requires = {}', self.meta)
        # A non-empty list would mean a mod UID must exist for this one to load.
        self.assertNotIn('requiresNames', self.meta)

    def test_no_code_reaches_for_another_mod(self):
        allowed = {'campaign_ai_overhaul', 'coop_ai_mod_v21'}  # own UID + declared conflict
        for name, payload in self.entries.items():
            if not name.endswith('.lua'):
                continue
            text = payload.decode('utf-8', 'replace')
            self.assertNotIn('/mods/', text, f'{name} imports from /mods/')
            for uid in re.findall(r"uid == '([^']+)'", text):
                self.assertIn(uid, allowed, f'{name} looks up foreign mod {uid}')

    def test_only_pinned_stock_files_are_imported(self):
        imported = set()
        for name, payload in self.entries.items():
            if not name.endswith('.lua'):
                continue
            text = payload.decode('utf-8', 'replace')
            imported |= set(re.findall(r"import\('(/lua/[^']+)'\)", text))
            # Engine-native imports are the game's own; nothing else may appear.
            self.assertFalse([m for m in re.findall(r"import\('(/[^']*)'\)", text)
                              if m.startswith('/mods/')], name)
        self.assertEqual(imported, GAME_IMPORTS,
                         'the set of imported stock files changed - re-check the FAF base')

    def test_no_binary_assets_are_shipped(self):
        bad = [n for n in self.entries if Path(n).suffix.lower() in BINARY_EXTENSIONS]
        self.assertEqual(bad, [], 'stock binaries must be referenced, not copied')
        kinds = {}
        for name in self.entries:
            suffix = Path(name).suffix.lower() or '(none)'
            kinds[suffix] = kinds.get(suffix, 0) + 1
        self.assertEqual(kinds, {'.lua': 61, '.md': 2, '(none)': 1})

    def test_conflict_is_declared_and_points_at_the_original_mod(self):
        # The only external UID the mod names is the original mod it must not run with.
        self.assertIn('conflicts = { "coop_ai_mod_v21" }', self.meta)
        # ... and the metadata is the only place that names it: no code path
        # reaches into the original mod.
        self.assertNotIn('coop_ai_mod_v21', ''.join(
            payload.decode('utf-8', 'replace') for name, payload in self.entries.items()
            if name.endswith('.lua') and not name.endswith('/mod_info.lua')))

    def test_current_faf_base_is_documented(self):
        # The claim "depends only on the game" is base-specific, so the base must
        # stay recorded instead of drifting silently with FAF updates.
        text = (ROOT / 'campaign-ai-overhaul-audit/AGENT-HANDOFF.md').read_text()
        self.assertIn('f643861f1a37c4f7d72d66582d7cd495c442a515', text)
        self.assertIn('FAF 3841', text)


if __name__ == '__main__':
    unittest.main()
