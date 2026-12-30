import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = (ROOT / 'Campaign_AI_Overhaul/lua/CoopAirUnitTrace.lua').read_text(encoding='utf-8')


class AirTraceNilGuardTests(unittest.TestCase):
    """Regression (game 28344412): Ref called object[method](object)
    unguarded, so every sample of a building (no GetPlatoon method)
    raised inside pcall; this engine build prints a full thread dump per
    raised error, which flooded the log and froze the game."""

    def test_no_unguarded_method_calls(self):
        self.assertNotIn('return object[method](object)', MODULE)
        self.assertNotIn('object:GetPosition()', MODULE)

    def test_ref_and_position_precheck_callable(self):
        module = MODULE
        ref = module[module.index('local function Ref'):module.index('local function UnitLine')]
        self.assertIn('object[method]', ref)
        self.assertIn('no_method', ref)
        pos = module[module.index('local function Position'):module.index('local function UnitLine')]
        self.assertIn('object.GetPosition', pos)
        self.assertIn('no_method', pos)


if __name__ == '__main__':
    unittest.main()
