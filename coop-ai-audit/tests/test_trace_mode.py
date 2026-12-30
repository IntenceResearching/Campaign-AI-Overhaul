import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'Campaign_AI_Overhaul'
LOBBY = (MOD / 'lua/AI/LobbyOptions/LobbyOptions.lua').read_text(encoding='utf-8', errors='ignore')

OLD_KEYS = ('CoopAIDiagnostics', 'CoopEngineerAttackTrace', 'CoopAssistDiagnostics',
            'CoopAttackLifecycle', 'CoopEngineerCensus', 'CoopProductionTrace',
            'CoopAirUnitTrace', 'CampaignTransportDebug')
SAMPLING = ('CoopProductionTrace.lua', 'CoopEngineerCensus.lua')
FULL = ('CoopAIDiagnostics.lua', 'CoopAssistDiagnostics.lua', 'CoopAttackLifecycle.lua', 'CoopAirUnitTrace.lua')


class TraceModeTests(unittest.TestCase):
    def test_single_trace_mode_option(self):
        self.assertEqual(LOBBY.count("key = 'CAIOTraceMode'"), 1)
        for key in OLD_KEYS:
            self.assertNotIn("key = '%s'" % key, LOBBY, key)

    def test_no_old_option_reads_remain(self):
        for path in MOD.rglob('*.lua'):
            text = path.read_text(encoding='utf-8', errors='ignore')
            for key in OLD_KEYS:
                self.assertNotIn('Options.%s' % key, text, '%s reads %s' % (path, key))
                self.assertNotIn("Options['%s']" % key, text, '%s reads %s' % (path, key))

    def test_sampling_set_threshold(self):
        for name in SAMPLING:
            text = (MOD / 'lua' / name).read_text(encoding='utf-8', errors='ignore')
            self.assertIn('return TraceMode() >= 2', text, name)

    def test_full_set_threshold(self):
        for name in FULL:
            text = (MOD / 'lua' / name).read_text(encoding='utf-8', errors='ignore')
            self.assertIn('return TraceMode() >= 3', text, name)
        transport = (MOD / 'hook/lua/editor/BaseManagerBuildConditions.lua').read_text(encoding='utf-8', errors='ignore')
        self.assertIn('CAIOTraceMode', transport)


if __name__ == '__main__':
    unittest.main()
