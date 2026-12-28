# 28245758 и переработка PR #14: логические цели при включённых upgrades

> Исторический отчёт v29. Допущение о наличии `order` впоследствии опровергнуто штатными FAF delegates. См. [разбор 28245861 и v30](objective-tracking1.1-game-28245861.md); ниже сохранены прежние результаты, не подтверждение исправления в игре.

2026-12-09. Ветка `arena/10bb7138-privatestuff`. Это продолжение работы после отказа пользователя от containment/default-off как решения. **Новая реализация сохраняет tracking стандартных целей, а не останавливает upgrades.** Исторический отчёт OBJECTIVESAFETY1.0 описывает предыдущую, заменённую стратегию.

## Что показывает новый лог

Вложение `/tmp/arena-coding-uploads/game_28245758.log`: 9 730 221 байт, 41 531 строка, SHA-256 `1c5748bcd24cd62b1a9082f60db3981a8af6cdd784b27f2a8147b576abd1b360`.

- Строка 1450: `CoopFactoryEngineerAssist=4`.
- Строка 1451: раннее значение `CoopFactoryAutoUpgrade=1`; **строка 1732: последнее перед запуском значение 2**, то есть улучшения действительно разрешены. Не перепутано с ранней записью lobby.
- Строки 1677/1730: `x1ca_coop_004.v0023`, Meltdown.
- Строки 1777/2575: `[OBJECTIVESAFETY1.0 TEST] v28`. Это marker предыдущей сборки; лог не является проверкой новой миграции v29 и не содержит checksum ZIP.
- Во всём логе **0** `Error running lua script`, **0** ошибки Lua global lookup. Ошибка `FailSafeUpgradeBaseManagerStructure` остаётся фактом только предыдущего 28245491, не переносится в эту игру.
- **20** failsafe warnings о невозможности найти upgrade ID: 12 для `South_FactoryT2`, 8 для `North_FactoryT2` (точное распределение проверяется по сохранённому логу). Они говорят о не найденном следующем blueprint в BM, а не о 20 успешных улучшениях/потерях целей. Их причина и устранение не объявлены частью tracking fix.
- Нет регистрации конкретных objective targets, связи old/new entity, вызовов mission callbacks и истории progress. Поэтому лог подтверждает настройку, но не доказывает причинную цепочку потери каждого target.

Обезличенная копия: `campaign-ai-overhaul-audit/evidence/logs/game_28245758.redacted.log.gz` (659 168 байт). Сохранены CRLF/номера строк; заменены ник/ID игрока, сетевые адреса/hosts и профильные аргументы launcher. Исходник не копировался в Git; SHA всех трёх предоставленных логов и копий — в `mission-objective-log-manifest.json`. Чужие логи не менялись/не удалялись.

## Найденный метод решения

В доступном FAF `f643861f1a37c4f7d72d66582d7cd495c442a515`:

1. `SimObjectives.Kill` и `KillOrCapture` создают объект цели, фиксируют исходные `Target.Units`, total/required и регистрируют callbacks на самих юнитах. Meltdown M1 в публичном snapshot `faf-coop-maps@2dd9766211bca5004438aa8638ed558d4e5e09d8` использует именно `KillOrCapture`; начальные фильтры — Seraphim army и AIRSTAGINGPLATFORM + FACTORY + MASSEXTRACTION. Тождество snapshot deployment `.v0023` по-прежнему не доказано.
2. `FactoryUnit.UpgradingState.OnStopBuild` и аналогичный метод `StructureUnit` вызывают общий `Unit.OnStopBuild` **до** `NotifyUpgrade(old,new)` и `old:Destroy()`, если replacement достроен. Это надёжнее callback `OnStartBuild`, зависящего от ранней установки engine-state flags, и охватывает фабрики/структуры независимо от BaseManager.
3. В `Unit.OnStopBuild` ещё известна фактическая пара builder/replacement. Успешная замена определяется по `order == 'Upgrade'`, `old.UnitBeingBuilt == new`, completion=1, живым объектам, той же армии и STRUCTURE replacement. Флаг `IsUnitState('Upgrading')` намеренно **не обязателен**: на границе завершения native движок может его уже снять. Обычное производство, repair, частичный upgrade и ownership transfer не используются как сигнал замены.

### Что делает новый код

- Hook `SimObjectives.lua` **вызывает исходные конструкторы**, оставляя их counters, threshold/percent и completion semantics. После регистрации каждому живому structure target назначается собственный logical slot для конкретной цели.
- Меняются **только подписки этой стандартной цели**. Не копируются произвольные callbacks других модов, BaseManager или миссии. Мобильные цели продолжают штатный путь.
- На успешном upgrade slot получает replacement, существующий `Target.Units` обновляется **на месте**. Ни переопределения фильтров, ни расширения списка по category/радиусу нет. Несколько целей на одном здании, в том числе с общим массивом `Units`, обновляются независимо.
- По реальной гибели/reclaim (или capture для KillOrCapture) slot закрывается **перед** вызовом исходного callback. Повторные и запоздалые события старых объектов не вызывают новый progress. Capture использует именно FAF callback нового владельца; given сохраняет штатный `OnUnitGivenBase` и затем защищает новую подписку.
- `UnitName`/`BaseName` и `ScenarioInfo.UnitNames` переносятся условно: только когда старая запись всё ещё указывает на old и у replacement нет другого скриптового имени. Более новая запись никогда не перезаписывается. Для обычного BM его существующий механизм имён сохраняется.
- Visual target переезжает с прежним `TargetTag`: старые arrows/threads чистятся, стратегический значок и стандартное уведомление привязываются к replacement. `FlashVisible` повторно не включается (нет бесплатной новой разведки); `MarkUnits`/`AlwaysVisible` учитываются. Старый blip destroy callback больше не может стереть UI нового target.
- В существующем `hook/lua/sim/Unit.lua` сохранён прежний campaign-cheat `OnCreate`; новый слой только делегирует завершение стройки. Ошибка миграции выдаёт явный warning `event=error`, но не прерывает штатный путь завершения engine upgrade.
- **Никакие OnKilled/OnGiven не вызываются в момент upgrade.** Progress на upgrade не меняется.

