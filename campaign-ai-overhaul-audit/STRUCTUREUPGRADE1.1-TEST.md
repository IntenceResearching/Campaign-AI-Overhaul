# Campaign AI Overhaul v33 — STRUCTUREUPGRADE1.1 TEST

Исправление допуска **нефабричных** структур после пользовательского лога [28247222](evidence/game-28247222-nonfactory-review.md). Это новая экспериментальная сборка, не подтверждённый игровой fix и не релиз в FAF vault.

## Скачать / установить

**Обновление упаковки:** [v33 с папкой `Campaign_AI_Overhaul`](CAMPAIGN-FOLDER-v33.md). Содержимое файлов то же; удалить прежнюю папку мода, чтобы не оставить дубликат UID. Ниже сохранены сведения об исходном v33 ZIP.

[Campaign_AI_Overhaul-v33-structure-admission-test.zip](../downloads/Campaign_AI_Overhaul-v33-structure-admission-test.zip)

- Mod name: **Campaign AI Overhaul**, **version 33**. В списке больше нет прежнего test-marker в названии; ориентироваться на имя и номер версии.
- Размер: **188 374 B**.
- SHA-256: `e738db4124e22c8d0510c430372f3edd1e7995a66dd83855290015d31e742641`.
- Внутренняя папка и UID прежние: `Coop_AI_Mod`, `coop_ai_mod_v21`. Полностью заменить старую папку, не оставлять две включённые копии. Одинаковые файлы у всех участников, **новая игра**.
- Старые v30/v31/v32 ZIP сохранены побайтово для сравнения/отката. Старый save не считается проверенным способом обновления.

Английские имя/описание/credits включены по просьбе пользователя: исходный мод Dhomie42; дальнейшая работа power526 (Discord) / **MacJoystick (FAF)** с помощью AI tools. Gameplay остаётся экспериментальным независимо от более общего названия.

## Что исправлено

### 1. Первоначально размещённые здания

В v32 фильтр требовал `BaseName`, но штатный `SpawnGroup` не заполняет это поле у начальных структур. Инженерная стройка шла другим путём и выставляла его — старые stubs проверяли именно такой уже размеченный случай.

Теперь worker постепенно читает `manager.LevelNames` и `brain.BaseTemplates[BaseName .. groupName].UnitNames`. Допуск начального здания требует:

- группу с положительным Priority, всё ещё зарегистрированную в том же manager;
- точное имя в её maintained template, а не близость к базе;
- живую STRUCTURE той же армии;
- `ScenarioInfo.UnitNames[army][UnitName]` указывает ровно на этот объект;
- отсутствие явно назначенного другого `BaseName`.

Доказательство группы/строки/имени перепроверяется перед приказом. При успешном допуске назначается `BaseName` этой базы; при завершении сохраняются имя и принадлежность. Здания, уже размеченные штатным инженерным callback как принадлежащие базе, продолжают проходить прежний name/army contract. Незарегистрированные/декоративные/чужие здания не захватываются; координаты, radius/world/pathfinding scans не используются.

### 2. Продолжение после достигнутого миссионного FinalUnit

В v32 любое имя из `UpgradeTable` исключалось навсегда. В v33 **ещё не выполненная цель остаётся у штатного механизма**, но если текущий `UnitId` в точности равен `FinalUnit`, можно заказать следующую каноническую ступень.

Для продолженной цепочки хранится identity-bound свидетельство: конкретный unit, manager, армия, имя и действительно достигнутые goal IDs. На новый объект оно переносится только через существующий проверенный completed-replacement bridge. По tech/category выполнение цели не угадывается.

Свидетельство проверяется в трёх штатных местах:

1. BaseManager failsafe loop;
2. `FailSafeUpgradeOnStopBeingBuilt`;
3. `UpgradeOnStopBeingBuilt` в BaseManagerPlatoonThreads.

Они больше не перезапускают старую, уже выполненную цель после нашего дополнительного upgrade. Сама `UpgradeTable`, её FinalUnit, условия миссии и objective counters **не переписываются**.

