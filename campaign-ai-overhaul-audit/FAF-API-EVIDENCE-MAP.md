# FAF API: что подтверждено, а что нет

Выжимка по пяти вопросам. Источники различаются, и это важнее самих ответов:

| Метка | Что значит |
| --- | --- |
| **ИСХОДНИК** | читал реальный файл FAF `f643861f1a37c4f7d72d66582d7cd495c442a515` (game build 3841) |
| **В ИГРЕ** | есть строка лога или подтверждённое наблюдение в этом проекте |
| **ПРЕДПОЛОЖЕНИЕ** | выведено логически, в игре не проверено |
| **НЕТ ДАННЫХ** | в проекте таких сведений нет, отвечать нечем |

Версия FAF в логах этого проекта — build 3841, commit
`f643861f1a37c4f7d72d66582d7cd495c442a515` (из `engine.log` пользователя).
Это не обязательно то, что стоит у другого игрока.

---

## 1. Очередь фабрики из sim

### Что возвращает `GetCommandQueue()` — ИСХОДНИК

`lua/sim/Unit.lua:5248` — это обёртка над движком:

```lua
GetCommandQueue = function(self)
    local queue = cUnit.GetCommandQueue(self)
    if queue then
        for k, order in queue do
            if order.targetId then
                local target = GetEntityById(order.targetId)
                if target and IsEntity(target) then
                    order.target = target
                    order.x, order.y, order.z = moho.entity_methods.GetPositionXYZ(target)
                end
            end
        end
    end
    return queue
end,
```

Отсюда твёрдо:

- возвращается **массив ордеров**, а не агрегат;
- у каждого ордера есть `commandType` (число) и `blueprintId`;
- `targetId` — сырой entity id, и FAF сам подставляет `target` и координаты;
- **порядок массива — это порядок исполнения** (это подтверждает `lua/ui/game/rallypoint.lua:17`,
  который берёт `commandQueue[table.getn(commandQueue)]` как «последнюю команду» —
  именно её игра рисует как точку сбора).

### Граница цикла — ИСХОДНИК

`commandType` однозначен, таблица `UnitQueueDataToCommand` в
`lua/sim/commands/shared.lua:237`:

```
2 = Move      4 = FormMove     8 = BuildMobile    9 = BuildAssist
10 = Attack   15 = Guard       16 = Patrol        18 = FormPatrol
19 = Reclaim  20 = Repair      21 = Capture       ...
```

Для фабрики цикл = **один `BuildMobile`/`BuildFactory` ордер**, и границу видно
по смене `blueprintId` в очереди плюс по `UnitBeingBuilt`. Проект уже
пользуется этим в игре: `queue_first_type` в `CoopEngineerCensus` печатает
`commandType` и `CommandType` (порядок перебора — `first.commandType or
first.CommandType or first.type`, потому что имена полей у разных сборок
различаются — `CoopEngineerCensus.lua:96`).

### Устойчивый ID производственного заказа — НЕТ ДАННЫХ (и, вероятно, нет)

В исходниках FAF сущности «производственный заказ» с идентификатором нет.
В ордере есть `commandType` + `blueprintId` + `targetId`/координаты, но нет
поля вида `orderId`. Уникальность заказа можно восстановить только косвенно —
по `UnitBeingBuilt.EntityId` (он есть, но ордер уже исполняется) или по
порядковому номеру в очереди.

**Практический вывод:** стабильно идентифицировать заказ можно парой
`(EntityId фабрики, порядковый номер в очереди, blueprintId)`. Это
**ПРЕДПОЛОЖЕНИЕ** — в игре такой ключ не применялся.

### Ограничение, подтверждённое в игре

Проект уже обжигался на этом: `IsRepeatQueue` есть только у `UserUnit`
(`engine/User/UserUnit.lua:268`), то есть в UI, **а не в sim**. Диагностика
поэтому печатает `repeat=unavailable`, и это не «repeat выключен»
(`DIAGNOSTIC-TEST.md:27`). В игре наблюдалось `repeat=unavailable` в
`diag1.5`, `safety1.0`, `assist1.0` — три отдельных лога.

