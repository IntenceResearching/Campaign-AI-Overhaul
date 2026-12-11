"""Validate saved, whitelisted evidence of ONE user's successful Meltdown run.

These checks do not run FAF or the mod, and are NOT evidence of general mission
compatibility. Production migration behavior is tested separately on Lua stubs
in test_logical_objective_tracking.py. Entity IDs may be reused within a game.
"""
import json
from collections import Counter
from pathlib import Path
import unittest

FIXTURE = json.loads((Path(__file__).parent / 'fixtures/meltdown-28247042-objectives.json').read_text())
EVENTS = FIXTURE['events']


def follow_objective(tag):
    slots = []
    current = {}
    progress = []
    for event in EVENTS:
        if event.get('objective') != tag:
            continue
        kind = event['event']
        if kind == 'target_registered':
            assert event['old'] not in current
            slot = {'chain': [(event['old'], event['old_bp'])], 'terminal': None}
            slots.append(slot)
            current[event['old']] = slot
        elif kind == 'upgraded':
            # Delete the old current identity before accepting a later entity ID
            # reuse. A global old->new graph would incorrectly form a cycle.
            slot = current.pop(event['old'])
            assert slot['terminal'] is None
            assert slot['chain'][-1] == (event['old'], event['old_bp'])
            assert event['new'] not in current
            slot['chain'].append((event['new'], event['new_bp']))
            current[event['new']] = slot
        elif kind in ('killed', 'reclaimed', 'captured'):
            slot = current.pop(event['old'])
            assert slot['terminal'] is None
            slot['terminal'] = event
        elif kind.startswith('progress:'):
            value, _, total = kind.removeprefix('progress:').partition(':total=')
            n, required = map(int, value.split('/'))
            assert n == sum(s['terminal'] is not None for s in slots)
            assert int(total) == len(slots)
            assert required == len(slots)  # recorded case is a 100% objective
            progress.append(n)
    return slots, current, progress


class MeltdownRecordedEvidenceTests(unittest.TestCase):
    def test_m1_fourteen_original_slots_completed_once_after_ten_replacements(self):
        self.assertEqual([e['line'] for e in EVENTS], sorted(e['line'] for e in EVENTS))
        slots, current, progress = follow_objective('Objective0')
        self.assertEqual(len(slots), 14)
        self.assertEqual(sum(len(s['chain']) - 1 for s in slots), 10)
        self.assertEqual(sum(len(s['chain']) > 1 for s in slots), 8)
        self.assertEqual(progress, list(range(1, 15)))
        self.assertEqual(current, {})
        self.assertEqual(max(s['terminal']['line'] for s in slots), 48536)
        self.assertEqual(EVENTS[-3]['event'], 'progress:14/14:total=14')

    def test_missing_order_core_transitions_match_objective_adapter_evidence(self):
        core = [e for e in EVENTS if e['tag'] == 'COOP_UNIT_REPLACEMENT']
        adapter = [e for e in EVENTS if e.get('event') == 'upgraded']
        self.assertEqual(len(core), 10)
        self.assertTrue(all(e['order'] == 'nil' and e['result'] == 'notified' for e in core))
        keys = lambda events: Counter((e['old'], e['old_bp'], e['new'], e['new_bp']) for e in events)
        self.assertEqual(keys(core), keys(adapter))
        first_kill = min(e['line'] for e in EVENTS if e.get('event') == 'killed')
        self.assertLess(max(e['line'] for e in adapter), first_kill)
        # follow_objective also checks every progress against real terminal events.
        self.assertEqual(follow_objective('Objective0')[2][0], 1)

    def test_reused_entity_id_is_still_one_logical_target(self):
        slots, _, _ = follow_objective('Objective0')
        slot = next(s for s in slots if s['chain'][0][0] == 2097182)
        self.assertEqual(slot['chain'], [(2097182, 'xsb0101'), (2097308, 'xsb0201'), (2097182, 'xsb0301')])
        self.assertEqual(slot['terminal']['old'], 2097182)
        self.assertEqual(slot['terminal']['old_bp'], 'xsb0301')

    def test_next_objective_registration_is_not_a_second_completion(self):
        slots, current, progress = follow_objective('Objective1')
        self.assertEqual(len(slots), 1)
        self.assertEqual(len(current), 1)
        self.assertEqual(progress, [])
        self.assertIsNone(slots[0]['terminal'])


if __name__ == '__main__':
    unittest.main()