- Новая/изменённая невыполненная цель по-прежнему обрабатывается штатно.
- Новый построенный объект с тем же именем не наследует выполнение погибшего.
- Смена армии, manager или имени делает чужое свидетельство недействительным.
- Частичный/неверный upgrade-result не получает свидетельство будущей цели.
- Factory units этой льготой не пользуются: их production/upgrade policy не переделывалась.
- Выключение опции запрещает новые наши заказы, но завершение уже начатого upgrade сохраняет имя и достигнутые цели; штатный механизм не должен заказывать старую цель повторно.

Устаревший `SetToUpgrade` допускается игнорировать только у реально свободной структуры с доказанно выполненной текущей map-goal. Неизвестный резерв без такой цели не снимается.

### 3. Большие базы и диагностика

Убрано глобальное отклонение таблиц с более чем 64 upgrades. Вместо полного синхронного просмотра и большого snapshot использованы курсоры:

- **один worker на базу**, фаза по армии/имени;
- каждые **10 ticks — максимум четыре перехода cursor**: группы, строки шаблона, имена, mission entries, army unit registry; пустые контейнеры тоже расходуют budget;
- mission policy дополнительно перечитывается отдельным таким же budgeted preflight после поиска кандидата;
- итоговый кандидат, его membership, занятость, target blueprint и связанная goal entry ещё раз проверяются перед приказом;
- удаление cursor key/замена таблиц приводит к безопасному перезапуску прохода.

Изменение ссылки/длины стандартного mission-массива обнаруживается до продолжения прохода. Preflight ловит и переписывание другого слота на имя кандидата без изменения длины до его начала. Как и прочие Lua-системы, это не транзакция над произвольно мутирующими custom tables: сторонние scripts могут менять уже просмотренные записи между ticks; полная совместимость с такими сценариями не заявлена.

**Один собственный нефабричный upgrade в полёте на базу**, не чаще одного нового заказа за 30 игровых секунд, повтор отказавшему/отменённому объекту — не чаще 60 секунд. Наличие наблюдённого действующего upgrade запрещает новый собственный заказ в этом проходе. Остальные scripts/прежний factory scheduler глобальной блокировке не подчиняются и могут начать свою работу позже; их приказы не отменяются.

Бюджет — не гарантия миллисекунд/tick: есть постоянные проверки, engine `CanBuild`/IssueUpgrade, table-length checks, аллокации и остальной AI. В четырёх независимых stubs проверены лимиты шагов и отсутствие command churn, **не multiplayer timing**.

## Настройки и ожидание результата

- **Idle non-factory structure auto-upgrade → Enabled** (default для нового lobby); отсутствующий ключ в старом preset не включает механизм.
- Как прежде: активная база, Engineers и BuildEngineers включены, ненулевой штатный лимит и достаточное число инженеров с учётом строящихся. Bonus count можно оставить **0** — новая функция от него независима.
- Источник цели — merged blueprint `General.UpgradesTo`, совместимые `UpgradesFrom`/`UpgradesFromBase`, существующая STRUCTURE-цель и `CanBuild`. Поддержка canonical модовых цепочек не требует ID-списка или PBM builders; enhancements, неоднозначные ветки без UpgradesTo и script-only upgrades не угадываются.
- Улучшения оплачиваются обычными ресурсами. Новой экономической стратегии/приоритета между всеми базами нет.

Не ожидать мгновенного заказа: нужно дождаться staffing gate и **полного разбитого на шаги прохода** membership + mission policy + army names + preflight. Чем больше групп, имён и баз, тем больше задержка; возможны минуты игрового времени. Даже полностью допустимая структура ждёт завершения собственного pending/наблюдённых upgrades. Статичный T3 объект без канонического следующего уровня не должен получать приказ.

## Что смотреть в новом логе

В diagnostic modes **2–6** префикс `[COOP_STRUCTURE_UPGRADE]`:

