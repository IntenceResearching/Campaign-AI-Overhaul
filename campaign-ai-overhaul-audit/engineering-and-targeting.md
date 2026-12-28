# Инженеры, SACU и реакции на эксперименталы

2026-12-09. Дополнение к первичному аудиту v21. **В этом проходе gameplay-код не менялся.**
Основание: пользователь наблюдал избыточное/бесконечное производство неиспользуемых SACU, сбор неработающих или неподходящих отрядов против эксперименталов, атаку посторонних объектов вместо ожидаемой цели.
Это симптомы без привязанного mission log/replay, а не установленные причины.

Сравнение наследуемых функций: FAF develop `5cf4b9d6023b5e66bf1a22b03bd3354acd8950ae`, не обязательно пользовательская stable-сборка.

## Карта зависимостей

```text
BaseManager target / functionality / active / base radius
  ├─ обычные инженеры: builders → PBM → split → CurrentEngineerCount
  │    → expansion → assist conditional → start conditional
  │    → обычное строительство → permanent factory assist
  │    → unfinished → generic assist → patrol
  └─ SACU: GateCountAndNeed → PBM Gate builder → build callback (+Building)
       → DisbandAI / ArmyPool → form-only sCDR builder → split
       → CurrentSupportACUCount++ / Building-- / death callback
       → enhancements → обычное строительство → unfinished → generic assist → patrol

ReactiveAI trigger (human blueprint stats, category tables)
  → AirAttacks children / ChildCount / PBM unit templates
  → AttackManager combine child platoons
  → master PlatoonData.CategoryList
  → inherited CategoryHunterPlatoonAI
  → category target AttackTarget OR generic AggressiveMove fallback
```

У инженеров и anti-experimental aircraft нет единого общего счётчика: связь прежде всего через экономику/фабрики, PBM и задачи BaseManager. Не следует объяснять оба симптома одним инженерным лимитом.

## 1. SACU не имеют той же очереди задач, что обычные инженеры

`hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua:326–447`.
Обычный SingleEngineer выполняет AssistConditionalBuild/CanConditionalBuild/DoConditionalBuild.
SingleACU (им же управляются SACU) этих веток **не содержит**, нет и permanent factory assist/expansion dispatch.
Если миссия ожидает SACU как основных инициаторов conditional experimental builds, текущая ветка этого непосредственно не делает. Generic assist может помогать уже начатому строительству, но не заменяет запуск conditional build.
Это различие реализации, не автоматически баг: автор мог сознательно ограничивать SACU.
В сочетании с отсутствием доступных строек, assist-целей и выключенным патрулём idle-SACU возможен даже без ошибки.

## 2. Assist без таблицы Assist падает до выбора задачи

**Воспроизведено изолированным Lua-вызовом.**
`BaseManagerAssistThread:793–798` делает:

```lua
local assistData = platoon.PlatoonData.Assist
local beingBuiltCategories = assistData.BeingBuiltCategories or {...}
```

Нет `or {}` у самой assistData. Дефолтные SACU builders в `BaseManager.lua:780–824` задают BaseName/NumBuilding, не Assist. Split копирует эти PlatoonData в single-SACU platoon. Наследуемый `Platoon:SetPlatoonData` в проверенном FAF просто deep-copy, не добавляет Assist.
Когда SACU доходит до assist-ветки без обогащённых миссией данных, рабочая coroutine может завершиться с `attempt to index ... assistData`.
Юнит остаётся живым и уже учтённым в CurrentSupportACUCount. Поэтому это сильный кандидат для **неиспользуемых** SACU, но само по себе скорее подавляет новый заказ, чем доказывает бесконечный выпуск.
Аналогично уязвим обычный инженер с такими же неполными данными. В сравниваемом develop у FAF assist-функция тоже ожидает Assist; совместимость default caller/callee нужно проверять целиком, а не приписывать дефект исключительно модифицированному callee.

Кандидат минимального исправления: `platoon.PlatoonData.Assist or {}`; отдельно проверять действительность юнита/BaseManager и последующие ветки. Пока не применено.

## 3. Заказ/учёт SACU: бесконечность не подтверждена

