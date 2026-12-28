# OBJECTIVETRACKING1.0 TEST (v29)

> Историческая инструкция v29. В game_28245861 и regression test обнаружен пропуск lost-order делегирования. Текущая сборка: [OBJECTIVETRACKING1.1 v30](OBJECTIVETRACKING1.1-TEST.md). Нижеследующие результаты относятся только к v29.

Переработка PR #14: сохранять цели **при включённых upgrades**, а не отключать улучшения как обход проблемы. Это проверенная на Lua-заглушках реализация для стандартных `SimObjectives.Kill`/`KillOrCapture` structure targets; подтверждения из FAF ещё нет.

## Установка и настройки

1. Скачать `downloads/Campaign_AI_Overhaul-bonus-factory-engineers-test.zip`, заменить старую папку мода. UID прежний: не включать две копии одновременно.
2. В списке должно быть **Coop AI Adjustments [OBJECTIVETRACKING1.0 TEST], v29** — не предыдущий OBJECTIVESAFETY1.0 v28.
3. `Idle factory auto-upgrade`: **Enabled** (новый default). `Experimental bonus factory engineers per factory`: например 4. Не требуется выключать upgrades.
4. Начать **новую игру** Meltdown (`x1ca_coop_004`). Уже потерянные callbacks старого save не восстанавливаются.

ZIP основан на архиве `5657294`, сохраняет его attackpressure/combined diagnostic menu. Не собирать этот вариант обычным zip всей source папки: текущая ветка имеет более старую базу остальных исходников. Для воспроизведения используется `tools/build_objective_safety_archive.py` (историческое имя сохранено).

SHA-256 ZIP:

```text
dbe6bef3f64037c6c8f82a2647c861c6aff12c0290b511be314d562b60fd8420
```

## Что проверять в игре

- После назначения M1 цели записать исходный счётчик и конкретные отмеченные здания. Не считать новые случайные здания частью исходной цели.
- Дать нескольким исходным фабрикам завершить T1→T2→T3. Счётчик **не должен увеличиваться**; указатель/значок должен следовать за replacement.
- Уничтожать именно эти replacements: каждое должно увеличить счётчик один раз. Поздний reclaim/повторное событие не должно добавлять второй результат.
- Отдельно: прерванный upgrade, гибель исходного здания до завершения; capture/given — только если удобно воспроизводимы без смешивания результатов основного теста.
- Сохранить полный game log и отдельно сообщить видимый счётчик. Необходима реальная игровая проверка native lifecycle, UI и совместимости активных sim-модов.

## Новые маркеры лога

Префикс: `[COOP_OBJECTIVE_UPGRADE]`.

- `event=hook_loaded revision=objectivetracking1.0` — загрузился objective hook.
- `event=registered objective=... kind=KillOrCapture` — стандартная цель подключена.
- `event=upgraded old=<entity> old_bp=<bp> new=<entity> new_bp=<bp>` — logical target перенесён; это **не** progress/kill.
- `event=killed` / `reclaimed` / `captured` — terminal callback logical target.
- `event=progress:N/M:total=...` — реальный вызов штатного objective progress.
- `event=given` — штатная передача владельца сохранена.
- `event=error` либо `unsupported objective shape` — проблему не скрывать и игру не объявлять успешно исправленной; прислать лог.

Логирование ограничено 128 событиями на цель; пропуск поздних событий после лимита не доказывает их отсутствия. Это узкая диагностика целей, не изменение общей diagnostic option.

## Подтверждено вне игры

- **149/149** repository tests PASS, без skips; из них **25** новых migration probes на реальных Lua-функциях/классе FAF и заглушках native движка.
- Для Kill и KillOrCapture: 14 целей × T1→T2→T3 → progress 0; последующие реальные Kill → 14/14, completion один раз.
- Отмена/partial/death during upgrade, capture/reclaim/given, thresholds, общие Units arrays, stale callbacks/blips, named registry и сохранность campaign-cheat OnCreate.
- **14/14** архивных attack-pressure probes PASS с документированной diagnostic-stub адаптацией; AttackManager и adapters побайтово не менялись относительно 5657294.
- Lua 5.0 syntax gate затронутых Lua-файлов PASS.

Команды:

```sh
.cache/audit-venv/bin/python -m unittest discover -s campaign-ai-overhaul-audit/tests -v
.cache/audit-venv/bin/python campaign-ai-overhaul-audit/tools/test_objective_safety_release.py
python campaign-ai-overhaul-audit/tools/build_objective_safety_archive.py
```

Где нужны прежним тестам внешние fixtures: точный FAF `f643861f1a37c4f7d72d66582d7cd495c442a515` в `.cache/fa` и `.cache/audit/fa-f643861f1a37c4f7d72d66582d7cd495c442a515`; стандартный Lua 5.0 — по инструкции TRACE1.1-TEST.md. Новые objective fixtures сохранены в tests/fixtures и работают offline. Исторический ZIP 5657294 можно передать сборщику через `--baseline`, historical pressure tests — runner через `--test-source`.

## Ограничения

Это не универсальный переписыватель всех миссионных скриптов: собственные arrays/closures, прямые вызовы callbacks, другие objective kinds и upgrade states стороннего мода без общего Unit.OnStopBuild требуют отдельной поддержки. Не расширяем цель до «все структуры категории на карте». Настоящий native NotifyUpgrade, save/load, multiplayer и deployed map/mod payloads пока не проверены в игре.

[Разбор лога 28245758, метод и scope исправления](evidence/objective-tracking1.0-game-28245758.md). Полный вывод: `evidence/objective-tracking-static-tests.txt`; пример `evidence/objective-tracking-stub-trace.txt` явно получен в заглушках, не в FAF.
