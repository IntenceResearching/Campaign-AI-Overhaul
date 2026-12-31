-- [DESYNC-FIX Z6] единственная точка RNG движка + счётчик draw для диагностики.
-- Тик: в FAF нет CurrentTick(); в симе есть GetGameTick(). Читаем через
-- rawget(getfenv(), ...) под pcall — тот же приём, что RosterWatch.ReadTick
-- в SCD: чтение отсутствующего глобала в strict-окружении бросает ошибку,
-- а `CurrentTick and ...` бросит ещё до любой проверки.
local CoopRandom = {}
local Draws, DrawTick = 0, -1

local function SafeTick()
    local ok, fn = pcall(function() return rawget(getfenv(), "GetGameTick") end)
    if not ok or type(fn) ~= "function" then return -1 end
    local ok2, tick = pcall(fn)
    if ok2 and type(tick) == "number" then return tick end
    return -1
end

function CoopRandom.Int(lo, hi)
    local tick = SafeTick()
    if tick ~= DrawTick then DrawTick, Draws = tick, 0 end
    Draws = Draws + 1
    return Random(lo, hi)
end

-- Выбор из МАССИВА (никаких pairs). Пустой массив: вызывающие места
-- гарантируют непустоту (см. Z6f/Z6g); nil вместо ошибки Random(1,0)
-- оставлен как страховка, а не штатный путь.
function CoopRandom.OfArray(array)
    local n = table.getn(array)
    if n < 1 then return nil end
    return array[CoopRandom.Int(1, n)]
end

function CoopRandom.Report(army)
    if CoopRandom.Debug then
        LOG(string.format("[COOP_RNG] tick=%s army=%s draws=%d", tostring(DrawTick), tostring(army), Draws))
    end
end

CoopRandom.Debug = false    -- включать только в тестовой сборке (лог 28320264 уже 74 МБ)
return CoopRandom
