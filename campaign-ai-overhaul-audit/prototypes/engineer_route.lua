-- Isolated decision prototype only: not loaded by the mod or game.
-- Caller must search for a usable target at every observation, including while moving.
-- A visit counts only after arrival. A blocked route is not a completed search.
function NewEngineerRoute(pointCount)
    assert(type(pointCount) == 'number' and pointCount > 0 and pointCount == math.floor(pointCount))
    return { count = pointCount, index = 1, visits = 0, moving = false, status = 'search' }
end

function StepEngineerRoute(state, observation)
    if state.status ~= 'search' then return state.status end
    if observation.target then
        state.status = 'target'
        return 'target'
    end
    if observation.lost then
        state.status = 'lost'
        return 'lost'
    end
    if state.moving then
        if observation.arrived then
            state.visits = state.visits + 1
            state.moving = false
            if state.visits >= 2 * state.count then
                state.status = 'return_to_pool'
                return state.status
            end
            state.index = math.mod(state.index, state.count) + 1
        elseif observation.blocked then
            state.status = 'blocked'
            return 'blocked'
        else
            return 'observe'
        end
    end
    state.moving = true
    return 'move', state.index
end