Также в игре: `queue_count=0` у gate при `repeat=unavailable` не доказывает,
что повтор выключен (`safety1.0-game-28242637.md:15`).

---

## 2. Ассистенты и callbacks

### Как фабрики-ассистенты получают заказы — ИСХОДНИК + ИГРЕ

PBM выдаёт остальным фабрикам `IssueFactoryAssist` на primary
(`campaign-ai.lua:306–316`):

```lua
PBMAssistGivenFactory = function(self, factories, primary)
    for _, v in factories do
        if not v.Dead and not (v:IsUnitState('Building') or v:IsUnitState('Upgrading')) then
            local guarded = v:GetGuardedUnit()
            if not guarded or guarded.EntityId ~= primary.EntityId then
                IssueToUnitClearCommands(v)
                IssueFactoryAssist({v}, primary)
            end
        end
    end
end,
```

**Важно:** `IssueToUnitClearCommands` здесь **затирает очередь ассистента**. Это
штатное поведение FAF, не баг мода. Ассистент не имеет своей очереди — он
разделяет производство primary, поэтому «своей» повторяемой очереди у него нет.

### На каких объектах срабатывают callbacks — ИСХОДНИК

- `AddOnStartBuildCallback` = `AddUnitCallback(fn, "OnStartBuild")`
  (`lua/sim/Unit.lua:4443`). Срабатывает на **строителе**, когда он начинает что-то
  строить.
- `OnStopBuild` — на **фабрике и на строителе**, но с разными аргументами.
  `Unit.OnStopBuild(self, built, order)` на строителе (`Unit.lua:3033`),
  `FactoryUnit.OnStopBuild = function(self, unitBeingBuilt, order)` на фабрике
  (`FactoryUnit.lua:132`).
- `AddOnUnitBuiltCallback` (`Unit.lua:4461`) — это отдельный реестр
  `EventCallbacks.OnUnitBuilt` с фильтром по категории, и он вызывается **из
  `Unit.OnStopBuild`** через `DoOnUnitBuiltCallbacks(built)` (`Unit.lua:3037`).
  То есть `OnUnitBuilt` — не независимое событие «юнит готов», а следствие
  `OnStopBuild` у строителя.

### Может ли юнит следующего цикла завершиться раньше предыдущего — ДА, И ЭТО ПОДТВЕРЖДЕНО ИСХОДНИКОМ

Это, пожалуй, самый ценный ответ из всего разбора.

`FactoryUnit.OnStopBuild` (`FactoryUnit.lua:132–167`) делает:

```lua
if not (self.FactoryBuildFailed or IsDestroyed(self)) then
    self:StopBuildFx()
    local spin = nil
    if not EntityCategoryContains(categoriesAIR, unitBeingBuilt) then
        spin, x, y, z = self:CalculateRollOffPoint()
        IssueToUnitMoveOffFactory(unitBeingBuilt, rollOffPoint)
    end
    self:ForkThread(self.FinishBuildThread, unitBeingBuilt, order, spin)
end
```

А `RolloffBody` (`FactoryUnit.lua:392–417`) ждёт, пока юнит **физически отъедет**
от build pad:

```lua
repeat
    unitPosition = unitBeingBuilt:GetPosition()
    d = dx*dx + dz*dz
    WaitTicks(2)
until IsDestroyed(unitBeingBuilt) or d > size
```

Между `OnStopBuild` и готовностью к следующему циклу стоит **fork-поток**,
который ждёт анимации и физического отъезда. Отсюда:

- **порядок вызовов `OnStopBuild` = порядок завершения сборки** (это надёжно);
- **порядок появления юнитов на карте — нет**: `FinishBuildThread` — отдельный
  поток на каждую единицу, и они перекрываются;
- юнит, построенный вторым, вполне может выехать раньше первого, если первый
  застрял на выезде.

В игре это видно косвенно: у бомбардировщиков и ассистентов порядок
`order`/`formed` в логах не совпадал с порядком появления в пуле
(`overlord-air-28243021.md:21`). Прямого замера «юнит N выехал после N+1» в
логах проекта нет — **ПРЕДПОЛОЖЕНИЕ** на уровне вывода из кода.

