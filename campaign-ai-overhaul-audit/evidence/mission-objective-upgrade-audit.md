# Mission-objective tracking при upgrade — OBJECTIVESAFETY1.0

> **Исторический отчёт v28 (containment).** По уточнённому требованию пользователя стратегия default-off заменена сохранением logical targets в OBJECTIVETRACKING1.0 v29. Текущее состояние: [новое исследование](objective-tracking1.0-game-28245758.md). Хэши/пять записей ZIP и результаты 123 тестов ниже относятся к commit `b55189a4d0927edd3efebebfac5709bd3cb6dcbe`, а не к обновлённому архиву в HEAD.

Дата: 2026-12-09. Рабочая ветка: `arena/10bb7138-privatestuff`, исходный HEAD `ef6b929566776c40683c2dacfe0380ca89a1cefb`. Пользовательская ссылка на `arena/25cb4cda-privatestuff` относится к историческому материалу; ветки не создавались и не переключались. Исторические commits получены `git fetch` исключительно для чтения.

## Вывод и уровень доказательств

**Подтверждено исходником:** цель M1 публичной версии Meltdown регистрируется по **снимку конкретных объектов**, выбранных через category/армию, а не через постоянный поиск по blueprint или `UnitName`. Failsafe мода переносит имена и запись `ScenarioInfo.UnitNames`, но не регистрацию `SimObjectives` и не замыкания/списки миссии.

**Воспроизведено изолированно:** с реальными Lua-функциями FAF `KillOrCapture`, `CreateTriggers`, регистраторами callbacks и `FactoryUnit.UpgradingState.OnStopBuild`, но заглушками движка, 12 из 14 искусственных целей проходят T1→T2→T3 без прогресса цели; реальные убийства replacements не вызывают старые callbacks, убийства двух неизменённых целей дают 2/14. Это пример механизма, **не реконструкция состава/событий игры 28245599**.

**Не доказано для конкретной игры:** нет entity-by-entity цепочки old → replacement → фактическая гибель → callback → progress, checksum установленного ZIP, точных установленных исходников карты `.v0023` и всех активных sim hooks. `NotifyUpgrade` — native API, в доступном FAF есть лишь объявление; его внутренности и LuaPlus scheduling в пробах не эмулированы. Поэтому нельзя объявить гипотезу окончательно доказанной или существующий generic hook — исправлением всех целей.

**Принято безопасное ограничение, а не универсальная миграция:** бонусные инженеры и их автоапгрейд разделены. `CoopFactoryAutoUpgrade` по умолчанию выключен. Ненулевой `CoopFactoryEngineerAssist` больше не разрешает upgrade. Если вручную включить предупреждённую опцию, риск потери mission tracking **остаётся**. Исходные сценарные BaseManager upgrades сохранены и также могут потребовать отдельного исправления. Уже испорченные сохранения/цели не восстанавливаются.

## 1. Логи: наличие, конфиденциальность, привязка

При первом осмотре `/tmp/arena-coding-uploads/` отсутствовал. После повторного прикрепления оба файла появились. В checkout до изменения не было ни этих логов, ни их копий. Проверялись только два новых вложения и наличие старого `game_28243021.log`; чужие файлы не удалялись/не перемещались.

Сохранено по одному сжатому экземпляру каждого нового лога:

| Вложение | Исходный размер | Строки | Обезличенная копия | Размер gzip |
|---|---:|---:|---|---:|
| `game_28245491.log` | 1 795 916 B | 7 522 | `campaign-ai-overhaul-audit/evidence/logs/game_28245491.redacted.log.gz` | 144 019 B |
| `game_28245599.log` | 16 224 323 B | 66 450 | `campaign-ai-overhaul-audit/evidence/logs/game_28245599.redacted.log.gz` | 1 136 618 B |

Формат evidence: этот Markdown-разбор + gzip logs + машиночитаемый `mission-objective-log-manifest.json`. Номера строк и CRLF сохранены. Исходные вложения уже содержат `%USER%`-замены. Дополнительно заменены ники/числовые ID игроков согласованными псевдонимами, сетевые адреса/hostnames и профильные поля командной строки. Полные исходники с персональными данными не копировались в Git. Существующий большой лог 28243021 не дублировался и не менялся.