- `BaseManager.lua:93–95`: target=1, current=0, building=0 по умолчанию.
- `BaseManagerBuildConditions.lua:399–429` GateCountAndNeed проверяет число gates внутри радиуса и **current + building + batch** против target. Сам по себе predicate не безлимитен.
- `BaseManagerSupportACUsStarted` добавляет NumBuilding при запуске заказа.
- `BaseManagerNeedsSupportACUs:151` для form-only builder сравнивает target с current (без building): это подбор уже готовых SACU, не непосредственное строительство.
- `BaseManagerSupportACUPlatoonSplit:91–129` повышает current и снижает building только для принятого SACU ниже лимита. Лишние юниты возвращаются через disband, без этой корректировки.
- Destroyed callback уменьшает current, используя **текущий** unit.BaseName, не сохранённого владельца регистрации. Дублирующиеся регистрации/переназначение требуют проверки; `Subtracted` устанавливается при смерти, не при первой регистрации.
- `UpgradeCheckThread:376–405` каждые 10 секунд уменьшает building на 1, если не видит ни одного ENGINEER build order во всех фабриках базы. Это общий сигнал для инженеров/SACU, не индивидуальная сверка заказов.

Нельзя утверждать, что gates здесь обязательно не учитываются: GetAllBaseFactories наследуется; проверенная FAF-реализация PBMGetAllFactories собирает все PrimaryFactories, включая Gate.
Риски рассогласования: отмена/rolloff, очереди ещё не видны/уже исчезли, устаревший список фабрик, перемещение SACU из радиуса, смена базы/армии, death callback старой базы. Ни одна из этих причин пока не воспроизведена в миссии.

**Что логировать:** base/army, target/current/building, фактические SACU в радиусе и всей армии, entity ID/BaseName/platoon каждого принятия и смерти, каждый gate order и его callbacks, момент срабатывания failsafe. Сопоставлять после нескольких циклов производства. Существующая transport diagnostics этого не измеряет.

## 4. ReactiveAI не привязывает отряд к конкретному entity

`hook/lua/AI/OpAI/ReactiveAI.lua:20–123` задаёт CategoryList и условия по blueprint statistics игроков.
Здесь нет передачи ID конкретного экспериментала в master platoon. TrackingCategories — унаследованная глобальная таблица категорий FAF.
Anti-experimental реакция означает **охоту на категорию**, а не контракт «всегда атаковать именно тот юнит, который включил реакцию».

Мод меняет состав/количество детей; например ExperimentalLand: StratBombers/HeavyGunships/Gunships/Bombers, ChildCount=4. В сравниваемом develop другой состав и ChildCount=3. Это не автоматически ошибка: доступность зависит от фабрик и unit templates конкретной миссии.
Нужно проверить, какие child builders реально созданы/разрешены, что они строят и какие AMPlatoons содержат. Нельзя объявлять проблему состава установленной только по названиям Children.

## 5. Потеря фокуса: явный fallback + повторная выдача команд

Мод **не переопределяет** CategoryHunterPlatoonAI. Проверенная реализация — FAF `lua/ScenarioPlatoonAI.lua:700–764`.

- Перебирает human enemies и CategoryList. Нет закрепления за первоначальным entity или focus-player.
- Если category target не найден, ищет ближайшего обычного врага и делает **AggressiveMoveToLocation**, иначе идёт в точку максимальной угрозы. Это явный путь к описанному «атакуют что попалось».
- После нахождения category target не присваивает `target = newTarget`. Поэтому на следующих итерациях снова Stop/AttackTarget даже при той же цели. Изолированная проба: **два вызова AttackTarget за две итерации с одной неизменной целью**.
- Внешний цикл по игрокам не прекращается при найденной цели: последующие подходящие игроки могут заменить цель и выдать ещё одну команду в том же проходе. Перемешивание игроков может давать переключения, не связанные с расстоянием до предыдущей цели.
- Нет явной проверки возможности отряда наносить урон конкретной цели перед AttackTarget. Достаточность engine AttackTarget и подбор child units требуют отдельного теста (вода/суша/воздух).

Это подтверждённые свойства прочитанного кода, **не доказательство, что именно эта функция управляла пользовательским отрядом**. Миссия может задавать другую AIThread или перезаписывать PlatoonData.
Изолированная fallback-проба подтверждает generic aggressive move при отсутствии category target. Она не моделирует реальный выбор оружия/автоатаку по пути.

## 6. Формирование отряда и выдача данных

