# CoopAttackPressure × Revenge: полная карта механики (документально)

Статус: инвентаризация + предложение унификации (v71). **Механика вырезана в v72** — документ сохранён как карта удалённого кода и основа реконструкции; обратный скан намерения и разрывов: `PRESSURE-REVENGE-REVERSE-SCAN.md`.
База: v71 (commit `65084d5`). Номера строк — по дереву v71.

## 0. Суть одной строкой

Механика одна по цели («после полной потери отряда ИИ — дополнительные пачки через стоковый AttackManager»), но выросла из двух реализаций:

1. **Pressure** (прототип, v37 `#OPTIONS1.0`): наблюдение за когортой отряда + очередь обычных пачек (`stock`) через стоковый диспетчер AttackManager, квота производства детей под очередь.
2. **Revenge** (раунды 7–10 спеки `REVENGE-LIMIT-SPEC.md`, шипнуто в v53 `#REVENGE1.0`): те же наблюдение и очередь, но задачи — только `kind='revenge'` с целью и тиром, сформированная пачка получает атакмув вместо стокового плана.

Склейка выполнена внутри одного модуля `lua/CoopAttackPressure.lua`: revenge-задачи едут в pressure-очереди `state.jobs`, pressure-регистрация (`Start`) вооружает состояние, после чего **стоковые** пачки тоже идут через revenge-путь (`PrepareBatch`/`BatchFormed`). Дополнительно в shipped-папке лежат два неподключённых прототипа (`CoopRevengePolicy.lua`, `CoopRevengeBuilder.lua`) со своей третьей копией пресетных чисел.

Историческая линия (Changelog.md + REVENGE-LIMIT-SPEC.md + фикстура `tests/fixtures/releases/v37/CAIOResolve.lua`):

- v37: пачки по difficulty-множителю (`Boost` в CAIOResolve — живой механизм, фикстура v37: `CoopAttackPressureBoost or 1`).
- Раунд 7 (2026-12-29): «`Boost` удалён» — старые пачки отключены, спроектирован revenge-only вариант с опцией `CoopRevengeCount` (в лобби не доехал).
- Раунд 9: откат файлов к v50, опции мщения из лобби убраны.
- Раунд 10 + дополнение 2026-12-30: revenge в очереди пачек через `RevengeLimitForPreset()` с собственной таблицей `REVENGE_PRESET_LIMIT`, добавлена опция `CoopAttackPressureRevenge`. Скелет `Boost` (поле пресета + поле `ScenarioInfo.CoopAttackPressureBoost` + ридер без потребителей) остался в CAIOResolve.
- v71: пресет-числа унифицированы в CAIOResolve (`Apply()` пишет `Options.CoopAttackPressureRevenge`, `Boost()` — единственный ридер, дубль-таблица в читателе удалена). Этот документ фиксирует всё остальное.

## 1. Инвентарь по файлам

### 1.1 `Campaign_AI_Overhaul/lua/AI/LobbyOptions/LobbyOptions.lua` — две опции одной механики

| Строки | Что |
|---|---|
| 135–145 | Опция 1 «scope»: `label = "CAIO:OPT Extra attack batches after full loss"` (136), `key = 'CoopAttackPressure'` (138), values: 1=Disabled, 2=Allied AI only, 3=Enemy AI only, 4=All AI; `default = 1` (индекс → key 1) |
| 147–164 | Опция 2 «count»: `label = "CAIO:OPT Revenge batches per lost attack squad"` (148), `key = 'CoopAttackPressureRevenge'` (150), values key 0..10 текстами "0".."10"; `default = 1` (индекс → key 0). Help дословно фиксирует связку: *«Has no effect unless Extra attack batches after full loss is enabled for the army»* |
| 301, 750 | Упоминания label в комментариях/диагностике v70 label-pass дедупа (лобби-сторона, не механика) |

### 1.2 `Campaign_AI_Overhaul/lua/CAIOResolve.lua` — пресеты и единственный ридер count

