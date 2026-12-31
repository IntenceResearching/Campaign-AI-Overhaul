-- [DESYNC-FIX Z6] единственная точка RNG движка + счётчик draw для диагностики.
-- Тик: в FAF нет CurrentTick(); в симе есть GetGameTick(). Читаем через
-- rawget(getfenv(), ...) под pcall — тот же приём, что RosterWatch.ReadTick
-- в SCD: чтение отсутствующего глобала в strict-окружении бросает ошибку,
-- а `CurrentTick and ...` бросит ещё до любой проверки.
--
-- Экспорт — ТОЛЬКО глобалы окружения модуля (function Int/OfArray/Report).
-- Движковый import() возвращает ОКРУЖЕНИЕ модуля, а return-значение чанка
-- выбрасывает (PSG E-2): прежняя форма `local CoopRandom = {}` +
-- `return CoopRandom` была движку невидима — вызовы CoopRandom.Int/OfArray
-- уходили в отсутствующие глобалы и убивали PBM-потоки баз в первую секунду
-- (логи 28349583/28349901: campaign-ai.lua(2445) "OfArray"). Все остальные
-- модули мода экспортируются тем же приёмом (глобалы окружения).
local Draws, DrawTick = 0, -1

local function SafeTick()
    -- rawget обходит __index=_G, а GetGameTick живёт только в _G:
    -- сначала окружение модуля, затем _G (иначе тик всегда -1 и счётчик
    -- draw никогда не сбрасывается по тикам).
    local ok, fn = pcall(function()
        local fromEnv = rawget(getfenv(), "GetGameTick")
        if fromEnv == nil and type(_G) == "table" then
            fromEnv = rawget(_G, "GetGameTick")
        end
        return fromEnv
    end)
    if not ok or type(fn) ~= "function" then return -1 end
    local ok2, tick = pcall(fn)
    if ok2 and type(tick) == "number" then return tick end
    return -1
end

function Int(lo, hi)
    local tick = SafeTick()
    if tick ~= DrawTick then DrawTick, Draws = tick, 0 end
    Draws = Draws + 1
    return Random(lo, hi)
end

-- Выбор из МАССИВА (никаких pairs). Пустой массив: вызывающие места
-- гарантируют непустоту (см. Z6f/Z6g); nil вместо ошибки Random(1,0)
-- оставлен как страховка, а не штатный путь. Длина считается
-- ipairs-циклом, не table.getn (E-47: под LuaPlus getn помнит
-- устаревшую длину после insert/remove).
function OfArray(array)
    local n = 0
    for _ in ipairs(array) do n = n + 1 end
    if n < 1 then return nil end
    return array[Int(1, n)]
end

-- TODO(не установлено): Report ни к чему не подключён — в CAO нет
-- существующей точки тика ИИ-мозга (grep WaitTicks(1) по hook/+lua даёт
-- один хит — PBM-цикл campaign-ai.lua с каденцией WaitSeconds(BuildCheckInterval)
-- = 10 c, а не тик; OnAITick/OnThink/OnTick в дереве отсутствуют). Заводить
-- новый per-army тик-поток только ради диагностики — отдельное решение
-- владельца (нагрузка, игровая проверка), не входит в ядро Z6. До подключения
-- критерий ТЗ «ровно одна строка [COOP_RNG] на тик на армию» НЕ выполнен —
-- см. DESYNC-ZONES-REPORT.md Z6. Контракт Report при вызове (одна строка
-- tick/army/draws на вызов; вызывающий обязан вызывать ровно раз на тик на
-- армию, иначе строк задвоится) покрыт T8.
function Report(army)
    if Debug then
        LOG(string.format("[COOP_RNG] tick=%s army=%s draws=%d", tostring(DrawTick), tostring(army), Draws))
    end
end

Debug = false    -- включать только в тестовой сборке (лог 28320264 уже 74 МБ)
