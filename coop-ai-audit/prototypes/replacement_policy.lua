-- Isolated policy, not connected to production, unit death or BaseManager.
-- Observation fields are supplied by a future adapter and must be verified.
function ReplacementDecision(o)
    if not o.oldAlive or not o.oldOrdinaryEngineer or o.oldSacu then return 'ignore' end
    if not o.baseActive or o.armyCapFull then return 'hold' end
    if o.replacementAccepted and o.replacementAlive and o.replacementOrdinaryEngineer
        and not o.replacementSacu and o.replacementHigherTech and o.replacementAtSameBase then
        return 'eligible_to_retire'
    end
    if o.pendingReplacement then return 'wait_pending' end
    if not o.producerAlive or not o.producerCanBuildSuitableReplacement then return 'hold' end
    if not o.productionSlotAvailable then return 'hold' end
    return 'request_one'
end