| Строки | Что |
|---|---|
| 17–51 | `PRESETS`: поля `CoopAttackPressure` (24, 33, 42, 51) и `CoopAttackPressureRevenge` (25, 34, 43, 52): Easy 1/0, Medium 3/1, Hard 3/2, Ultrahard 3/3 |
| 83–89 | `Boost()` — единственный ридер count: `Apply()` → `tonumber(Options.CoopAttackPressureRevenge)` → clamp 0..10 → `floor`; нет значения → 0 |
| 91–105 | `Apply()`: идемпотентный оверрайд опций пресетом; строки 103–104 пишут **обе** опции механики соседними присваиваниями |
| 58–79 | `LogLevel/EventsEnabled/FullEnabled/DebugEnabled` — гейт логов механики (`FullEnabled` нужен `Log()` в CoopAttackPressure) |

### 1.3 `Campaign_AI_Overhaul/lua/CoopAttackPressure.lua` (611 строк) — ядро, обе механики в одном файле

Шапка файла (1–3) до сих пор описывает только pressure-прототип: *«Experimental, tightly scoped AM pressure test. Uses the stock AttackManager dispatch cycle and only splits a ready child list after a sampled full-cohort loss…»*. Revenge-блок комментариев начинается на 181.

| Функция / блок | Строки | Роль |
|---|---|---|
| Константы `SAMPLE_TICKS=1`, `MAX_MEMBERS=128`, `active={}` | 4–7 | pressure: параметры сэмплинга и реестр активных наблюдателей |
| `ResolveSelfMod` | 15–45 | общее: поиск копии мода (Z0) |
| `ResolveModule` | 48–57 | общее: кэш CAIOResolve (при неудаче `false` навсегда, без повторов) |
| `PressureMode` | 59–66 | **опция 1**: `Apply()` → `Options.CoopAttackPressure`, whitelist {2,3,4}, иначе 1 |
| `HumanArmySet` | 68–77 | общее: множество армий людей из `ScenarioInfo.HumanPlayers` |
| `EnabledFor` | 79–102 | **опция 1**: scope-гейт по армии (human/civilian/ally/enemy) |
| `PressureEnabledFor` | 106–108 | экспорт гейта наружу (потребитель — DeterministicSquads, см. 1.6) |
| `Log` | 110–115 | общее: пишет только при `FullEnabled()` (CAIO:LOG = Full) |
| `BaseActive` | 117–125 | общее: `brain.BaseManagers[location].Active` |
| `UnitTier` / `MajorityTier` | 129–150 / 152–164 | revenge: тир юнита (категории bp → цифра в id), доминантный тир когорты |
| `SimRandomInt` / `ShuffleList` | 166–173 / 175–180 | revenge: синхронный `Random()`; шаффл кандидатов |
| Комментарий revenge-блока | 181–189 | фиксирует семантику: «bonus batch of the same queue… no normal replacement job» |
| `REVENGE_GLOBAL_CAP = 100` | 190 | revenge: потолок sent+queued на армию |
| `REVENGE_CUSTOM_MAX = 10` | 198 | revenge: потолок значения опции |
| `RevengeLimitForPreset` | 200–210 | revenge: **делегирует** `resolve.Boost()`; fallback — clamp сырого значения опции без пресета |
| `RevengeThread` | 211–215 | revenge: фабрика потока `AggressiveMoveToLocation(target)` |
| `RevengeQueued` / `RevengeSent` | 217–220 / 222–225 | revenge: армийные счётчики поверх очереди |
| `EnqueueRevenge` | 228–244 | **переход**: лимит → `limit` задач `kind='revenge'` в `state.jobs`, cap-проверка |
| `State` | 246–257 | общее: `ScenarioInfo.CoopAttackPressureState["army:name"] = {jobs, armed, lossSerial, batchSerial}` |
| `Contains` / `MasterKind` | 259–282 | pressure: классификация мастеров по имени (строковый матчинг); `generated_naval` — по маркеру |
| `BaseCountValue` / `IsTarget` / `BaseCount` | 284–308 | pressure: стоковый счётчик `OSPlatoonCounter`, дефолт = Difficulty (land_assault +2) |
| `NavalChildBuildAllowed` | 310–317 | pressure: ставит маркер `CoopAttackPressureNavalMasters[name]=true`, делегирует в `ChildBuildAllowed(...,1)` |
| `PendingChildren` | 319–347 | pressure: считает BUILDING-хэндлы PBM по мастерам |
| `ChildBuildAllowed` | 349–377 | pressure: квота детей = `base * batches` при armed/jobs>0 (обслуживает и revenge-очередь) |
| `PrepareBatch` | 379–468 | **стык**: при armed отрезает одну пачку размера `base`; revenge-job → шаффл+тир-преференс, иначе стоковый порядок; собирает `token` |
| `BatchFormed` | 470–503 | **стык**: revenge → снять job, `Queued--`, `Sent++`; stock → только лог |
| `CreditFullLoss` | 505–517 | **переход**: `armed=true` → только `EnqueueRevenge` |
| `Observe` | 518–581 | общее: сэмплинг когорты раз в тик; полная потеря → `CreditFullLoss` и return |
| `ObserveSafe` | 583–586 | общее: обёртка, снимает `active[key]` |
| `Start` | 588–608 | **регистрация**: см. §2 |
| `SupportedMasterKind` | 609–611 | экспорт `MasterKind` наружу |

