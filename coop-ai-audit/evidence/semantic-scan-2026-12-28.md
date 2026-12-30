# Перепрогон семантического скана (2026-12-28)

Скрипт: `/tmp/semanticscan.py Campaign_AI_Overhaul` (правила ENGINE-RULES E-1, E-5, E-7, E-33, E-34, E-38). Всего 63 попадания. Разбор ниже выполнен чтением кода, в игре не проверен.

## E-34 math.mod: знак по делимому (9 попаданий)
- `objectives2.lua` 259, 329, 347, 367, 563 — делимое: счётчики и время, неотрицательные. **Безопасно.**
- `CoopAttackLifecycle.lua` 209 — `sample`, начинается с 1. **Безопасно.**
- `CoopBonusFactoryEngineers.lua` 548, `CoopStructureAutoUpgrade.lua` 343 — хэш имени по `string.byte`, неотрицательный. **Безопасно.**
- `CoopBonusFactoryEngineers.lua` 644: `math.mod(unit.EntityId, AssistantCheckTicks)`. Делимое — `EntityId`. По ENGINE-RULES E-7 `EntityId` может быть строкой; нечисловая строка приведёт к ошибке. **Требует проверки в рантайме** (тип `EntityId` в FAF). Предложение: `tonumber` с запасным значением.

## E-33 GetGameTime() — строка (1)
- `objectives2.lua:126` — используется как `%s`. **Безопасно.**

## E-5 GetPosition на мёртвом хэндле (13 попаданий)
- `BaseManagerPlatoonThreads.lua` 1121 — вызов у `aiBrain.BaseManagers[...]`, а не у юнита: это метод базы. **Безопасно.**
- `BaseManagerPlatoonThreads.lua` 1154, 1222, 1434, 1481 — юниты взяты из живого списка в том же вызове, без `yield` между проверкой и вызовом. **Безопасно в текущем коде, но хрупко.**
- `AttackManager.lua` 394, `ScenarioPlatoonAI.lua` 347, 600, 602, `campaign-ai.lua` 975, `BomberEscort_EditorFunctions.lua` 72 — юниты из пула или платуна в той же итерации. **Безопасно при условии, что нет `yield`.** Проверка по списку не делалась.
- `CoopAirUnitTrace.lua` 61 — обёрнуто в `pcall`. **Безопасно.**
- **`CoopBonusFactoryEngineers.lua` 515 — РИСК.** `selection.leader` кэшируется в `state.selection` между вызовами. Проверка живости лидера есть только при создании выборки (строка 501–506), а при повторном использовании кэша `selection.leader:GetPosition()` вызывается без проверки `Dead`. Если лидер погиб между вызовами, будет ошибка. **Предлагаемое исправление:** в начале ветки кэша сбрасывать `state.selection`, если `selection.leader.Dead`. Не применено.

## E-38 GetNumBuildOrders (7 попаданий)
- `BaseManager.lua` 478, 519; `campaign-ai.lua` 481, 490, 602, 607; `CoopStructureAutoUpgrade.lua` 88.
- Счётчик учитывает заказ до окончания постройки (по правилу E-38). Здесь он используется как признак «фабрика занята», а не как точное число заказов. **Семантически ожидаемо**, но ограничение задокументировано: помощь через `GetCommandQueue` сюда не входит.

## E-1 type(x) == 'function' (8 попаданий)
- `AttackManager.lua` 445, `BaseManagerPlatoonThreads.lua` 563, 638, 648, `SimPingGroup.lua` 55, `CoopObjectiveTracking.lua` 254, `CoopUnitReplacement.lua` 26–27.
- Проверка не пропускает C-функции движка, если в ENGINE-RULES E-1 для них возвращается `'cfunction'`. Callback-и в этих местах — Lua-функции мода, поэтому риск низкий. **Рекомендация:** при появлении callback-а из движка заменить на `callable()`. Не применено.

## E-7 сравнение EntityId (3 попадания)
- `campaign-ai.lua` 310, `CoopBonusFactoryEngineers.lua` 522, `CoopStructureAutoUpgrade.lua` 331.
- Сравнение `==`/`~=` и порядок `<` по `EntityId`. Для строк работает лексикографически, для чисел — численно; смешивания типов в одной сравнении нет. **Безопасно при условии однородного типа.**

## Итог
- Явный риск: 1 (`CoopBonusFactoryEngineers.lua:515`, кэшированный лидер).
- Требует проверки в рантайме: 1 (`CoopBonusFactoryEngineers.lua:644`, тип `EntityId` в `math.mod`).
- Остальные — безопасно по чтению кода, либо низкий риск.
