# OBJECTIVETRACKING1.1 TEST — v30

> **Игровой baseline обновлён:** пользовательский `game_28247042.log` подтверждает Meltdown M1: 14 исходных целей, 10 переносов восьми фабрик (все с order=nil), затем progress 14/14 на реальных уничтожениях. Это успешный опорный случай, не гарантия других миссий. [Разбор четырёх наблюдений и следующий план](evidence/game-28247042-review.md). ZIP и gameplay v30 не менялись.

Общий механизм замены физических юнитов + отдельный адаптер стандартных миссионных целей. **Не исправление под конкретную карту или фракцию. Upgrades остаются включены.**

## Установка и тест

1. Скачать ZIP из PR #14: `downloads/Campaign_AI_Overhaul-bonus-factory-engineers-test.zip`. Заменить старую папку, не включать две копии с тем же UID.
2. Проверить marker **OBJECTIVETRACKING1.1 TEST, v30**. v29 имеет доказанный пропуск при делегировании upgrade без `order`.
3. Начать новую игру с `Idle factory auto-upgrade = Enabled`. Число bonus engineers выбирается независимо. Старые потерянные подписки из save автоматически не восстанавливаются.
4. На карте со стандартными Kill/KillOrCapture целями записать исходные отмеченные здания и счётчик. Проверить T1→T2→T3: счётчик не растёт, цель/указатель следует за заменой. Новые посторонние здания не становятся целями.
5. Уничтожить именно replacements: каждый terminal event должен дать ровно один результат. Отдельно проверить отмену upgrade, гибель в процессе, capture/given и reclaim, если карта позволяет.
6. Прислать полный game log и видимый счётчик. Нужна проверка цепочки модов, native lifecycle, UI, save/load и multiplayer в FAF.

Новый игровой запуск агентом **не выполнялся**. Сборка тестовая, а не объявленный универсальный игровой фикс.

## Архитектура и расширение

- `lua/CoopUnitReplacement.lua`: общий реестр наблюдателей физической идентичности. Не знает миссионных counters, категорий целей, карт, фракций и blueprint allowlists.
- `hook/lua/sim/units/{FactoryUnit,StructureUnit}.lua`: мосты общих `UpgradingState.OnStopBuild` **до** штатных NotifyUpgrade/Destroy. Контекст состояния подтверждает upgrade; `order` — диагностическое поле, оно может быть `nil`.
- `lua/CoopObjectiveTracking.lua`: адаптер существующих structure slots стандартных `SimObjectives.Kill`/`KillOrCapture`, их массивов, callbacks, named lookup и UI. Состав snapshot и штатные критерии/thresholds не расширяются.
- Прежний v29 мост `Unit.OnStopBuild` удалён; campaign-cheat Unit hook восстановлен побайтово к 5657294.

API для дополнительного адаптера:

```lua
local identity = registry.Register(unit, owner, onReplace, isActive)
```

`owner` — стабильный ненулевой ключ адаптера. Повторная регистрация того же owner на текущем unit возвращает ту же запись, не меняя callbacks. `identity.current` следует за подтверждёнными replacements; объект записи — стабильный logical handle. `onReplace(old, new)` переносит только принадлежащие адаптеру данные. Опциональный `isActive(current)` отключает неактуальную подписку. Оба callbacks должны быть синхронными, без yield. После terminal event адаптер сам закрывает свою логическую цель; core не выдумывает её семантику.

Core проверяет фактическую пару `old.UnitBeingBuilt == new`, живые объекты, fraction=1, ту же армию и STRUCTURE replacement. Latch до callback, защита повторного входа и snapshot списка observers предотвращают повторную доставку и зависимость от регистрации в процессе. Сбой одного адаптера выдаёт warning, не блокирует остальных и штатное завершение engine upgrade. Отката частично изменённых чужих данных нет: ошибка не означает успешную миграцию.