Значения `kind` в модуле (grep): только `'revenge'` (239, 428, 475, 479) и `'stock'` (484, token без job). `kind='normal'` в коде **нет** — normal-партии убраны дополнением спеки 2026-12-30.

### 1.4 `Campaign_AI_Overhaul/hook/lua/AI/AttackManager.lua` — единственная точка входа в игру

| Строки | Что |
|---|---|
| 43, 48 | `local CoopPressure` + импорт модуля при загрузке хука (exit при отсутствии только для `CoopDiag`, строка 50) |
| 360–369 | В стоковом цикле диспетчеризации, перед `CombinePlatoons`: `BaseCount` + `PrepareBatch(brain, PlatoonName, combineList, baseCount)`; при `handled` — `combineList = selected`, `pressureBatchToken = token` |
| 382–384 | После успешного `CombinePlatoons`: `CoopPressure.BatchFormed(brain, pressureBatchToken, tempPlatoon)` |
| 456–458 | После `SetPlatoonData`/`PlatoonName`: **`CoopPressure.Start(self.brain, tempPlatoon, v.PlatoonName)`** — регистрация наблюдателя на каждый задиспатченный мастер-отряд |
| 468–470 | Если `pressureBatchToken.kind == 'revenge'` и есть target: `AttackFormation` + `ForkAIThread(CoopPressure.RevengeThread(target))` — **вместо** стокового `v.AIThread` (471–472) |

### 1.5 EditorFunctions-хуки (5 файлов) + GenerateNaval — регистрация квоты

`AirAttacks_EditorFunctions.lua:50,71`; `BasicLandAttack_EditorFunctions.lua:50,71`; `LandAssault_EditorFunctions.lua:51,68`; `NavalAttacks_EditorFunctions.lua:49,70`; `lightairattack_EditorFunctions.lua:50,69` — каждый импортирует `CoopAttackPressure` и его стоковая child-build функция делегирует в `CoopPressure.ChildBuildAllowed(aiBrain, master, counter, base)`.
`GenerateNaval.lua:49,57-58` — делегирует в `CoopPressure.NavalChildBuildAllowed(aiBrain, master, fleetCounter)` (маркер `generated_naval`).

### 1.6 `Campaign_AI_Overhaul/lua/CoopDeterministicSquads.lua:668-673`

`VariantSelected()` гейтит выбор детерминированного варианта через `pressure.PressureEnabledFor(brain)`: выключенный scope pressure → детерминированные отряды не выбираются. Побочная связка scope-опции за пределы самой механики.

### 1.7 `Campaign_AI_Overhaul/lua/CoopRevengePolicy.lua` (229 строк) — мёртвый прототип в shipped-папке

Заголовок строки 1–2: *«prototype, NOT shipped, NOT wired into the game»* — при этом файл лежит в `lua/` мода и пакуется в zip. Потребителей в shipped-коде нет (grep пуст). Функции: `RevengeLimit` (8, своя `PRESET_LIMIT = {Easy=0, Medium=1, Hard=2, Ultrahard=3}` — **третья копия** пресетных чисел), `RevengeEligible` (18), `RecordComposition` (28), `RevengeOrder` (40), `CompositionCheck` (57), `RevengeMix` (81), `RevengeGlobalAllowed` (160), `RevengePlan` (164), `PickTarget` (208). Тестируется только тестом `test_revenge_policy.py` (харнесс грузит именно этот файл). Семантика прототипа (record-based: fullyDestroyed/combatDeath/spawned<limit) в живую механику **не перенесена** — живой `Observe` работает по сэмплингу юнитов, не по записям.

