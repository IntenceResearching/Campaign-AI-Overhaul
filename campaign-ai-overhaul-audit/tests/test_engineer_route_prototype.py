"""Pure state-machine prototype; not a FAF engine, pathfinding or integration test."""
import unittest
from lupa import LuaRuntime
from test_source_probes import ROOT


class EngineerRoutePrototypeTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime()
        self.lua.execute('math.mod = math.fmod')  # Lua 5.0-compatible API
        self.lua.execute((ROOT / 'campaign-ai-overhaul-audit/prototypes/engineer_route.lua').read_text())
        self.new = self.lua.globals().NewEngineerRoute
        self.step = self.lua.globals().StepEngineerRoute

    def obs(self, **kwargs):
        return self.lua.table_from(kwargs)

    def test_two_complete_passes_before_return(self):
        s = self.new(3)
        self.assertEqual(self.step(s, self.obs()), ('move', 1))
        for visit in range(1, 7):
            self.assertEqual(self.step(s, self.obs()), 'observe')
            result = self.step(s, self.obs(arrived=True))
            if visit == 6:
                self.assertEqual(result, 'return_to_pool')
            else:
                self.assertEqual(result, ('move', visit % 3 + 1))
        self.assertEqual(s.visits, 6)
        self.assertEqual(self.step(s, self.obs()), 'return_to_pool')

    def test_target_during_travel_has_priority_over_arrival(self):
        s = self.new(1)
        self.assertEqual(self.step(s, self.obs()), ('move', 1))
        self.assertEqual(self.step(s, self.obs(target=True, arrived=True)), 'target')
        self.assertEqual(s.visits, 0)
        self.assertEqual(self.step(s, self.obs()), 'target')

    def test_blocked_does_not_count_as_a_completed_visit(self):
        s = self.new(2)
        self.step(s, self.obs())
        self.assertEqual(self.step(s, self.obs(blocked=True)), 'blocked')
        self.assertEqual(s.visits, 0)

    def test_lost_is_terminal_without_return_or_visits(self):
        s = self.new(1)
        self.assertEqual(self.step(s, self.obs(lost=True)), 'lost')
        self.assertEqual(s.visits, 0)

    def test_empty_chain_is_rejected(self):
        with self.assertRaises(Exception):
            self.new(0)


if __name__ == '__main__':
    unittest.main()
