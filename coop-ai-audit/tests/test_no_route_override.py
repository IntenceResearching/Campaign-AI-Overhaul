"""Guard against replacing the engineer assault plan based on template alone."""
import unittest
from test_source_probes import ROOT


class NoRouteOverrideTests(unittest.TestCase):
    def test_dispatch_keeps_configured_ai_thread(self):
        text = (ROOT / 'Campaign_AI_Overhaul/hook/lua/AI/AttackManager.lua').read_text()
        self.assertIn('tempPlatoon:ForkAIThread(import(v.AIThread[1])[v.AIThread[2]])', text)
        self.assertNotIn('EngineerTransportSearch', text)
        self.assertNotIn('CoopEngineerSearch', text)

    def test_experimental_module_and_option_are_not_shipped(self):
        self.assertFalse((ROOT / 'Campaign_AI_Overhaul/lua/EngineerTransportSearch.lua').exists())
        text = (ROOT / 'Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua').read_text()
        self.assertNotIn('CoopEngineerSearch', text)


if __name__ == '__main__':
    unittest.main()
