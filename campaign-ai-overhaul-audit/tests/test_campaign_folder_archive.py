"""Packaging-only rename; no claim of a FAF install/runtime test."""
import importlib.util
import json
import re
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('campaign_folder_builder', ROOT / 'campaign-ai-overhaul-audit/tools/repack_campaign_folder.py')
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


class CampaignFolderTests(unittest.TestCase):
    def test_exactly_one_new_root_and_mod_info_at_expected_depth(self):
        with zipfile.ZipFile(BUILDER.OUTPUT) as z:
            self.assertEqual({p.split('/')[0] for p in z.namelist()}, {'Campaign_AI_Overhaul'})
            self.assertIn('Campaign_AI_Overhaul/mod_info.lua', z.namelist())
            self.assertIsNone(z.testzip())

    def test_every_relative_file_is_byte_identical_to_v33(self):
        with zipfile.ZipFile(BUILDER.BASELINE) as old, zipfile.ZipFile(BUILDER.OUTPUT) as new:
            self.assertEqual({p[len(BUILDER.OLD):] for p in old.namelist()},
                             {p[len(BUILDER.NEW):] for p in new.namelist()})
            for path in old.namelist():
                self.assertEqual(old.read(path), new.read(BUILDER.NEW + path[len(BUILDER.OLD):]), path)

    def test_no_lua_import_hardcodes_old_folder(self):
        with zipfile.ZipFile(BUILDER.OUTPUT) as z:
            for path in z.namelist():
                if path.endswith('.lua'):
                    self.assertIsNone(re.search(rb'(?i)(/mods/coop|Coop_AI_Mod/)', z.read(path)), path)

    def test_uid_version_and_credits_unchanged(self):
        with zipfile.ZipFile(BUILDER.OUTPUT) as z:
            text=z.read('Campaign_AI_Overhaul/mod_info.lua').decode()
            self.assertIn('uid = "coop_ai_mod_v21"',text)
            self.assertIn('version = 33',text)
            self.assertIn('name = "Campaign AI Overhaul"',text)
            self.assertIn('MacJoystick (FAF)',text)

    def test_reproducible_and_manifest_matches(self):
        result,manifest=BUILDER.build(BUILDER.BASELINE.read_bytes())
        self.assertEqual(result,BUILDER.OUTPUT.read_bytes())
        self.assertEqual(manifest,json.loads((ROOT/'campaign-ai-overhaul-audit/evidence/campaign-folder-archive-manifest.json').read_text()))
        self.assertEqual(manifest['changed_file_contents'],0)

    def test_wrong_baseline_is_rejected(self):
        with self.assertRaises(ValueError):BUILDER.build(b'not the published v33')


if __name__ == '__main__':
    unittest.main()