### 1.8 `Campaign_AI_Overhaul/lua/CoopRevengeBuilder.lua` (47 строк) — мёртвый генератор

Заголовок строки 1: *«generator only, NOT registered in any AI brain yet»*. `RevengeTemplate` (18) и `RevengeBuilder` (29) строят стоковые `PlatoonTemplate`/`PlatoonFormBuilder` из плана прототипа. Потребителей нет (grep пуст), в игру не подключён: живые revenge-пачки формируются стоковым путём через `PrepareBatch` из готовых детей PBM, а не по blueprint-миксу.

### 1.9 Тесты (карта)

| Тест | Что пинит |
|---|---|
| `test_revenge_dispatch.py` | Живой путь: `RevengeLimitForPreset` (пресеты + Custom clamp), `EnqueueRevenge` (jobs/cap), `PrepareBatch` (тир/шаффл/`Random()`), `BatchFormed` (счётчики). Харнесс грузит настоящий `CAIOResolve` через import-stub |
| `test_options_archive.py` (ResolveTests) | `PRESETS`-матрица, `Apply()` оверрайды (включая оба поля механики), `Boost()` |
| `test_revenge_policy.py` | Только мёртвый прототип `CoopRevengePolicy.lua` |

## 2. Где начинается «регистрация» отрядов

Регистрация двухслойная, обе точки — в хуках AttackManager/EditorFunctions, стартуют при диспетчеризации мастер-отряда стоковым циклом:

**Слой A — наблюдатель когорты** (кто будет замечен при гибели):
`AttackManager.lua:457` → `CoopAttackPressure.Start(brain, tempPlatoon, v.PlatoonName)` (588–608):
1. `IsTarget(name)` — `MasterKind(name)` не nil (263–282: строковый матчинг по имени мастера; Defense/ReactiveAI/CategoryHunter/HeavyLandAttack/NavalFleet/BomberEscort исключены; BasicLandAttack/AirAttacks+_AirAttack/LightAirAttack/NavalAttacks → `single`; LandAssault → `land_assault`; маркер в `CoopAttackPressureNavalMasters` → `generated_naval`).
2. `EnabledFor(brain)` — scope-гейт опции 1.
3. `PlatoonData.LocationType` строкой + `BaseCount(name)` ненулевой + `BaseActive` — иначе `observer_skipped`.
4. `State(brain, name)` создаёт/берёт `ScenarioInfo.CoopAttackPressureState["<army>:<name>"]`; дедуп по модуль-локальному `active[key]`.
5. `ForkThread(ObserveSafe, ...)` — поток стартует немедленно на **инстансе** только что задиспатченного отряда.

`Observe` (518–581): первая выборка фиксирует состав когорты (`members[unit] = {dead, tier}`); дальше каждый тик — жив ли отряд, умерли ли все (именно умерли: `unit.Dead`), позиция последнего живого. Пополнение (`member_joined` при sample>1), уход живого юнита, нечитаемые состояния — немедленный выход с `cohort_unconfirmed` в лог. Полная подтверждённая потеря (`dead == count and sawAlive`) → `CreditFullLoss` и выход; наблюдатель снимается (`active[key]=nil` в `ObserveSafe`), следующий отряд того же мастера при диспетчеризации зарегистрируется заново.

**Слой B — квота производства детей** (сколько детей PBM строит под очередь):
EditorFunctions-хуки (1.5) → `ChildBuildAllowed` (349–377): не armed и нет jobs → стоковое поведение; иначе цель `base * batches` (+ pending BUILDING-хэндлы), где `batches = jobs>0 and jobs or 1`. `NavalChildBuildAllowed` (310–317) дополнительно метит сгенерированные морские мастера, иначе `MasterKind` их не узнаёт.

## 3. Где код переступает с pressure на revenge