### Отдельно про авиацию — ИСХОДНИК

```lua
-- Air units don't need the move order since they fly off the factory by themselves
```

`IssueToUnitMoveOffFactory` для воздуха **не выдаётся вообще**. Значит все
рассуждения про roll-off и ориентацию к воздуху не применяются: самолёт
покидает фабрику сам, и на него действует только заявленная
`GetRallyPoint()`.

---

## 3. Сбор юнитов у точки сбора без порчи roll-off

### Что проверено — ИСХОДНИК

Штатный механизм целиком такой:

1. `FactoryUnit.OnStopBuild` выдаёт `IssueToUnitMoveOffFactory(unit, rollOffPoint)`,
   где точка — **ближайшая к rally point** из `Blueprint.Physics.RollOffPoints`
   (`CalculateRollOffPoint`, `FactoryUnit.lua:314–364`).
2. Только **после** этого `FinishBuildThread` делает `DetachFrom` и переходит в
   `RollingOffState`.
3. Сам rally point хранится не в отдельном поле, а **как последний ордер в
   очереди фабрики** (`lua/ui/game/rallypoint.lua:17`).

Следствия, которые можно утверждать:

- **`IssueToUnitClearCommands(фабрика)` стирает её точку сбора**, потому что
  точка сбора — это ордер в той же очереди.
- `CalculateRollOffPoint` учитывает rally point **фабрики-ассистента**: если
  фабрика guard'ит primary, берётся rally primary (`FactoryUnit.lua:324–337`).
- Порядок «move off factory → потом rally» зафиксирован комментарием в коде
  («has to be issued this tick so that rally points are issued after it»).

### Проверенный способ собрать юнитов — НЕТ ДАННЫХ

В проекте **нет** опробованного способа собрать юнитов у точки, не затронув
roll-off, штатный rally и ручные приказы. Такого механизма никто не писал и не
тестировал.

**ПРЕДПОЛОЖЕНИЕ** (по исходнику, не проверено): безопаснее работать на уровне
**платуна**, а не очереди фабрики. Проект уже так и делает в
`CoopBonusFactoryEngineers.AdoptPlatoon`: юнит извлекается из платуна PBM,
переводится в собственный платун и получает `IssueGuard({unit}, target)`
(`CoopBonusFactoryEngineers.lua:624`). Фабричная очередь при этом не трогается
вообще. В игре это подтверждено: `adopted=24 batches=5` в
`game_28255170`, `guard_orders` растут, очереди фабрик не падают
(`game-28255170-v49-review.md`).

Обратная сторона: `AdoptPlatoon` вызывает `platoon:Stop()`, то есть **затирает
приказы юнита** — если у инженера был ручной приказ игрока, он пропадёт.
Мод этого не различает. Это известное ограничение, а не испытанное решение.

---

## 4. `IssueFormMove`, `IssueFormPatrol`, строй и авиация

### Что подтверждено — ИСХОДНИК

- `FormMove` = `commandType 4`, `FormPatrol` = `18` (`shared.lua:246,302`).
  `UnitQueueDataToCommand[4].Callback = IssueMoveCallback`, то есть
  **`FormMove` исполняется как обычный `IssueMove`, но с флагом строя** —
  отдельной native-функции за ним нет.
- `FormPatrol` аналогично — `IssuePatrolCallback`, «но строем».
- `FormAttack` = `11` — `IssueAttackCallback` со строем.

### Что подтверждено в игре

Команды типа 4 действительно выдаются и видны в очереди:

```
Trace 2: t=239.5, queue commandType=4 к (324.5,25,569.5)
```

`trace1.1-game-28242740.md:9`, `observe-game-28242786.md:8`. Координаты
совпали с маркером `TransportReturn` публичной карты.

**Но:** эти FormMove выдавал не мод и не `IssueFormMove` из нашего кода. В
репозитории `IssueFormMove` **не встречается ни разу** — ни в моде, ни в
аудите. Источник тех команд не установлен: `trace1.1` прямо говорит «конкретные
источники этих команд не установлены, нельзя все три события безоговорочно
атрибутировать одному вызову MoveToLocation» (`:9`).

