"""T7/T11: ProjectRoom and AvailableAtHome are deterministic fail-closed limits.

Regression on the current code (Z5 prescribes NO logic change): ProjectRoom
returns false once it has inspected more than 16 reservation entries and
counts fully below that; AvailableAtHome returns 0 past eight members and
counts fully below that. The iteration order of the underlying tables must
not change either outcome (TZ section 5): the tests run each scenario
against two independently built key sets (different unit objects), so any
pairs()-order dependence would show up as differing results.
"""
import unittest
from pathlib import Path

from lupa import LuaRuntime
from test_engineer_production_recon import MOD, bonus_runtime


class Z5DeterministicLimitsTests(unittest.TestCase):
    def setUp(self):
        self.lua = bonus_runtime()
        self.bonus = self.lua.execute((MOD / 'lua/CoopBonusFactoryEngineers.lua').read_text())
        self.lua.execute('''
            leader = { guards = {}, GetGuards = function(self) return self.guards end }
            home = { Army = 3 }
        ''')

    def unit(self, name):
        u = self.lua.eval(
            '{EntityId = "%s", Army = 3, Dead = false, '
            'GetGuardedUnit = function(self) return self.guarded end}' % name)
        u['guarded'] = self.lua.eval('home')
        return u

    def unit_set(self, tag, count):
        return [self.unit('%s%d' % (tag, index)) for index in range(count)]

    def test_t7_project_room_is_false_for_20_entries_in_both_key_sets(self):
        manager = self.lua.table()
        leader = self.lua.eval('leader')
        for tag in ('u', 'v'):
            reservations = self.lua.table()
            for u in self.unit_set(tag, 20):
                reservations[u] = self.lua.eval('{leader = leader, untilTime = 10}')
            manager['CoopConstructionAssistReservations'] = reservations
            self.assertFalse(bool(self.bonus['ProjectRoom'](manager, leader)), tag)

    def test_t7_project_room_counts_two_matches_identically_below_the_cap(self):
        manager = self.lua.table()
        leader = self.lua.eval('leader')
        results = []
        for tag in ('u', 'v'):
            reservations = self.lua.table()
            units = self.unit_set(tag, 16)
            for index, u in enumerate(units):
                entry = self.lua.eval('{leader = leader, untilTime = 10}')
                if index in (3, 7):
                    reservations[u] = entry
            manager['CoopConstructionAssistReservations'] = reservations
            results.append(bool(self.bonus['ProjectRoom'](manager, leader)))
        # Two admitted observations + zero guards -> the count reaches the
        # limit of 2, so the room is closed -- identically on both key sets.
        self.assertEqual(results, [False, False])

    def test_t7_project_room_counts_one_match_identically_below_the_cap(self):
        manager = self.lua.table()
        leader = self.lua.eval('leader')
        results = []
        for tag in ('u', 'v'):
            reservations = self.lua.table()
            units = self.unit_set(tag, 16)
            for index, u in enumerate(units):
                if index == 5:
                    reservations[u] = self.lua.eval('{leader = leader, untilTime = 10}')
            manager['CoopConstructionAssistReservations'] = reservations
            results.append(bool(self.bonus['ProjectRoom'](manager, leader)))
        self.assertEqual(results, [True, True])

    def test_t7_project_room_fail_closed_on_two_guards(self):
        manager = self.lua.table()
        leader = self.lua.eval('leader')
        leader['guards'] = self.lua.table(self.unit('g1'), self.unit('g2'))
        reservations = self.lua.table()
        for u in self.unit_set('u', 16):
            reservations[u] = self.lua.eval('{leader = leader, untilTime = 10}')
        manager['CoopConstructionAssistReservations'] = reservations
        self.assertFalse(bool(self.bonus['ProjectRoom'](manager, leader)))

    def test_t11_available_at_home_is_zero_past_eight_in_both_key_sets(self):
        state = self.lua.table()
        state['loans'] = self.lua.table()
        results = []
        for tag in ('h', 'k'):
            members = self.lua.table()
            for u in self.unit_set(tag, 12):
                members[u] = True
            homeMembers = self.lua.table()
            homeMembers[self.lua.eval('home')] = members
            state['homeMembers'] = homeMembers
            results.append(self.bonus['AvailableAtHome'](state, self.lua.eval('home')))
        self.assertEqual(results, [0, 0])

    def test_t11_available_at_home_counts_fully_below_eight(self):
        state = self.lua.table()
        state['loans'] = self.lua.table()
        results = []
        for tag in ('h', 'k'):
            members = self.lua.table()
            for u in self.unit_set(tag, 7):
                members[u] = True
            homeMembers = self.lua.table()
            homeMembers[self.lua.eval('home')] = members
            state['homeMembers'] = homeMembers
            results.append(self.bonus['AvailableAtHome'](state, self.lua.eval('home')))
        self.assertEqual(results, [7, 7])

    def test_t11_a_loaned_member_does_not_count(self):
        state = self.lua.table()
        members = self.lua.table()
        units = self.unit_set('h', 5)
        for u in units:
            members[u] = True
        state['loans'] = self.lua.table()
        state['loans'][units[1]] = True
        homeMembers = self.lua.table()
        homeMembers[self.lua.eval('home')] = members
        state['homeMembers'] = homeMembers
        self.assertEqual(self.bonus['AvailableAtHome'](state, self.lua.eval('home')), 4)


if __name__ == '__main__':
    unittest.main()
