"""UIDPERRELEASE1.0 v43 archive gates.

The vault refused the v42 upload: "A mod with UID `campaign_ai_overhaul` already
exists." The engine needs a new `uid` per version, so v43 sets
`campaign_ai_overhaul_43` / `version = 43`.

The point of these gates is that the next release must NOT need a code edit:
every self-lookup matches on a prefix, and the prefix is checked to be exactly as
long as `campaign_ai_overhaul` so the active copy is found for any suffix.
"""
import hashlib
import importlib.util
import io
import json
import re
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'
V42 = ROOT / 'downloads/Campaign_AI_Overhaul-v42.zip'
V43 = ROOT / 'downloads/Campaign_AI_Overhaul-v43.zip'
FROZEN = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v43'
PREFIX = 'Campaign_AI_Overhaul/'

EXPECTED_V42_SHA = '4be13304701425c9ed6240bff647800159c16f1d468f8bdf452554fa7de7b3f6'
BASE_UID = 'campaign_ai_overhaul'
NEW_UID = 'campaign_ai_overhaul_43'
# The prefix matcher must accept every historical spelling of this mod's UID,
# and nothing that belongs to another mod.
OWN_UIDS = ['campaign_ai_overhaul', 'campaign_ai_overhaul_43', 'campaign_ai_overhaul_v34']
FOREIGN_UIDS = ['coop_ai_mod_v21', 'campaignai_overhaul', '', 'campaign_ai', 'Campaign_AI_Overhaul']


def builder():
    path = ROOT / 'campaign-ai-overhaul-audit/tools/build_uidperrelease_archive.py'
    spec = importlib.util.spec_from_file_location('uidperrelease_builder', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class UidPerReleaseArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = builder()
        cls.result, cls.manifest = cls.module.build()

    def test_baseline_guard(self):
        module = builder()
        with self.assertRaises(SystemExit):
            module.BASE_SHA = '0' * 64
            try:
                module.build()
            finally:
                module.BASE_SHA = EXPECTED_V42_SHA

    def test_published_v42_immutable_and_scope(self):
        self.assertEqual(hashlib.sha256(V42.read_bytes()).hexdigest(), EXPECTED_V42_SHA)
        with zipfile.ZipFile(V42) as old, zipfile.ZipFile(io.BytesIO(self.result)) as new:
            self.assertEqual(set(old.namelist()), set(new.namelist()))
            changed = [n for n in new.namelist() if new.read(n) != old.read(n)]
            # 17 code entries + metadata + changelog + README
            self.assertEqual(len(changed), 20)
            for name in changed:
                self.assertFalse(name.endswith('LICENSE'), name)

    def test_metadata_and_version(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            meta = new.read(PREFIX + 'mod_info.lua').decode()
        lua = LuaRuntime()
        lua.execute(meta)
        self.assertEqual(lua.globals().uid, NEW_UID)
        self.assertEqual(lua.globals().version, 43)
        self.assertEqual(lua.globals().name, 'Campaign AI Overhaul')
        self.assertIn('conflicts = { "coop_ai_mod_v21" }', meta)
        # UID and version are the only fields that moved relative to v42.
        old = LuaRuntime()
        old.execute((FROZEN.parent / 'v42/mod_info.lua').read_text())
        for field in ('name', 'copyright', 'description', 'author', 'selectable',
                      'enabled', 'exclusive', 'ui_only'):
            self.assertEqual(lua.globals()[field], old.globals()[field], field)

    def test_every_self_lookup_uses_the_prefix_rule(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            hits = 0
            for name in new.namelist():
                if not name.endswith('.lua'):
                    continue
                text = new.read(name).decode('utf-8', 'replace')
                hits += text.count("sub(1, 20) == 'campaign_ai_overhaul'")
                # No exact comparison may survive, in any spelling.
                self.assertNotIn("uid == 'campaign_ai_overhaul'", text, name)
                self.assertNotIn("uid == 'campaign_ai_overhaul_43'", text, name)
                self.assertNotIn("sub(1, 21)", text, name)
            self.assertEqual(hits, 20)

    def test_prefix_length_is_exact(self):
        # A wrong slice length silently breaks every module at runtime; this is
        # exactly the bug that was caught here before the release.
        self.assertEqual(len(BASE_UID), 20)
        lua = LuaRuntime()
        match = lua.eval("function(u) return tostring(u):sub(1,20) == 'campaign_ai_overhaul' end")
        for uid in OWN_UIDS:
            self.assertTrue(match(uid), uid)
        for uid in FOREIGN_UIDS:
            self.assertFalse(match(uid), uid)
        self.assertFalse(match(None))
        # Tradeoff, deliberate: a hypothetical `campaign_ai_overhaulSomething` would
        # also match. No such mod exists, and the alternative - an exact compare -
        # breaks every module on every release, which is what v40 was meant to fix.

    def test_readme_states_the_new_update_rule(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            readme = new.read(PREFIX + 'README.md').decode()
        self.assertIn('remove the old install folder first', readme)
        # line-wrapped in the source, so match the sentence without its wrap
        self.assertIn('vault rejects a UID that was already used', readme)
        self.assertNotIn('The mod\n  UID changed in v40', readme)

    def test_game_logic_is_untouched(self):
        # Only the comparison changes: strip the matcher and the files must match v42.
        with zipfile.ZipFile(V42) as old, zipfile.ZipFile(io.BytesIO(self.result)) as new:
            for name in old.namelist():
                if not name.endswith('.lua') or name.endswith('mod_info.lua'):
                    continue
                before = old.read(name).decode('utf-8', 'replace')
                after = new.read(name).decode('utf-8', 'replace')
                self.assertEqual(
                    after.replace("tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul'",
                                  "mod.uid == 'campaign_ai_overhaul'"),
                    before, name)

    def test_reproducible_with_manifest(self):
        self.assertEqual(self.result, V43.read_bytes())
        manifest = json.loads(
            (ROOT / 'campaign-ai-overhaul-audit/evidence/uidperrelease-archive-manifest.json').read_text())
        self.assertEqual(manifest['output_sha256'],
                         hashlib.sha256(V43.read_bytes()).hexdigest())
        self.assertEqual(manifest['uid'], NEW_UID)
        self.assertEqual(manifest['uid_match'], 'prefix campaign_ai_overhaul')
        self.assertEqual(len(manifest['uid_code_entries']), 17)
        for name, entry in manifest['entries'].items():
            with zipfile.ZipFile(V43) as z:
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(), entry['output'])

    def test_changelog_documents_the_release(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            changelog = new.read(PREFIX + 'Changelog.md').decode()
        self.assertIn('#UIDPERRELEASE1.0 (v43)', changelog)
        self.assertIn('#LICENSENOTICE1.0 (v42)', changelog)
        self.assertLess(changelog.index('#UIDPERRELEASE1.0 (v43)'),
                        changelog.index('#LICENSENOTICE1.0 (v42)'))
        # The reason for the release must be recorded, not just the change.
        self.assertIn('already exists', changelog)


if __name__ == '__main__':
    unittest.main()