## Улучшения больше не выключены как способ «исправления»

`CoopFactoryAutoUpgrade` в lobby имеет **default index 2 = Enabled**. Явный Disabled сохраняется как пользовательский выбор, но не является tracking fix. У старого preset без этой опции положительное число bonus engineers сохраняет прежнее разрешение upgrades. При отсутствии обеих настроек в legacy окружении автоматические upgrades сами собой не включаются; в новом lobby значение Enabled передаётся явно. При явном Enabled count помощников может быть 0.

Миграция целей работает **независимо от этих lobby options**, в том числе для штатного scripted/manual upgrade отслеживаемой структуры. Никаких изменений AttackManager dispatch или критериев цели нет.

## Доказательства вне игры

**149/149** проверок репозитория PASS без skips, включая **25 новых migration probes**. Используются verbatim upstream `Kill`, `KillOrCapture`, `CreateTriggers`, `AddObjective`, класс Objective с настоящими progress/result/UI methods и реальные Lua методы upgrade states. Они сохранены с provenance/SHA в `tests/fixtures/faf-logical-targets.json` и исполняются offline. Адаптируются только generic loops и один `continue` guard.

Положительный регресс для **обоих** типов цели:

- 14 исходных структур проходят T1→T2→T3 (28 завершённых replacements), чередуя factory/structure upgrade state;
- каждая replacement жива, `Target.Units` и UI tag следуют за ней; progress всё это время 0;
- только последующие реальные Kill дают 1…14/14;
- повторный callback, последующий reclaim и старые callbacks не удваивают результат; completion вызывается один раз.

Также: отдельный unhooked negative baseline продолжает воспроизводить потерю tracking; отмена/недостроенная замена/гибель исходного во время upgrade; чужая армия/обычное производство/посторонние здания; две независимые цели и общий Units array; capture, reclaim, given до/после upgrade; 50% threshold; старый blip, `MarkUnits=false`, focus-army UI; named registry не перетирает более новую запись; сохранён campaign-cheat OnCreate; неизвестный objective shape/дубликаты в исходном Units дают warning вместо самовольной миграции; engine completion не зависит от старого flag и не блокируется ошибкой tracker.

**14/14** архивных attack-pressure probes PASS с ранее документированной адаптацией diagnostic stub к архивному combined menu. Lua 5.0 parser gate затронутых файлов PASS. `objective-tracking-static-tests.txt` — полный вывод; `objective-tracking-stub-trace.txt` — пример событий **из заглушек**, явно не игровой лог.

## Границы подтверждения

- **FAF реально не запускался.** Native `NotifyUpgrade`, LuaPlus scheduling, actual rendering и сохранение/загрузка — не эмулируются. В частности, тест на добавление устаревших callbacks не означает знание реализации native NotifyUpgrade.
- Применимость к deployed карте и цепочке sim-модов из лога должна подтвердиться в новой игре. Модифицированный класс, который не вызывает общий Unit.OnStopBuild, может обойти bridge.
- Поддержаны стандартные `Kill`/`KillOrCapture` и их structure targets, не все миссионные алгоритмы: собственные списки/closures/polling, direct вызовы `objective.OnUnitKilled`, callbacks, установленные после конструктора обходным путём, и другие objective kinds автоматически не переписываются. Kill получает штатную, а не выдуманную семантику capture.
- Существующие проигранные subscriptions/уже зависшие сохранения автоматически не восстанавливаются. Цель тестировать в новой игре.
- Повторяющийся BM warning о FinalUnit/upgrade blueprint — отдельный оставшийся вопрос, не доказательство успешного/неуспешного переноса цели.

## Архив и область diff

Новый тестовый marker: **OBJECTIVETRACKING1.0 v29**. ZIP строится на **5657294**, не на старой source базе этой ветки. Сохранены его attackpressure/combined diagnostics. Общий новый gameplay-код совпадает с распакованными исходниками. Историческое имя tooling `build_objective_safety_archive.py` сохранено; оно теперь собирает v29.

В baseline ZIP изменены только 8 записей: `Changelog.md`, `mod_info.lua`, `hook/lua/AI/OpAI/BaseManager.lua`, `hook/lua/sim/Unit.lua`, `hook/lua/SimObjectives.lua`, `lua/AI/LobbyOptions/LobbyOptions.lua`, `lua/CoopBonusFactoryEngineers.lua`, `lua/CoopObjectiveTracking.lua`. Все остальные записи, включая AttackManager, побайтово прежние. `mission-objective-archive-manifest.json` содержит SHA каждой записи.

Путь: `downloads/Campaign_AI_Overhaul-bonus-factory-engineers-test.zip`, **176 512 B**.

SHA-256: `dbe6bef3f64037c6c8f82a2647c861c6aff12c0290b511be314d562b60fd8420`.

Изменены также tests (`test_logical_objective_tracking.py`, policy/parity checks в `test_mission_objective_upgrade.py`), новая fixture, archive builder, evidence/manifest/log и инструкция `OBJECTIVETRACKING1.0-TEST.md`. Старый containment report помечен историческим; его артефакты доступны в commit `b55189a4d0927edd3efebebfac5709bd3cb6dcbe`.
