-- Isolated policy: no dispatcher, production changes or engine event callbacks.
-- One event must describe a whole platoon with verified combat-caused losses.
function NewPressureState()
    return { bonus=0, seen={} }
end

function RegisterCombatPlatoonLoss(state, event)
    if not event.instance or state.seen[event.instance] then return false end
    if not event.fullyDestroyed or not event.allDeathsVerifiedCombat then return false end
    if event.disbanded or event.reassigned or event.phaseEnded then return false end
    state.seen[event.instance] = true
    state.bonus = state.bonus + 1
    return true
end

function PressureAvailable(state, baseLimit, active, pending)
    local available = baseLimit + state.bonus - active - pending
    if available < 0 then return 0 end
    return available
end
