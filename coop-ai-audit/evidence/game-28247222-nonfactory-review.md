# game_28247222 — нефабричные upgrades v32: разбор отсутствия эффекта

## Наблюдение пользователя и факты лога

Пользователь не заметил улучшения именно нефабричных структур. Исходный файл `game_28247222.log` (4 383 768 B, SHA-256 `7731c67748d6e1da09bdc7b33f39ce6f3f444ba377eefa69645b191ead4fe3e0`) оставлен приватным во вложениях; в Git добавлена только [whitelisted сводка](game-28247222-nonfactory-summary.json), без полного лога.

- Строки 1778/2577: загружен **STRUCTUREUPGRADE1.0 TEST v32**.
- Строка 1451: `CoopStructureAutoUpgrade=2`; строка 1446: diagnostic mode 6.
- **0** `[COOP_STRUCTURE_UPGRADE]`, в том числе нет `ordered`, `completed` или `worker_error`.
- **0** `Error running lua script:`.
- **8** `[COOP_UNIT_REPLACEMENT]`, все `source=factory_state` и factory blueprint IDs. Это не подтверждение работы нефабричного механизма.
- **71** bonus-loan trace — отдельная подсистема.
- **177** BM failsafe warnings — не число неудачных нефабричных upgrades и не доказательство их причины.

В v32 нет trace запуска worker и причин отказа. Поэтому отсутствие его trace **не позволяет различить** «не запустился», «не прошёл Operating» и «все кандидаты отфильтрованы». Runtime-состояния конкретных радаров/экстракторов лог не содержит; единственная непосредственная причина для каждого здания по этому логу не установлена.

## Доказанный интеграционный пропуск v32

`Registered()` требует одновременно `unit.BaseName == manager.BaseName`, `UnitName` и exact reference в `ScenarioInfo.UnitNames`.

Штатные начальные постройки появляются другим путём, чем здания, построенные инженерами:

- Pinned FAF `BaseManager:SpawnGroup` вызывает `ScenarioUtils.CreateArmyGroup`, настраивает buffs/capture/ammo, **не присваивает BaseName**.
- `ScenarioUtilities.CreatePlatoons` записывает spawned unit в `ScenarioInfo.UnitNames[armyIndex][strName]` и выставляет `unit.UnitName`, но **не BaseName**.
- Инженерный build callback мода, напротив, заполняет и `UnitName`, и `BaseName`.

Итого v32 ошибочно считает поле `BaseName` необходимым свидетельством принадлежности, хотя штатная maintained build group уже знает имя начальной структуры. Я предполагал единый registration contract и проверял в тестах уже размеченные здания. Это реальный пробел реализации и тестового покрытия, а не требование к пользователю менять настройки.

Локальный negative probe выполнен на **точном опубликованном v32 ZIP** и verbatim pinned `SpawnGroup` (адаптирован только generic table-loop для Lupa):

1. Создан owned named canonical-upgradable structure без `BaseName`, присутствующий в army `UnitNames`.
2. Пропущен через настоящий inherited `SpawnGroup` с stub `CreateArmyGroup`.
3. `UnitName` и exact reference сохраняются, `BaseName` остаётся nil, upgrade-приказов **0**.
4. Тому же объекту добавлен только правильный `BaseName`: upgrade-приказов **1**.

Это воспроизводит дефект допуска на stubs, **не является запуском FAF** и не доказывает состояние каждого здания из пользовательского лога.

## Второе ограничение: миссионный FinalUnit

`MissionReserved()` в v32 безусловно пропускает любое имя из `UpgradeTable`, даже когда объект уже достиг `FinalUnit` и имеет следующее каноническое улучшение.

Negative probe точного v32: named owned mex_t2 с каноническим mex_t3 и записью `{UnitName=..., FinalUnit='mex_t2'}` получает **0** приказов. Это следствие намеренно слишком консервативной policy v32, а не проблема поиска модового ID. Ранее эта граница была описана в инструкции, но она заметно сужает ожидаемое «как с заводами» поведение.

В сравнительном pinned Meltdown source (`faf-coop-maps` `2dd9766211bca5004438aa8638ed558d4e5e09d8`) West D3 group содержит 104 units, в том числе один xsb3101 и четыре xsb1202. По pinned FAF RebuildStructuresTemplate четыре T2 mex входят в UpgradeTable; всего для этой группы получается **10** записей (ещё шесть фабрик). Равенство этого исходника установленной карте v0023 не доказано. Это пример совместного действия двух ограничений, **не runtime dump** пользовательской игры.

Глобальный fail-closed порог 64 entries существует в v32, но pinned West-пример имеет только 10: объявлять именно этот порог причиной данного наблюдения оснований нет.

## Проверки разбора

Три новых frozen-v32 negative/evidence probes PASS; полный repository suite **234/234 PASS**, без skips. Здесь PASS означает воспроизведение известного пропуска старого архива, **не его исправление**. [Вывод negative probes](game-28247222-negative-probes.txt).

## Что требуется от исправления

1. Учитывать начальные maintained structures по **именам реально зарегистрированных build groups/templates базы**, а не просто по категории/радиусу/близости. Сохранить army и exact-name-reference проверки, не захватывать чужие или декорации.
2. Разнести «база знает структуру» и «у unit уже есть BaseName». Не менять штатный staff/production/AttackManager ради регистрации зданий.
3. Отдельно решить продолжение выше достигнутого map FinalUnit. Нельзя просто убрать MissionReserved: штатный failsafe сравнивает `UnitId ~= FinalUnit` и может снова вмешаться после нашего upgrade. Нужен согласованный tracking выполнения исходного запроса, без переписывания mission criteria и без downgrade/повторной конкурирующей цепочки.
4. Дать bounded `worker_started`/summary причин отказа, чтобы следующая игра могла показать фактический путь, а не только отсутствие результата. Не писать лог на каждое здание каждый tick.
5. Регрессии должны включать настоящий начальный SpawnGroup-path, achieved/pending mission FinalUnit, naming/ownership/замену, бюджеты 4+ players; stubs не заменяют multiplayer test.

**В этом разборе production-код и игровой ZIP не изменены.** v32 остаётся прежним; новое исправление и игровой результат не заявлены. Подготовленные ранее английские metadata v33 с MacJoystick сохранены отдельно от опубликованного архива.

## Сравнительные исходники

- FAF `f643861f1a37c4f7d72d66582d7cd495c442a515`: `lua/AI/OpAI/BaseManager.lua` (SpawnGroup, AddBuildGroup, StoreStructureName), `lua/sim/ScenarioUtilities.lua` (CreatePlatoons), `lua/BuildingTemplates.lua`.
- `FAForever/faf-coop-maps` `2dd9766211bca5004438aa8638ed558d4e5e09d8`: `X1CA_Coop_004_save.lua`, `X1CA_Coop_004_m1seraphimai.lua`.
- Exact v32 archive SHA-256: `64f50bf14dbaf5921d8716df0d94754e7eec88a763c4f48a0a26f9d0732aa15f`.