### Строй при движении и в бою — НЕТ ДАННЫХ

Ни одного проверенного наблюдения о том, **сохраняется ли строй** на
переходе и в бою, в проекте нет. Известно только:

- `AttackManager` ставит `SetPlatoonFormationOverride('GrowthFormation')`
  (`AttackManager.lua:353`) и `AssignUnitsToPlatoon(..., 'Attack',
  formation)` (`:406`);
- в шаблонах воздуха стоит `AttackFormation` (`AirAttacks_save.lua:50`).

Это назначение строя, а не доказательство, что он держится.

### Авиация отдельно — ИСХОДНИК + НЕТ ДАННЫХ

Из исходника: воздух **не получает** `IssueToUnitMoveOffFactory`, уходит с
фабрики сам, и `CalculateRollOffPoint` для него не вызывается. Значит строй
самолётов задаётся **только** платуном, а не roll-off.

Проверок «держится ли строй самолётов в бою» — **нет**.

### Один отрицательный результат

`IssueFormPatrol` в репозитории тоже отсутствует. Попытка объяснить возврат
инженерного десанта через form-команды была **опровергнута**: тип 4 — это
`FormMove`, а не `Capture`/`Reclaim`, и `CaptureAI` в этой ветке использует
`MoveToLocation(retPos,false)` (`engineer-attack-recon.md:5`).

---

## 5. Десинки, конфликты хуков, производительность

### Десинк — что реально есть в логах

**Один** документированный случай: `jr8dxd7.log`
(`evidence/jr8dxd7-crash-review.md`).

```
строка 2348, 2351 — Checksum for beat 0 mismatched
строка 2449      — Desync at beat 1 tick 0.20000000298023
строка 2450      — worker_started t=1
```

Подтверждено:

- расхождение simulation **в самом начале**, beat 0/1, а не «поздний всплеск
  нагрузки от большого числа инженеров»;
- desync **раньше** старта upgrade-worker мода на `t=1` — значит конкретно
  этот новый приказ начальное расхождение не объясняет;
- **причина не установлена**. Ни один мод не назначен виновным за присутствие:
  одновременно грузились BrewLAN, BlackOps, Roguelike и другие sim-моды.

Чего в логе **нет**: exception/access-violation stack, crash dump, exit code,
out-of-memory. Поэтому «виноват GPU/драйвер/память» из двух D3D9 warnings не
следует (`:69–73`).

### Хуки — что подтверждено

- **Конфликт с оригинальным модом.** `conflicts = { "coop_ai_mod_v21" }` в
  `mod_info.lua` и текстовое предупреждение. Это **объявленный** конфликт;
  сосуществование **не тестировалось ни разу**
  (`CONFLICTWARN1.0-TEST.md`). Поведение конкретного менеджера модов
  относительно поля `conflicts` не проверено.
- **`Unit.OnStopBuild` как оракул приказов — ложный путь.** В v29 был общий
  мост через `Unit.OnStopBuild`, в OBJECTIVETRACKING1.1 его **убрали** и
  вернули исходный campaign-cheat hook. Причина в коде: faction-оверрайды
  могут делегировать **без аргумента `order`**, поэтому `OnStopBuild` не
  годится как источник истины о заказе
  (`hook/lua/sim/units/FactoryUnit.lua:1–2`: «Unit.OnStopBuild is not an
  order oracle»). Сейчас перехват идёт в `FactoryUnit.UpgradingState.OnStopBuild`
  и `StructureUnit.UpgradingState.OnStopBuild`.
- **Скрытая зависимость от порядка импортов.** Обращение к несуществующему
  глобалу `FailSafeUpgradeBaseManagerStructure` падало в strict-среде: даже
  `type(MissingGlobal)` сначала читает глобал. В игре это дало
  `access to nonexistent global variable` в `game_28245491`
  (`mission-objective-upgrade-audit.md:39`). В следующей игре
  (`game_28245599`) — ноль таких ошибок.

### Производительность — что подтверждено

