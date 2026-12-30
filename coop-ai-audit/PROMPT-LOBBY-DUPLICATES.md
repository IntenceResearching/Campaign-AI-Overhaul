# Промпт для независимого анализа: дубли CAIO-опций в лобби

Скопируйте блок ниже целиком. Ссылки даны на закреплённый коммит ветки
`c49d3aa6dce4abb9005c291607b461e2871dbe6c` и на точную базу FAF
`f643861f1a37c4f7d72d66582d7cd495c442a515`.

---

Разбери баг мода Campaign AI Overhaul (FAF co-op campaign): в диалоге настроек
лобби опция `CAIO:OPT Revenge batches per lost attack squad` выводится 4–7 раз с
пустыми значениями, остальные 17 CAIO-опций — по одному разу. Баг сохраняется в
v63, то есть не исправлен ни v61 (регистрация наших опций прямо в стоковый
`lobbyOptions.AIOpts` с дедупом по ключу и пустой возвращаемый `AIOpts`), ни v63
(`dedupeStockOpts` удаляет повторные записи из стокового списка,
`noDuplicateKeys` проверяет результат чтением). Найди точную механическую
причину: какой коллектор / вызов `import` / окружение модуля / источник
`scenarioInfo.options` создаёт повторные строки и почему оба фикса не достигли
списка, который реально рисует UI. Опиши проверяемое исправление без RNG и без
второго dispatcher, с указанием строк исходников и набора проверок в игре/логе.
Различай «доказано исходником» и «требует игрового подтверждения».

Правила движка: [import.lua (__modules, lower(), env модуля __index=_G)](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/system/import.lua#L104-L165),
[MODS.LUA (новый uid на релиз)](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/MODS.LUA#L40-L60),
[lobby.lua:88 local AIOpts](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/lobby/lobby.lua#L88),
[ImportModAIOptions (дедуп по key)](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/lobby/lobby.lua#L115-L150),
[RefreshOptionDisplayData](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/lobby/lobby.lua#L4644-L4650),
[addOptionsFrom(AIOpts)](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/lobby/lobby.lua#L4800-L4812),
[mapselect.lua RefreshOptions (OptionSource[3], без дедупа)](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/dialogs/mapselect.lua#L747-L760),
[lobbyOptions.lua AIOpts](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/lobby/lobbyOptions.lua#L709),
[PR #7580 custom lobby](https://github.com/FAForever/fa/pull/7580) / [optionutil.lua](https://github.com/FAForever/fa/blob/a8df4ec1d02a9ee0029476ddbd04148ead3fd53a/lua/ui/optionutil.lua),
[PSG ENGINE-RULES.md (E-1…E-44, Lua 5.0/LuaPlus, E-3, E-41/E-42)](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/main/docs/ENGINE-RULES.md).

Репозиторий: [ветка](https://github.com/IntenceResearching/Campaign-AI-Overhaul/tree/arena/2cbc79e5-campaign-ai-overhaul),
[опционный файл мода (registeredOpts, stockLobbyOptions, runGuard, dedupeStockOpts)](https://github.com/IntenceResearching/Campaign-AI-Overhaul/blob/c49d3aa6dce4abb9005c291607b461e2871dbe6c/Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua#L289-L488),
[LOBBY-DUPLICATES-FIX.md (+ «Поправка v63»)](https://github.com/IntenceResearching/Campaign-AI-Overhaul/blob/c49d3aa6dce4abb9005c291607b461e2871dbe6c/coop-ai-audit/LOBBY-DUPLICATES-FIX.md),
[HANDOFF-LOBBY-DUPLICATES.md](https://github.com/IntenceResearching/Campaign-AI-Overhaul/blob/c49d3aa6dce4abb9005c291607b461e2871dbe6c/coop-ai-audit/HANDOFF-LOBBY-DUPLICATES.md),
[скриншот 1](https://github.com/IntenceResearching/Campaign-AI-Overhaul/blob/c49d3aa6dce4abb9005c291607b461e2871dbe6c/coop-ai-audit/evidence/lobby-duplicate-revenge-1.png) /
[скриншот 2](https://github.com/IntenceResearching/Campaign-AI-Overhaul/blob/c49d3aa6dce4abb9005c291607b461e2871dbe6c/coop-ai-audit/evidence/lobby-duplicate-revenge-2.png),
[тесты регистрации](https://github.com/IntenceResearching/Campaign-AI-Overhaul/blob/c49d3aa6dce4abb9005c291607b461e2871dbe6c/coop-ai-audit/tests/test_lobby_option_registration.py),
[Changelog (v61–v63)](https://github.com/IntenceResearching/Campaign-AI-Overhaul/blob/c49d3aa6dce4abb9005c291607b461e2871dbe6c/Campaign_AI_Overhaul/Changelog.md),
[архив v63](https://github.com/IntenceResearching/Campaign-AI-Overhaul/blob/c49d3aa6dce4abb9005c291607b461e2871dbe6c/downloads/Campaign_AI_Overhaul-v63.zip).

Ограничения: только Lua 5.0/LuaPlus, один ключ `CAIOTraceMode`, не ломать
fail-safe v60 (валидный `AIOpts` назначается до guard, все чужие записи под
`pcall`), не менять PBM/AM и патрульные маршруты, не добавлять RNG.