- `event=worker_started` — поток действительно начал работу;
- `event=gate reason=ready/disabled/inactive/engineers_disabled/zero_quota/staffing` — печатается только при смене gate;
- `event=scan` — сводка завершённого прохода, не чаще раза в 30 s: `members`, `missions`, `upgrading`, числа отказов `unregistered`, `factory`, `busy`, `mission_pending`, `mission_changed`, `mission_conflict`, `mission_malformed`, `reserved`, `retry`, `no_canonical`, `target_missing`, `reverse_metadata`, `cannot_build`, `cycle`, `eligible`;
- `event=ordered/completed` — unit ID, blueprint, target, base, время, examined/orders;
- `event=registry_missing` — отсутствует army named registry (без повтора каждый tick);
- `event=worker_error` — до четырёх WARN на поток, требуется разбор, не признак успеха.

Всего до **96** обычных trace-сообщений на базу. Summary появляется только после полного прохода; при ожидании pending и между заказами новой summary может не быть. При исчерпании лимита trace отсутствие поздних событий не означает отсутствия действий.

## Проверки перед выдачей

- **264/264** repository tests PASS, без skips.
- **30 новых v33 tests**, включая настоящий pinned начальный SpawnGroup-path, exact template membership, achieved/pending/changed goals, обе production completion callbacks и production failsafe loop, cancellation/rebuild/ownership, большие таблицы, budget/diagnostics и архивную parity.
- Три frozen-v32 known-loss probes сохранены: их PASS означает воспроизведение прежнего дефекта, не успех v32.
- **14/14** archive attack-pressure probes PASS с прежней явно описанной diagnostic-stub адаптацией.
- Standard Lua 5.0 parser: пять изменённых Lua-файлов PASS. Отдельный isolated Lua 5.0 smoke выполняет новый module, common bridge, обе реальные callbacks и worker yield/exit — PASS; native sim API при этом stubbed.

[Полный test output](evidence/structure-admission-static-tests.txt) · [Manifest](evidence/structure-admission-archive-manifest.json) · [Разбор пользовательского прогона v32](evidence/game-28247222-nonfactory-review.md)

**FAF/конкретные sim-моды/save-load/multiplayer 4+ агент не запускал.** Это проверенное на stubs исправление найденных допусков, а не подтверждённая работа всех upgrades в игре и не гарантия отсутствия фризов/десинхрона.

## Игровой smoke

1. Новая игра с v33, новой опцией Enabled и diagnostic mode 6; проверить имя и version 33 в списке/логе.
2. Дождаться `worker_started`, затем gate `ready`; после завершённого прохода посмотреть summary причин отказа.
3. Отдельно проверить **изначально стоящий** radar/каноническую upgradable структуру и mex, который уже достиг заданного картой уровня. Сверить ordered → completed и последующий возврат к обычной работе без серии повторных заказов старой цели.
4. Отдельно: отмена, гибель/захват и выключение опции во время upgrade. Отсутствие upgrade у структуры без UpgradesTo не считать дефектом само по себе.
5. Сохранить полный лог и указать тип/место структуры и игровое время наблюдения. После solo/2-player smoke нужен отдельный 4+ player тест поздней фазы с несколькими базами и сравнение sim-speed Enabled/Disabled.

## Архив / воспроизводимость

Сборщик `tools/build_structure_admission_archive.py` требует **точный v32 SHA** и меняет ровно **шесть записей**: новый admission module, точечная policy-интеграция BaseManager/BMPT, help одной lobby-option, metadata и changelog. В BaseManager/BMPT допустимый diff дополнительно проверяется сборщиком.

BONUSGUARD module, objective/replacement state bridges, AttackManager/attackpressure, production builders и combined diagnostics сохранены побайтово относительно v32. Historical v32 builder теперь использует замороженные v32 fixtures; он не затянет source v33 в прежний архив.

```sh
python campaign-ai-overhaul-audit/tools/build_structure_admission_archive.py
.cache/audit-venv/bin/python -m unittest discover -s campaign-ai-overhaul-audit/tests -v
```

Для Lua tests нужны Lupa/соответствующие ранее зафиксированные fixtures и локальные pinned dependencies; standard Lua 5.0 gate требует его parser binary. Рабочий source checkout содержит более старую unrelated базу, чем архивные pressure/diagnostics: **не zip всей папки**, использовать отдельный сборщик. Приватный игровой лог, cache, временные файлы и зависимости в ZIP не включаются.