Для custom upgrade-state, который обходит оба базовых hook, нужен явный мост:

```lua
registry.NotifyUpgradeComplete(old, new, 'custom_upgrade_state', order)
```

Вызывать только на подтверждённой границе успешного upgrade до уничтожения old, защищая engine lifecycle через `pcall`, как в двух штатных мостах. Это **не** детектор произвольного строительства/repair/capture и не API для случайной подмены пары по категории/координатам. Общий реестр уже отделён от миссии, но автоматические мосты этой версии покрывают именно upgrades структур; прочие типы замены требуют своего проверенного lifecycle adapter.

Произвольные map-local closures, прямые ссылки/вызовы callbacks, другие objective kinds или сторонние states без делегирования автоматически безопасно переписать нельзя. Для них добавляется адаптер, а не исключение по имени карты.

## Диагностика

- `[COOP_OBJECTIVE_UPGRADE] event=hook_loaded revision=objectivetracking1.1`.
- `event=target_registered old=... old_bp=...` — исходные идентичности snapshot.
- `[COOP_UNIT_REPLACEMENT] source=factory_state|structure_state order=nil|Upgrade result=notified old=... new=...` — core доставил переход; это не подтверждение успеха всех адаптеров.
- `result=rejected:...` или `duplicate_or_inactive` — причина отказа/отсутствия новой доставки.
- `event=upgraded` с objective/kind/old/new — именно objective adapter перенёс цель, **не progress**.
- `event=killed|reclaimed|captured|given`, `event=progress:N/M:total=...` — события адаптера и реальный штатный progress.
- `event=observer_error` / `event=error` — прислать лог; не считать переход исправленным.

Лимиты: 128 objective-событий на цель; 4 lifecycle trace и 4 observer warning на исходный физический юнит. Отсутствие позднего события после лимита не доказывает его отсутствия в игре.

## Внеигровые проверки

**155/155** repository tests PASS, включая **31** logical/lifecycle test. Отдельно **14/14** archived attack-pressure probes PASS с документированной diagnostic-stub адаптацией. Standard Lua 5.0 parse gate: **12 файлов PASS** (не FAF runtime).

Есть negative regression v29 с реальными FAF delegates, теряющими order; те же delegates с новым мостом проходят. Они являются примерами наследования, не faction-specific production-кодом. Проверены также arbitrary blueprint/army, оба общих state, multi-tier, reentry, независимые/ошибающиеся/неактивные observers, invalid pairs, shared objective arrays, UI stale events и обычное производство без миграции.

Полный вывод: [static tests](evidence/objective-tracking1.1-static-tests.txt). [Пример trace из заглушек, не игровой лог](evidence/objective-tracking1.1-stub-trace.txt). [Разбор 28245861 и границы вывода](evidence/objective-tracking1.1-game-28245861.md).

## Сборка

ZIP по-прежнему основан на **5657294**, не на более старой source-базе ветки. Не собирать обычным zip всей source-папки: так потеряются архивные attackpressure/combined diagnostics. Сборщик проверяет SHA baseline; 10 changed entries, остальные побайтово прежние, в том числе AttackManager. Проверки source/archive parity и scope входят в suite.

```sh
python campaign-ai-overhaul-audit/tools/build_objective_safety_archive.py
.cache/audit-venv/bin/python -m unittest discover -s campaign-ai-overhaul-audit/tests -v
.cache/audit-venv/bin/python campaign-ai-overhaul-audit/tools/test_objective_safety_release.py
```

ZIP: **178 925 байт**, SHA-256 `667696322d474ae017a5cfb2579acc30198b447841d86d97fb1a85c01e78222e`. SHA каждой записи — в `evidence/mission-objective-archive-manifest.json`. Для воспроизведения без исторического git object передать исходный ZIP через `--baseline`; fixture logical tests хранится в репозитории. Старые сравнения cc9a0bb/5657294 остаются в историческом отчёте и не приписываются новому игровому логу.