Внутри одного модуля, в четырёх точках (все — `CoopAttackPressure.lua`):

1. **Взведение (armed)**: `CreditFullLoss:507` ставит `state.armed = true` **навсегда** после первой подтверждённой потери. С этого момента `PrepareBatch` при любом диспетче мастера возвращает `handled=true` (379–390), даже без единой задачи в очереди — стоковые пачки дальше идут через revenge-обвязку как `kind='stock'`.
2. **Постановка задач**: `CreditFullLoss:510` → `EnqueueRevenge` (228–244). Только revenge: цикл по лимиту из опции 2 (`RevengeLimitForPreset` → `Boost`), каждая задача `{id='<lossSerial>:revenge<i>', kind='revenge', target=lastPos, tier}` в **ту же** `state.jobs`, что pressure-очередь; потолок — `CoopRevengeSent+CoopRevengeQueued >= 100` на армию.
3. **Выбор пачки**: `PrepareBatch:428` — revenge-job как голова очереди включает шаффл кандидатов и тир-преференс (целиком отряды детей, без сплита юнитов); без job — стоковый порядок. Токен копирует поля job: `{key, serial, kind=job.kind or 'stock', jobId, target, tier, selectedUnits}`.
4. **Завершение**: `BatchFormed:475-483` — revenge: снять голову очереди, `Queued--`, `Sent++` (вложенная двойная проверка `kind=='revenge'` на 475 и 479 — след правок); stock: только лог, **очередь не трогается**. Затем хук AttackManager (468–470): revenge-токен → `AttackFormation` + `RevengeThread` (атакмuv в точку гибели) **вместо** стокового AIThread.

Плюс сервисная точка: `ChildBuildAllowed:365-371` — pressure-квота `base*batches` обслуживает revenge-очередь (jobs>0 → производство детей масштабируется под число revenge-задач).

## 4. Карта переменных

| Переменная | Живёт в | Пишет | Читает | Семантика / дубли |
|---|---|---|---|---|
| `Options.CoopAttackPressure` | `ScenarioInfo.Options` | лобби; `Apply()` пресет (CAIOResolve:103) | `PressureMode` (59–66) | scope 1..4; строгий whitelist без `tonumber` |
| `Options.CoopAttackPressureRevenge` | `ScenarioInfo.Options` | лобби; `Apply()` пресет (CAIOResolve:104) | `Boost()` (CAIOResolve:83–89); fallback в `RevengeLimitForPreset` | count 0..10, `tonumber`+clamp — единственная опция с двойной нормализацией между соседями по механике |
| `Options.CAIODifficulty` | `ScenarioInfo.Options` | лобби | `Apply()` (98) | селектор пресета; ранее читался и ридером revenge (до v71) |
| `ScenarioInfo.CAIODifficultyApplied` | ScenarioInfo | `Apply()` | `Apply()` | флаг идемпотентности |
| `ScenarioInfo.CoopAttackPressureState[army:name]` | ScenarioInfo | `State()` (246–257) | везде в модуле | **единый state обеих механик**: `jobs`, `armed`, `lossSerial`, `batchSerial`, `lastQuotaLog` |
| `state.jobs[]` | внутри state | `EnqueueRevenge` (238); снимает `BatchFormed` (478) | `PrepareBatch` [1], `ChildBuildAllowed` (getn) | очередь; в живой ветке только `kind='revenge'`; stock-задачи в очередь не кладутся никогда |
| `state.armed` | внутри state | `CreditFullLoss` (507) | `PrepareBatch`, `ChildBuildAllowed` | «навсегда взведён после первой потери»; второй сигнал рядом с `jobs>0` (в `ChildBuildAllowed` проверяются оба) |
| `ScenarioInfo.CoopRevengeQueued[army]` | ScenarioInfo | `EnqueueRevenge` +1 (240), `BatchFormed` −1 (480) | cap (235), `RevengeQueued()` | параллельный счётчик очереди — третье представление одних и тех же данных (после `state.jobs` по мастерам) |
| `ScenarioInfo.CoopRevengeSent[army]` | ScenarioInfo | `BatchFormed` +1 (481) | cap (235), `RevengeSent()` | счётчик отправленных; `Sent+Queued` = занятость капа |
| `active[key]` | модуль-локально (7) | `Start` (603), `ObserveSafe` (585) | `Start` дедуп | реестр живых наблюдателей; не в ScenarioInfo (в отличие от state) |
| `token` `{key,serial,kind,jobId,target,tier,selectedUnits}` | стек вызовов PrepareBatch→BatchFormed/AttackManager | `PrepareBatch` | `BatchFormed`, хук AttackManager:468 | **копия полей job** (kind/target/tier/jobId) + serial/state key; `BatchFormed` вынужден перепроверять job.id/kind против головы очереди (475–478) |
| `mode` | локально | `PressureMode` | `EnabledFor` | 1..4 после whitelist |
| `limit` | локально | `RevengeLimitForPreset`/`Boost` | `EnqueueRevenge` | 0..10 |
| `ScenarioInfo.CoopAttackPressureNavalMasters[name]` | ScenarioInfo | `NavalChildBuildAllowed` (314) | `MasterKind` (270) | маркер сгенерированных морских мастеров |
| `ScenarioInfo.OSPlatoonCounter[..._D<n>]` | сток | сток (счётчик OSB-отрядов) | `BaseCountValue` (284–292) | базовый размер пачки; не наша переменная, но наша зависимость |
| `members/count/sample/sawAlive/lastPos` | локально в `Observe` | `Observe` | `CreditFullLoss` (lastPos/tier) | снапшот когорты одного инстанса отряда |
| `CoopPressure` | локально в хуках | импорт (AttackManager:48, EditorFunctions×5, GenerateNaval:49) | точки 1.4/1.5 | алиас модуля в каждом хуке свой |