Подтверждено **ровно одно**, и это честный отрицательный результат:
диагностический снимок `[COOP_ATTACK_LIFE]` вызывался **каждые ~10 секунд вместо
заявленных 30**, и это нашли по логу `game_28242977`
(`LIFECYCLE1.1-TEST.md:3`). Добавили независимый ограничитель по армии.

Влияние на FPS — **не измерено ни разу** («её фактическое влияние на FPS
неизвестно»).

Отдельно: `table.sort` в PBM заменили на insertion sort на месте из-за
несовместимости с sparse-списками builders. Стоимость квадратичная, но
выполняется только по `NeedSort`; на больших списках builders нагрузку надо
учитывать (`DIAGNOSTIC-TEST.md:79`).

В `game_28255170` (v49) диагностика пишет 1041 строку `[COOP_PRODT]` за 975
секунд — примерно 1 строка в секунду. Это **наблюдение**, не замер стоимости.

### Чего нет

- Нет ни одного теста на desync. Все отчёты повторяют одну формулировку:
  «не запуск FAF/LuaPlus и не desync-тест» (`TRACE1.1`, `PROBE1.0`,
  `LIFECYCLE1.0`, `CONDITIONAL1.0`, `ASSIST1.2`).
- Нет теста multiplayer 4+ и save/load.
- «Отсутствие статтеров» привязано к единственному однопользовательскому логу
  и в остальных отчётах помечено как непроверенное.

---

## Сводка: что можно утверждать

| Вопрос | Статус |
| --- | --- |
| `GetCommandQueue()` возвращает массив ордеров с `commandType`, `blueprintId`, `targetId` | **ИСХОДНИК** |
| Существует устойчивый ID производственного заказа | **НЕТ** (в API такого поля нет) |
| Порядок в очереди = порядок исполнения | **ИСХОДНИК** |
| Порядок вызовов `OnStopBuild` = порядок завершения сборки | **ИСХОДНИК** |
| Юнит следующего цикла может выехать раньше предыдущего | **ИСХОДНИК** (fork-поток + ожидание отъезда) |
| Ассистенты не имеют своей очереди, `IssueToUnitClearCommands` её затирает | **ИСХОДНИК** |
| Воздух не получает `IssueToUnitMoveOffFactory` | **ИСХОДНИК** |
| `IsRepeatQueue` только в UI, не в sim | **ИСХОДНИК** + `repeat=unavailable` в трёх логах |
| Точка сбора = последний ордер очереди, `ClearCommands` её стирает | **ИСХОДНИК** |
| Есть проверенный способ собрать юнитов без порчи rally | **НЕТ ДАННЫХ** |
| `FormMove`/`FormPatrol` исполняются как Move/Patrol со строем | **ИСХОДНИК** |
| FormMove реально выдаётся в игре | **В ИГРЕ** (`commandType=4`) |
| Мод сам использует `IssueFormMove` | **НЕТ** (ни разу в репозитории) |
| Строй держится на переходе и в бою | **НЕТ ДАННЫХ** |
| Строй авиации проверялся | **НЕТ ДАННЫХ** |
| Причина известного desync установлена | **НЕТ** (ранний, beat 0/1) |
| Конфликт с оригинальным модом проверялся | **НЕТ** (только объявлен) |
| Влияние диагностики на FPS измерялось | **НЕТ** |

## Что стоит проверить, если это нужно для дела

1. **Очередь фабрики как источник заказа.** Сейчас в игре читается только
   `GetNumBuildOrders` (длина). Чтение `GetCommandQueue()[1].commandType` даст
   тип фактически исполняемого цикла — это дёшево и уже поддержано
   `CoopEngineerCensus`.
2. **`OnStopBuild` как сигнал «фабрика освободилась».** Из исходника он
   срабатывает до выезда юнита, поэтому «освободилась» и «юнит уехал» — разные
   моменты. Если проекту нужен второй, его надо брать из `RollingOffState`.
3. **Сбор у точки.** Начинать с платуна (`IssueGuard`/`IssueMove` на конкретных
   юнитов), не трогая фабричную очередь, — так уже работает bonus-ветка и это
   в игре подтверждено.