`AttackManager.lua:280–400` объединяет child platoons по совпадению AMPlatoons с master name; затем задаёт PlatoonData и запускает AIThread. Для master это правильный видимый порядок.
UsePool дополнительно забирает юнитов из ArmyPool; он может менять состав, но включение в конкретной миссии неизвестно.
`campaign-ai.lua:589–635` у PBM запускает ForkAIThread/SetAIPlan **до** SetPlatoonData. Это потенциальная зависимость от планировщика: если thread начинает работу сразу, он увидит старые/пустые данные. Здесь не проверена фактическая семантика ForkAIThread FAF — не объявляем доказанной гонкой и не переставляем операции без теста.

## План исправлений/проверок

1. Безопасно проработать assistData default и regression-пробу рабочего прохода SACU без Assist.
2. Добавить отдельную **opt-in engineering/reactive diagnostics**, не смешивать с транспортной: события рождения/учёта/заказов/задач SACU, составы children/master, реально выбранный AIThread и category/entity target, причины fallback.
3. Охотник: сначала подтвердить функцию на целевой FAF-сборке; затем сохранять выбранную цель, выбирать одного подходящего врага за проход, явно решить политику target lost (ожидание/перенацеливание/общая атака). Это изменение поведения, не просто исправление имени.
4. Не менять SACU cap вслепую. Проверить одну базу с 1 gate, затем 3 gates; отмена, гибель при rolloff, смена лимита/радиуса, захват и переподчинение. Строительство и полезность оценивать раздельно.
5. Для reactive — экспериментал у одного игрока, затем у двух; цель погибает до сборки, недоступная цель, нет нужного child type, переход фазы/радиуса/другой армии. Записать mission+version, FAF build, набор модов и entity IDs.

## Проверки здесь

`test_engineering_probes.py`: Assist nil crash (Lua), отсутствие direct conditional dispatch у SACU (статическая проверка), repeated AttackTarget и generic fallback (Lua на **внешнем FAF snapshot**).
Последние две пробы требуют `.cache/fa` с указанным выше commit; без исходника явно SKIP. Кэш не включён в Git. Можно клонировать FAF в `.cache/fa` и checkout указанного commit внутри этого внешнего кэша.
Все пробы вместе: **10/10 PASS, 0 SKIP** на данном snapshot. PASS у crash-пробы означает воспроизведение ошибки, не её исправление.

```sh
.cache/audit-venv/bin/python -m unittest discover -s campaign-ai-overhaul-audit/tests -v
```

В игре не тестировалось. Исторические сообщения и предложения пользователя не считаются принятыми/использованными автором мода.

## Уточнение пользователя: накопление у rally point и gate repeat

Пользователь уточнил: под неправильным формированием понимается **не неверный набор типов**, а непрерывное производство вплоть до примерно 100 бомбардировщиков, остающихся у rally point без вылета. Число — наблюдение пользователя, не измерение из полученного replay.
Приоритет диагностики переносится с оружия/состава на production → ArmyPool → child formation → AM counter/condition → master dispatch. Target hunter становится вторым этапом: если master не сформирован/не запущен, он ещё не управляет этими самолётами.

Нужно различить: самолёты застревают в ArmyPool, в child platoons либо в готовом master без рабочего AI. При каждом заказе и попытке формирования фиксировать builder/master names, template, CanFormPlatoon result, handles/timeouts, AMPlatoonCounter/ChildCount, AMPlatoons membership, фактический AIThread. Непрерывные новые заказы при непризнанных готовых units могут создавать накопление без factory repeat.

Для SACU пользователь предложил проверить именно **повтор очереди gate** (заказать SACU и включить repeat), а не только лимиты BaseManager.
Первичный поиск по всему `Coop_AI_Mod` не выявил SetRepeatQueue/SetRepeatBuild/RepeatBuild/RepeatQueue. В текущем моде заказ идёт через `aiBrain:BuildPlatoon` (`campaign-ai.lua:478`); реализация самого BuildPlatoon в исследованных Lua-файлах не найдена, возможен native путь. Отсутствие прямого вызова в моде не исключает включение repeat кодом миссии, базовым game code или сохранённым состоянием gate.
`RepeatExecution` в FAF CampaignAIBrain — повтор исполнения AI-плана, **не доказательство factory queue repeat**; эти понятия не смешивать.
Следующий runtime-срез: состояние repeat каждого gate, очередь/active build, время каждого PBM BuildPlatoon и его callbacks. Если gate продолжает выпускать SACU без новых PBM orders, проверять queue repeat/другой источник приказов; если каждому выпуску соответствуют новые PBM orders, проверять demand/counters. Текущее состояние repeat и причина включения пока неизвестны. Код в этом уточняющем проходе не менялся.