SHA-256 исходных вложений:

- 28245491: `1619fd468eef0c139752489c99cc5f7bbe345f1262e92530f7acc2e9d0c28722`
- 28245599: `83e90485d9d39e7f7e8e4c5d821ccb4e51430fd64ad69103d2a2a604074b571e`
- существующий `game_28243021.log`: `eaf3965fe9e7bcba66aa3ebafaac9ff4c5e8110939807f24aee1b0095be982d3`

Хэши gzip и распакованного обезличенного текста — в manifest; исходный SHA намеренно отличается от SHA сохранённой копии.

### 28245491 — предыдущая игра

- `ScenarioFile=/maps/x1ca_coop_004.v0023/x1ca_coop_004_scenario.lua`, строки 1675/1776.
- Перед запуском `CoopFactoryEngineerAssist=4`, строка 1778 (раньше в lobby было 8).
- Строка **4955**: `access to nonexistent global variable "FailSafeUpgradeBaseManagerStructure"`, `coopbonusfactoryengineers.lua(148)` → `(215)` → `PBMCheckBuildConditions`. Это один runtime warning; поздний exception dump повторяет ту же ошибку, а не доказывает новый запуск.
- Соответствует опасному чтению глобала в `TryUpgradeIdleFactory` архива `cc9a0bb`: даже `type(MissingGlobal)` сначала читает отсутствующий глобал и падает в strict Lua environment. Отсутствие функции нельзя безопасно проверять таким способом между import-модулями.
- В этой игре также есть checksum/desync warning на beat 0/1 (3410/3508); это отдельная оговорка, не доказательство причины tracking.

### 28245599 — новая игра

- Та же карта `.v0023`, строки 1676/1729; bonus limit 4, строка 1450.
- **Ноль** `Error running lua script`, **ноль** упоминаний `FailSafeUpgradeBaseManagerStructure`, **ноль** `access to nonexistent global` во всём файле, включая exception dump. Lookup-ошибку предыдущей игры нельзя приписывать этому логу.
- **596** `BM Failsafe upgrade error: Couldn't find valid upgrade ID for unit named: South_FactoryT2, part of: M1_Seraph_West`, первое на строке 19984, последнее 58076. Это не 596 успешных upgrades и не 596 потерянных целей. Возможное объяснение: bonus upgrade прошёл выше заданного сценарием `FinalUnit`, после чего обычный failsafe видит несовпадение и не находит следующий upgrade. Blueprint фактического объекта в warning отсутствует — объяснение не подтверждено полностью.
- В тексте нет счётчика `2/14` и нет подробных событий objective tracking. Сам счётчик — пользовательское наблюдение, не измерение из этого лога.
- Активны также BlackOps, BrewLAN, Roguelike и другие sim-моды, включая hook ScenarioFramework от BlackOps; установленные payloads этих модов не получены.

Оба лога показывают старое имя `[ATTACKPRESSURE1.3 TEST] v27`: исследованные ZIP повторно использовали metadata. Имя не идентифицирует байты. По запросу архив `cc9a0bb` рассматривается как заявленная сборка из лога, **но лог не доказывает этот commit**. Отсутствие lookup-ошибки в 28245599 не позволяет ни перенести исправление `5657294` назад в `cc9a0bb`, ни уверенно назначить 28245599 конкретный ZIP.

## 2. Три разные исторические сборки

| Материал | SHA-256 ZIP | Проверенное поведение кода |
|---|---|---|
| `Campaign_AI_Overhaul-attackpressure1.3-test.zip`, blob из дерева 5657294 | `bf629745c4d86ecab7a1659e7c77584b047b4d91aa7204f4ee537e0d2493a2e2` | Нет bonus module/bonus builders; обычные BaseManager failsafe upgrades уже существуют |
| `Campaign_AI_Overhaul-bonus-factory-engineers-test.zip` на `cc9a0bb422210fdaaa0746deb56079ba6789e42f` | `ac1eedc4bb59e5aad028e57954e28b47a76c8612eb88fac085a020dee0ce13ec` | Bonus count включает автоапгрейд; `TryUpgradeIdleFactory` читает чужой Lua global; переносит только BM имена/учёт |
| Тот же путь на `5657294d4d991de8c3b552c9d6dd59c03f9e95c9` | `cdf468ff6996ea92bee0938c26e56f68518930d8f041e734cd6e1a2abbd835f1` | Lookup исправлен через `manager.CoopBonusUpgradeFactory`; **tracking не исправлен**, связь count→upgrade сохранена |

