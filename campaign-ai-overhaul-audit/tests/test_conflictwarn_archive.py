"""CONFLICTWARN1.0 v38: compatibility warning metadata-only release."""
import hashlib
import importlib.util
import io
import unittest
import zipfile
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'
V37 = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v37.zip'
V38 = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v38.zip'

EXPECTED_V37_SHA = '75e0bd194eaedb39f2ee420650ed17058a953c7b1bc4e1c4bc47be7866dda582'


def builder():
    path = ROOT / 'campaign-ai-overhaul-audit/tools/build_conflictwarn_archive.py'
    spec = importlib.util.spec_from_file_location('conflictwarn_builder', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ConflictWarnArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = builder()
        cls.result, cls.manifest = cls.module.build()

    def test_baseline_guard(self):
        module = builder()
        with self.assertRaises(SystemExit):
            module.EXPECTED_BASE_SHA = '0' * 64
            module.build()

    def test_scope_is_metadata_only_and_v37_immutable(self):
        self.assertEqual(hashlib.sha256(V37.read_bytes()).hexdigest(), EXPECTED_V37_SHA)
        with zipfile.ZipFile(V37) as old, zipfile.ZipFile(io.BytesIO(self.result)) as new:
            self.assertEqual(set(old.namelist()), set(new.namelist()))
            changed = sorted(n.split('/', 1)[1] for n in new.namelist()
                             if new.read(n) != old.read(n))
            self.assertEqual(changed, ['Changelog.md', 'mod_info.lua'])

    def test_warning_in_description_and_conflicts_metadata(self):
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            meta = new.read('Campaign_AI_Overhaul/mod_info.lua').decode()
            self.assertIn('version = 38', meta)
            self.assertTrue(meta.startswith('name = "Campaign AI Overhaul"'))
            self.assertIn('Fork of the original Coop AI Adjustments by Dhomie42.', meta)
            self.assertIn('WARNING: do not enable this mod together with the original '
                          'Coop AI Adjustments by Dhomie42', meta)
            self.assertIn('may cause errors or even prevent the game from starting', meta)
            self.assertIn('conflicts = { "coop_ai_mod_v21" }', meta)
            self.assertIn('author = "MacJoystick"', meta)
            self.assertIn('uid = "campaign_ai_overhaul_v34"', meta)
            changelog = new.read('Campaign_AI_Overhaul/Changelog.md').decode()
            self.assertIn('#CONFLICTWARN1.0 TEST (v38)', changelog)
            self.assertIn('byte-identical to v37', changelog)
            self.assertIn('#OPTIONS1.0 TEST (v37)', changelog)

    def test_release_mod_info_matches_frozen_fixture(self):
        # v38 metadata is frozen: the live tree continues past v38 (v39 rewrote
        # the description), while the published artifact stays pinned.
        fixture = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v38/mod_info.lua'
        with zipfile.ZipFile(io.BytesIO(self.result)) as new:
            self.assertEqual(new.read('Campaign_AI_Overhaul/mod_info.lua'),
                             fixture.read_bytes())

    def test_reproducible_output(self):
        self.assertEqual(self.result, V38.read_bytes())
        self.assertEqual(self.manifest['output_sha256'],
                         hashlib.sha256(V38.read_bytes()).hexdigest())


if __name__ == '__main__':
    unittest.main()