## Игровой результат diag1.4: Meltdown, game_28242542.log

Пользователь: отряды начали действовать, один SACU и несколько инженеров на side-base, затем его ACU уничтожен; замечено самоубийство инженеров. Это положительный локальный результат работы отрядов, **не универсальное подтверждение исправности**.
Скриншот и машинная сводка/хеш лога — `evidence/meltdown-diag1.4/` (полный персональный лог во внешние сервисы/issue не выкладывался).

В полученном логе 10794 строки, 7768 диагностических событий: 38 order, 44 formed, 12 dispatch, 4 pbm_compact. Нет `Error running lua script:`. Ранее блокировавшая PBM ошибка не повторяется. Air 382 slots→112 builders и Land 457→35 при первом уплотнении; после расширения ещё два уплотнения. Это **runtime-подтверждение существования дырок** и успешного прохождения их в данном запуске.
Одна заявка BaseManager_sCDRDisband_1 в t=1.3, один sacu_accepted t=102.2. У западной базы current=1/building=0 после t=122.5 и до последней сводки t=607.3. Бесконечный заказ SACU в этом отрезке **не воспроизведён**. Повтор gate остаётся unknown (`unavailable`), не объявляется выключенным.

### Самоубийство инженеров: явная функция исходного мода

`BaseManager.lua:711` подключает EngineerUpgradeBehavior к engineer work platoons.
`BaseManagerPlatoonThreads.lua:EngineerUpgradeThread` (около 1480–1510) для T1/T2 выполняет:

```lua
if BMBC.HighestFactoryLevelGreater(aiBrain, TechLevel, BaseName)
    and not unit:IsUnitState('Building') then
    unit:Kill()
    return
end
```

По комментарию автор хотел так заменять низкотехнологичных инженеров более высокими.
Но проверка не ждёт рождения замены, не проверяет свободный build capacity и учитывает **любую FACTORY TECH3**, не исключая gate/air/naval. В исследованном blueprint XSB0304 есть FACTORY/GATE/TECH3; сам gate наблюдается в логе на западной базе. Поэтому gate может ошибочно быть принят за возможность строить T3 обычных инженеров. Тот же широкий фильтр применён в HighestFactoryLevel, который разрешает/блокирует builder tiers.
Это подтверждённая цепочка кода и сильный кандидат для наблюдения пользователя; **в текущем логе нет маркера непосредственно перед Kill**, поэтому каждую конкретную гибель нельзя объявить доказанным вызовом этого thread. Другие явные Kill есть в transport leftovers/load failure.
Следующее изменение разумно делать узко: лог `engineer_retire` непосредственно перед Kill с причиной/tech/base/blueprint; согласованно проверить factory eligibility у обоих predicates. Не отключать весь механизм незаметно и не утверждать, что исключение одного gate решит случаи с air/naval factories.

### Коррекция прежнего вывода о Assist

Восемь assist_missing_data, включая **тот же SACU platoon**, после чего он снова получает patrol/construction/assist (t=195.8 construction, t=523.4 patrol, t=622.4 assist). Lua traceback об assistData отсутствует.
Значит, **предыдущую формулировку про доказанное падение рабочего потока на текущем FAF отозвать**: isolated Lua crash не переносится автоматически на FAF Lua/runtime. Причина отличия (nil indexing/dialect/preprocessing и пр.) здесь не установлена. Наличие пустых Assist данных подтверждено, но прекращение AI-потока этим в данном запуске опровергается дальнейшими событиями того же platoon.
Наш Read helper также слишком узко считает доступными только методы с `type == 'function'`; FAF callable objects могут выглядеть иначе. `entity=unavailable`/`idle=unavailable` не означает отсутствия API у движка. Для следующих диагностических изменений проверять iscallable/pcall на целевой сборке. По этим unavailable значениям нельзя делать выводы об активности/repeat.

Оставшиеся UI Top/Right ошибки по-прежнему присутствуют; эта проверка их не исправляет. Новая игровая сборка в этом проходе не создана.