## 5. Реестр костылей (текущее состояние, после v71)

- **K1. Две опции — один механизм, разные читатели.** Scope читается строгим whitelist без `tonumber` (PressureMode), count — `tonumber`+clamp (Boost). Строковое значение прошло бы в count и молча отключило гейт. (Чинится приведением PressureMode к `tonumber`.)
- **K2. `ResolveModule` без повторов и `Apply()` без `pcall`.** Кэш неудачи навсегда (`false`-sentinel, 48–57); `PressureMode` зовёт `resolve.Apply()` без защиты — в BaseManager тот же вызов в `pcall`. При провале резолва пресет-оверрайд scope не применится никогда в этой сессии.
- **K3. `armed` навсегда.** После первой потери PrepareBatch обрабатывает **все** пачки мастера (включая stock без задач) — pressure-обвязка становится постоянным диспетчером, а не экспериментом до первой потери.
- **K4. Двойной учёт интенции в квоте.** `ChildBuildAllowed`: цель `base * jobs` — при 3 revenge-задачах PBM строит втрое больше детей; но число пачек уже задано лимитом. Квота и лимит дублируют один рычаг с разных сторон.
- **K5. Три представления очереди.** `state.jobs` (по мастерам) + `CoopRevengeQueued[army]` + `CoopRevengeSent[army]`; инвариант держат ручные +1/−1 в двух местах (Enqueue/BatchFormed), cap считается по сумме счётчиков, а не по очереди.
- **K6. Token — копия job.** Kind/target/tier/jobId дублируются; `BatchFormed` защищается перепроверкой головы очереди (и двойной вложенной проверкой kind на 475/479).
- **K7. Классификация мастеров строковым матчингом** по имени (`MasterKind`) + рантайм-маркеры для морских. Переименование мастера в сценарии молча выводит его из механики.
- **K8. Мёртвые прототипы в shipped-папке.** `CoopRevengePolicy.lua` (своя третья копия пресет-чисел, record-семантика не перенесена) и `CoopRevengeBuilder.lua` (генератор шаблонов) лежат в `lua/` мода, пакуются в zip, потребителей ноль. Вводят в заблуждение при чтении кода.
- **K9. Имя `RevengeLimitForPreset` врёт после v71** — пресета внутри больше нет, функция делегирует `Boost()`. Имя обещало вторую таблицу и мешает поиску источника правды.
- **K10. Слепая диагностика по умолчанию.** Все события (`sampled_full_cohort_loss`, `batch_selected`…) идут через `Log()`, требующий `FullEnabled()` — при CAIO:LOG Compact/Disabled механика невидима в логе (только дефолтный лог-левел в OPTIONS1.0 был Compact).
- **K11. Шапка модуля врёт.** Комментарий 1–3 описывает только pressure-прототип («only splits a ready child list»); revenge-семантика описана отдельным блоком на 181–189. Читатель с первой строки получает неверную модель.
- **K12. Жёсткая когорта.** `member_joined` на sample>1 убивает наблюдение навсегда для этого инстанса; пополнение отряда (стоковая механика) делает потерю неотслеживаемой до следующего диспетча.

