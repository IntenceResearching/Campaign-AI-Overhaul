"""FROZEN v32 negative admission probes, NOT proof of a fix or a FAF run.

Retain these historical failures even when a future source version changes its
admission policy. Reuse only deterministic unit stubs from the production tests.
"""
import hashlib
import json
from pathlib import Path
import unittest
import zipfile

from test_structure_auto_upgrade import runtime, ROOT

ARCHIVE = ROOT / 'downloads/Campaign_AI_Overhaul-structure-upgrades-test.zip'
SHA = '64f50bf14dbaf5921d8716df0d94754e7eec88a763c4f48a0a26f9d0732aa15f'


def v32_runtime():
    assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == SHA
    lua = runtime()
    lua.execute('import=function() return replacement end')
    with zipfile.ZipFile(ARCHIVE) as z:
        lua.globals().upgrades = lua.execute(z.read('Coop_AI_Mod/lua/CoopStructureAutoUpgrade.lua').decode())
    return lua


class FrozenV32NonfactoryAdmissionTests(unittest.TestCase):
    def test_pinned_initial_spawn_path_leaves_named_structure_ineligible(self):
        fixture = json.loads((Path(__file__).parent / 'fixtures/faf-initial-structure-registration.json').read_text())
        lua = v32_runtime()
        source = fixture['source'].replace('function BM:SpawnGroup(', 'function SpawnGroup(self,')
        source = source.replace('for _, v in unitGroup do', 'for _, v in pairs(unitGroup) do')
        lua.execute(source)
        lua.execute('''
            local u=New(1,'initial_sensor','sensor_next'); u.BaseName=nil
            ScenarioUtils={CreateArmyGroup=function() return {u} end}
            SpawnGroup(manager,'MaintainedGroup',false,false)
            assert(u.UnitName=='N1' and ScenarioInfo.UnitNames[3].N1==u and u.BaseName==nil)
            Scan(); assert(#orders==0) -- known loss, NOT intended future behavior
            u.BaseName='B'; Scan(); assert(#orders==1)
        ''')

    def test_achieved_map_final_is_permanently_reserved_in_v32(self):
        lua = v32_runtime()
        lua.execute('''
            local u=New(1,'arbitrary_mex_middle','arbitrary_mex_next',2)
            manager.UpgradeTable={{UnitName=u.UnitName,FinalUnit=u.UnitId}}
            Scan(100); assert(#orders==0)
        ''')

    def test_actual_log_confirms_permission_but_not_worker_or_nonfactory_orders(self):
        summary=json.loads((ROOT/'campaign-ai-overhaul-audit/evidence/game-28247222-nonfactory-summary.json').read_text())
        self.assertEqual(summary['counts']['[COOP_STRUCTURE_UPGRADE]'],0)
        self.assertEqual(summary['counts']['Error running lua script:'],0)
        self.assertEqual(summary['counts']['[COOP_UNIT_REPLACEMENT]'],8)
        options=[e['text'] for e in summary['evidence'] if 'GameOption' in e['text']]
        # GameOption fields are tab-separated.
        self.assertTrue(any('CoopStructureAutoUpgrade\t2' in line for line in options))
        core=[e['text'] for e in summary['evidence'] if '[COOP_UNIT_REPLACEMENT]' in e['text']]
        self.assertTrue(all('source=factory_state' in line for line in core))


if __name__ == '__main__':
    unittest.main()
