# TRACE1.1 — исправление загрузки TRACE1.0

## Что произошло

В пользовательском `game_28242691.log` (FAF sim 3841 `f643861f1a37c4f7d72d66582d7cd495c442a515`, co-op v66) диагностический модуль TRACE1.0 не загрузился: `coopaidiagnostics.lua(72): unexpected symbol near '...'`. После этого появились ошибки обращения к `Enabled`/`Snapshot` в AttackManager и campaign-ai/PBM; потоки не работали. Сборка TRACE1.0 нарушила работу AI. Это **наш дефект**, не ошибка пользователя и не доказательство проблемы миссии/мода Dhomie. Опции в логе были включены; это не причина отказа загрузки. Отдельные UI LazyVar и BrewLAN localisation warnings не объясняются этим исправлением.

Исправлено: вместо `{...}` и `unpack` `TraceValue` принимает один optional argument; заменены добавленные `#units` на `table.insert` / `table.getn`. Никакой дополнительной смены поведения строителей, capture, транспортов и лимитов относительно TRACE1.0 не делалось. Опциональная трасса и все ограничения описаны в `TRACE1.0-TEST.md`; UID `coop_ai_mod_v21`, имя **Coop AI Adjustments [TRACE1.1 TEST]**, маркер `revision=trace1.1`.

## Проверки

**Изолированно (2):** 37/37 Python/Lupa и обычный Lua 5.0 probes PASS. Построен Lua 5.0 upstream `lua/lua` tag `v5.0`, commit `762c7370376dbd13cd8aeb4d8c8da0bb153269c3`: его parser воспроизводит ту же ошибку на архиве TRACE1.0, принимает исправленный файл TRACE1.1; stub-запуск trace в Lua 5.0 выдаёт 25 выборок и передаёт параметр `Attached`. Остальные пробы используют Lupa и source FAF `f643861`. Обычный Lua 5.0 не является FAF LuaPlus и не доказывает совместимость sim/VFS, работоспособность команд или отсутствие desync.

При необходимости воспроизвести Lua 5.0-проверки:
```
mkdir -p .cache/python
python -m pip install --target .cache/python lupa
curl -L https://codeload.github.com/lua/lua/tar.gz/762c7370376dbd13cd8aeb4d8c8da0bb153269c3 | tar xz -C .cache
make -C .cache/lua-762c7370376dbd13cd8aeb4d8c8da0bb153269c3 CONFIG='-O2 -DLUA_COMPATUPSYNTAX -DUSE_TMPNAME' ARFLAGS=rv
# Положить точный FAF f643861 в .cache/fa для соответствующих проб
PYTHONPATH=.cache/python python -m unittest discover -s campaign-ai-overhaul-audit/tests -v
```

**В игре (3):** TRACE1.1 ещё не проверена. Пока не объявлять исходную проблему высадки или остановку AI исправленной.

## Короткий smoke test

1. Закрыть FAF и полностью заменить TRACE1.0 папкой из `downloads/Campaign_AI_Overhaul-trace1.1-test.zip`; две папки с UID `coop_ai_mod_v21` не держать рядом. Всем участникам одинаковые файлы; начать новую игру.
2. Проверить базовую работоспособность AI и старт: в game.log не должно быть ошибки загрузки `coopaidiagnostics.lua`, затем при включённой основной опции искать `revision=trace1.1`. Если AI снова не работает или есть traceback — **остановиться и передать полный лог**, не продолжать долгий тест.
3. Если короткий запуск прошёл, для расследования высадки включить обе опции: `Coop AI engineering and platoon diagnostics` и `Coop AI engineer attack trace`. Нужны `engineer_attack_trace` после dispatch, время высадки и отправки инженеров назад, полный лог и replay. При отсутствии трассы после первых подходящих dispatch проверить значение опций; не считать отсутствие строк доказательством отсутствия симптома. Подробнее — `TRACE1.0-TEST.md`.