Между cc9a0bb и 5657294 внутри ZIP изменились только `BaseManager.lua`, `CoopBonusFactoryEngineers.lua`, `Changelog.md`. Ни один не переносит регистрацию `SimObjectives`. Оба commits изменяли **только ZIP**, не распакованные исходники репозитория. Поэтому копирование из checkout вместо чтения архива дало бы неверный результат сравнения.

## 3. Как регистрируется цель и теряется связь

Проверенные upstream snapshots (не тождество локальной установке):

- FAF `f643861f1a37c4f7d72d66582d7cd495c442a515`, ранее использованный в этом аудите. Ключевые функции дополнительно сопоставлены с доступным develop `c22b0048e8f6ce7672ef9f12e4dcfe01783d68ee`.
- [Карта Meltdown](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_004/X1CA_Coop_004_script.lua#L285-L310), `2dd9766211bca5004438aa8638ed558d4e5e09d8`.
- Coop hooks `FAForever/fa-coop` на `dbfa8448984ead1c84ab3fd77cd7269042f199d7`: ScenarioFramework/scenariotriggers не добавляют generic upgrade migration к рассмотренным функциям. Это не проверка всех модов из лога.

`StartMission1` (285+) делает:

```lua
local units = ArmyBrains[Seraphim]:GetListOfUnits(
    categories.AIRSTAGINGPLATFORM + categories.FACTORY + categories.MASSEXTRACTION, false)
ScenarioInfo.M1P1 = Objectives.KillOrCapture(..., {FlashVisible=true, Units=units})
```

Итак: критерии при регистрации — конкретная армия + categories; затем фиксированный `Units`, **не** lookup по имени и не «убить любые структуры на карте». Snapshot карты не доказан идентичным deployment `.v0023`; его deployment-controlled `map_version` сам по себе не доказывает соответствия. Число 14 и тип каждого из 14 объектов по нему не восстановлены.

[SimObjectives.lua](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/SimObjectives.lua#L1183-L1260):

- `KillOrCapture` замыкает `Target.Units`, Total, progress и captured list.
- `CreateTriggers` (226+) регистрирует `OnUnitKilled`, `OnUnitCaptured`, `OnUnitReclaimed`, `OnUnitGiven` на конкретных юнитах.
- Для **given** существует отдельное обновление списка/регистрации через `OnUnitGivenBase`. Это не повод вызывать `OnGiven` при upgrade: семантика владельца/цели другая.
- Trigger registrars (`scenariotriggers.lua:466+`) используют `AddUnitCallback(...,'OnKilled')` и отдельные capture/reclaim callbacks. ScenarioFramework `CreateUnitDestroyedTrigger` означает killed/reclaimed/captured, а не всякий `Destroy()`.

[FactoryUnit.lua:482–496](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/sim/units/FactoryUnit.lua#L482-L496) при завершённом upgrade вызывает `NotifyUpgrade(old,new)`, затем `old:Destroy()`. `StructureUnit` имеет аналогичный путь. `Unit.OnDestroy` удаляет EventCallbacks и не вызывает `DoUnitCallbacks('OnKilled')`; `Unit.OnKilled` вызывает его отдельно. Объявление `engine/Sim.lua:1138` не содержит реализации native `NotifyUpgrade`, поэтому проба явно оставляет его заглушкой.

Модовый `FailSafeStructureOnStartBuild` переносит `UnitName`/`BaseName` и ставит **свой** `OnStopBeingBuilt` на replacement. `FailSafeUpgradeOnStopBeingBuilt` переписывает `ScenarioInfo.UnitNames[army][name]` и при необходимости продолжает цепочку. Это обновляет только тех потребителей, которые **снова читают таблицу имён**. Уже зарегистрированные callbacks и массив `Target.Units` от этого не меняются. Более ранний `UpgradeBaseManagerStructure` в PlatoonThreads также не является универсальной миграцией целей.

## 4. Решения и границы исправления

Предпочтительная настоящая миграция требует явного logical-target registry: переносить запись старого target на replacement только при успешном завершении upgrade, обновлять UI/target arrays и подписки, сохранять первоначальные критерии армии/зоны/типа, не переносить учёт от уже засчитанной capture/given цели и не дублировать гибели при следующем tier. Для отмены/гибели во время upgrade должна остаться правильная исходная подписка. Mission-specific closures, собственные arrays, polling threads и callbacks с захваченным `old` нельзя надёжно определить и переписать generic перебором `EventCallbacks`.

Поэтому не реализованы: слепое копирование всех callbacks; синтетический `OnKilled`/`OnGiven`; глобальный «все подходящие category погибли» trigger; monkey patch всех миссионных целей. Текущий фикс не заявляет работоспособную миграцию T1→T2→T3.

Реализовано:

1. `CoopFactoryEngineerAssist`: только бонусные инженеры, 0–8.
2. `CoopFactoryAutoUpgrade`: отдельные Disabled=1 / Enabled=2, default **index 1**. Только явное числовое `2` разрешает запрос, отсутствие/старые presets/неверные типы запрещают.
3. Настройки независимы: auto-upgrade может быть явно включён и при нуле помощников. PBM оценивает этот build condition и при нулевом bonus count; штат/активность базы по-прежнему обязательны.
4. Проверка permission и в `TryUpgradeIdleFactory`, и в `CoopBonusUpgradeFactory`. Сохранён method lookup из 5657294. Отказ метода не создаёт ложное pending-состояние.
5. Штатные scripted BaseManager upgrade-функции не gated, AttackManager dispatch не менялся.

## 5. Source checkout и тестовый архив — разные базы, явно

Текущий checkout старше attackpressure/combined-diagnostic-menu. В распакованный `Coop_AI_Mod/` перенесены **только** bonus integration files из ZIP 5657294 и исправление выше. Source dispatch/диагностическое меню остались текущей ветки. Это объясняет размер diff: отсутствовавший в source bonus module пришлось добавить (раньше он был только в ZIP).

Игровой тестовый ZIP основан **на 5657294**, а не на старом source checkout. Сборщик `tools/build_objective_safety_archive.py` проверяет точный SHA baseline, переносит общий исправленный gameplay-код и **только bonus-option блок**, сохраняет архивное combined diagnostic menu/attackpressure. По manifest изменены ровно пять записей:

- `Coop_AI_Mod/Changelog.md`
- `Coop_AI_Mod/hook/lua/AI/OpAI/BaseManager.lua`
- `Coop_AI_Mod/lua/AI/LobbyOptions/LobbyOptions.lua`
- `Coop_AI_Mod/lua/CoopBonusFactoryEngineers.lua`
- `Coop_AI_Mod/mod_info.lua`

Все остальные записи, включая AttackManager и его adapters, побайтово совпадают с baseline. Четыре gameplay integration files одинаковы в source и ZIP; различия diagnostic/menu metadata сохранены намеренно. Архив различим как `[OBJECTIVESAFETY1.0 TEST] v28`, UID прежний — старую папку нужно заменить, а не включать параллельно. **Не пересобирать этот release обычным zip всего source checkout**: это откатит чужие архивные изменения.

Путь: `downloads/Campaign_AI_Overhaul-bonus-factory-engineers-test.zip`, 171 518 B.

SHA-256: `48a161763220fd8e24a990655821767f7654b4dd803f3619c2efc089e797885d`.

`mission-objective-archive-manifest.json` содержит baseline/output SHA каждого файла и полный список изменённых записей. Старые ZIP не дублированы в новой рабочей версии; их байты доступны по указанным историческим git blobs.

## 6. Проверки

**123/123 repository probes PASS, без skips.** Python venv + lupa; точный FAF snapshot размещён в ожидаемых прежними тестами `.cache/fa` и `.cache/audit/fa-f643861…`. Стандартный Lua 5.0 собран из `lua/lua` commit `762c7370376dbd13cd8aeb4d8c8da0bb153269c3`, как описано в TRACE1.1-TEST.md. Пять затронутых gameplay/menu Lua-файлов дополнительно прошли `loadfile` parser gate Lua 5.0.

Новых mission-objective probes: **16**. Проверены default/legacy/malformed options, независимость опций при count=0, положительный count без обращения к upgrade API, штат/занятость/очередь, последовательные tiers, отказ/исключение wrapper и pending, strict import environment, односоставный bonus template без порчи штатного, pending помощника без изменения штатных counters, сохранность scripted failsafe, отменённый upgrade, manifests/ZIP parity и два разных objective-регресса:

- **Known loss, ожидаемое старое поведение:** 14 искусственных targets, 12 T1→T2→T3, upgrade progress=0, имена указывают на T3, но последующие убийства replacements не засчитываются, результат 2/14. Тест успешен потому, что фикс **не заявляет миграцию**.
- **Containment:** 14 исходных targets, bonus count=8, auto option отсутствует; повторные PBM проходы не выдают upgrade; progress=0 до убийств, затем 14 реальных убийств → 14/14, каждый ровно один раз. От повторного Kill защищает stub юнита, не новый mission de-duplicator.

**Ещё 14/14 архивных attackpressure probes PASS** на новом ZIP. Runner `tools/test_objective_safety_release.py` берёт исторический test file из 5657294. У этих tests остался старый diagnostic option, тогда как ZIP уже имел combined menu: без адаптации пять log-assertions первоначально упали. Runner явно добавляет `CoopDiagnosticMode=2` к диагностическим stubs; gameplay/assertions не меняет. Не выдаём этот запуск за исходный неизменённый набор tests 5657294.

Команды:

```sh
.cache/audit-venv/bin/python -m unittest discover -s campaign-ai-overhaul-audit/tests -v
.cache/audit-venv/bin/python campaign-ai-overhaul-audit/tools/test_objective_safety_release.py
python campaign-ai-overhaul-audit/tools/build_objective_safety_archive.py
# Если исторический git object не fetched, дать исходный ZIP 5657294 через --baseline.
# Runner также принимает --test-source с историческим test_attack_pressure.py.
git diff --check
```

Verbatim FAF extracts и provenance сохранены в `tests/fixtures/faf-objective-upgrade.json`; они загружаются offline. Generic table loops адаптируются для обычного Lua, native `NotifyUpgrade`, unit lifecycle/scheduler и UI — заглушки. **Нет выполненной положительной проверки, в которой upgraded replacements сохраняют mission tracking и реальные убийства дают 14/14**: именно такой фикс отложен, а не подменён успешным stub-тестом.

**FAF не запускался.** Нет игрового, multiplayer, save/load или desync подтверждения. Для следующего игрового теста: новая игра той же карты, auto-upgrade Disabled, bonus count 4; зафиксировать начальный состав цели и уничтожить именно его. Опциональный upgrade требует отдельной instrumented проверки old/new entity IDs, callbacks и objective progress. Не включать рискованную опцию только ради завершения уже зависшей цели.

## 7. Изменённые файлы

Gameplay/source: `Coop_AI_Mod/lua/CoopBonusFactoryEngineers.lua` (добавлен из архивной интеграции), `hook/lua/AI/OpAI/BaseManager.lua`, `hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua`, `hook/lua/editor/BaseManagerBuildConditions.lua`, `lua/AI/LobbyOptions/LobbyOptions.lua`, `mod_info.lua`, `Changelog.md` (все под `Coop_AI_Mod/`).

Tests/tooling: `campaign-ai-overhaul-audit/tests/test_mission_objective_upgrade.py`, `tests/fixtures/faf-objective-upgrade.json`, `tests/test_diagnostics.py` (проверка набора import paths вместо последнего import), `tools/build_objective_safety_archive.py`, `tools/test_objective_safety_release.py`.

Evidence: этот отчёт, два `evidence/logs/*.redacted.log.gz`, `mission-objective-log-manifest.json`, `mission-objective-archive-manifest.json`, `mission-objective-static-tests.txt`. Deliverable: `downloads/Campaign_AI_Overhaul-bonus-factory-engineers-test.zip`.