## 6. Унифицированный вид (предложение, документально)

Канонический путь обеих опций — один, как у остальных пресет-полей:

```
LobbyOptions (scope=CoopAttackPressure, count=CoopAttackPressureRevenge)
  → GameOptions → ScenarioInfo.Options
  → CAIOResolve.Apply()            (пресет перезаписывает ОБА поля — уже так после v71)
  → ScopeReader:  tonumber + whitelist {1,2,3,4}        (PressureMode, привести к tonumber как Boost)
  → CountReader:  tonumber + clamp 0..10                (Boost — единственный; RevengeLimitForPreset переименовать в RevengeCount-обёртку или удалить, звать Boost напрямую из EnqueueRevenge)
  → EnabledFor(scope) ∧ Observe → CreditFullLoss → EnqueueRevenge(count) → jobs[kind='revenge']
```

Предлагаемые переименования и слияния (без изменения поведения):

| Сейчас | Предлагается | Зачем |
|---|---|---|
| `PressureMode` + `EnabledFor` + `PressureEnabledFor` | `ScopeMode` + `EnabledFor` (один ридер scope с `tonumber`) | K1: единая нормализация с count-ридером |
| `RevengeLimitForPreset` | `RevengeCount()` → делегирует `Boost()` | K9: имя перестаёт врать |
| `ScenarioInfo.CoopAttackPressureState` | `ScenarioInfo.CoopRevengeState[army:name]`, поля `{queue, armed, lossSerial, batchSerial, lastQuotaLog}` | одно имя механики; `jobs` → `queue` (явно очередь задач) |
| `token {kind,target,tier,jobId}` | пробрасывать сам job + `serial` (токен = job, не копия) | K6: BatchFormed читает kind/target из job, сверка по serial+jobId сохраняется |
| `CoopRevengeQueued` + `CoopRevengeSent` (две таблицы) | один блок `CoopRevengeTotals[army] = {sent, queued}` рядом с state; `queued` выводить как инвариант только в Enqueue/BatchFormed | K5: одно место правки счётчиков |
| `Start` | `WatchMaster` (точка регистрации одна — AttackManager:457) | читаемость §2 |
| `CoopRevengePolicy.lua`, `CoopRevengeBuilder.lua` в `lua/` | вынести в `coop-ai-audit/prototypes/` (вне shipped zip) | K8: мёртвый код не пакуется и не путает |
| Шапка модуля (1–3) | переписатьrevenge-первой моделью из блока 181–189 | K11 |

Целевая цепочка регистрации одной строкой (после унификации читается так же):
`AttackManager dispatch → WatchMaster(brain, platoon, name) → State[army:name] → ForkThread(Observe) → полная потеря → EnqueueRevenge(Boost()) → PrepareBatch(queue head) → CombinePlatoons → BatchFormed → RevengeThread(AggressiveMove)`.

## 7. Что костылём не является (работает по отдельности)

- `SimRandomInt` на движковом `Random()` — корректная синхронность; шаффл только для revenge, stock идёт порядком.
- Тир-преференс целиком отрядами (без сплита юнитов) + majority-tier разрушенного отряда — осмысленная семантика, задокументирована на 181–189 и 420–427.
- Глобальный cap 100/армия, `lastPos` как цель (не точка формирования), `child_quota` лог раз в 30с — норм.
- Fail-safe `State()` (пересоздание `jobs` при битой таблице) и `pcall`-чтения юнитов в Observe/PrepareBatch — по делу.

---

*Документ сформирован по дереву v71. Изменений кода не содержит; унификация §6 — предложение к отдельному решению владельца.*
