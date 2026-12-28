"""Pure decisions only, no game integration or event-source guarantees."""
import unittest
from lupa import LuaRuntime
from test_source_probes import ROOT


class PolicyPrototypeTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime()
        for path in ['replacement_policy.lua','attack_pressure.lua']:
            self.lua.execute((ROOT/'campaign-ai-overhaul-audit/prototypes'/path).read_text())
        self.lua.execute('''
            o={oldAlive=true,oldOrdinaryEngineer=true,producerAlive=true,
               producerCanBuildSuitableReplacement=true,productionSlotAvailable=true,baseActive=true}
        ''')

    def test_replacement_waits_for_actual_acceptance(self):
        self.assertEqual(self.lua.eval('ReplacementDecision(o)'),'request_one')
        self.lua.execute('o.pendingReplacement=true')
        self.assertEqual(self.lua.eval('ReplacementDecision(o)'),'wait_pending')
        self.lua.execute('o.replacementAlive=true; o.replacementOrdinaryEngineer=true; o.replacementHigherTech=true; o.replacementAtSameBase=true')
        self.assertEqual(self.lua.eval('ReplacementDecision(o)'),'wait_pending')
        self.lua.execute('o.replacementAccepted=true')
        self.assertEqual(self.lua.eval('ReplacementDecision(o)'),'eligible_to_retire')

    def test_sacu_dead_no_producer_and_cap_full_never_retire(self):
        self.lua.execute('o.replacementAccepted=true; o.replacementAlive=true; o.replacementOrdinaryEngineer=true; o.replacementHigherTech=true; o.replacementAtSameBase=true; o.armyCapFull=true')
        self.assertEqual(self.lua.eval('ReplacementDecision(o)'),'hold')
        self.lua.execute('o.armyCapFull=false; o.replacementSacu=true; o.pendingReplacement=true')
        self.assertEqual(self.lua.eval('ReplacementDecision(o)'),'wait_pending')
        self.lua.execute('o.pendingReplacement=false; o.producerCanBuildSuitableReplacement=false')
        self.assertEqual(self.lua.eval('ReplacementDecision(o)'),'hold')
        self.lua.execute('o.oldAlive=false')
        self.assertEqual(self.lua.eval('ReplacementDecision(o)'),'ignore')

    def test_pressure_counts_verified_loss_once_and_pending(self):
        self.lua.execute('''
            s=NewPressureState(); event={instance={},fullyDestroyed=true,allDeathsVerifiedCombat=true}
            first=RegisterCombatPlatoonLoss(s,event); second=RegisterCombatPlatoonLoss(s,event)
        ''')
        self.assertTrue(self.lua.eval('first and not second and s.bonus==1'))
        self.assertEqual(self.lua.eval('PressureAvailable(s,1,1,1)'),0)
        self.assertEqual(self.lua.eval('PressureAvailable(s,1,1,0)'),1)

    def test_disband_reassignment_and_unverified_loss_do_not_add(self):
        self.lua.execute('''
            s=NewPressureState(); a=RegisterCombatPlatoonLoss(s,{instance={},fullyDestroyed=true,allDeathsVerifiedCombat=true,disbanded=true})
            b=RegisterCombatPlatoonLoss(s,{instance={},fullyDestroyed=true,allDeathsVerifiedCombat=true,reassigned=true})
            c=RegisterCombatPlatoonLoss(s,{instance={},fullyDestroyed=true,allDeathsVerifiedCombat=false})
            d=RegisterCombatPlatoonLoss(s,{instance={},fullyDestroyed=true,allDeathsVerifiedCombat=true,phaseEnded=true})
        ''')
        self.assertTrue(self.lua.eval('not a and not b and not c and not d and s.bonus==0'))


if __name__ == '__main__': unittest.main()
