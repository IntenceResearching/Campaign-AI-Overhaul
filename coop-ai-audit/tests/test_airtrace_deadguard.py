import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = (ROOT / 'Campaign_AI_Overhaul/lua/CoopAirUnitTrace.lua').read_text(encoding='utf-8')


def _section(start, end_marker):
    i = MODULE.index(start)
    j = MODULE.index(end_marker, i)
    return MODULE[i:j]


class AirTraceDeadGuardTests(unittest.TestCase):
    """Regression (games 28344412/28344434): engine getters raise on
    destroyed units (entity/idle/queue=read_error per dead tracked
    aircraft per beat), and this engine build prints a full thread
    dump per raise even inside pcall - the lag/freeze with traces on."""

    def test_callable_validated_before_invocation(self):
        self.assertIn('local function Callable(value)', MODULE)
        self.assertGreaterEqual(MODULE.count('if not Callable(callable)'), 3)

    def test_unitline_checks_dead_before_getters(self):
        body = _section('local function UnitLine', 'local function UnitArmy')
        self.assertLess(body.index('unit.Dead'), body.index("Read(unit, 'GetEntityId')"))
        self.assertIn("'dead=true'", body)

    def test_beat_stops_sampling_dead_units(self):
        body = _section('function Beat', '-- Exposed for tests')
        self.assertIn('entry.samples = MAX_SAMPLES', body)
        self.assertIn('entry.unit.Dead', body)

    def test_position_type_guards_result_before_indexing(self):
        body = _section('local function Position', 'local function Blueprint')
        self.assertLess(body.index("type(value) ~= 'table'"), body.index('string.format'))


if __name__ == '__main__':
    unittest.main()
