# Разведка: заказ инженеров, главная фабрика и производственная поддержка

## Короткий вывод

**Пользовательская поправка подтверждена исходниками:** схема «одна главная фабрика + остальные поддерживают её» — штатная архитектура campaign PBM, а не доказательство, что мод забыл раздать независимые заказы другим заводам. Вводить отдельного планировщика по заводам оснований нет.

В то же время наша **bonus-ветка искусственно сужена до одного инженера на заказ и одного ожидающего результата на базу/tech-tier**. Обычная ветка инженеров уже предлагает пакеты 1…5 с последующим индивидуальным распределением. Поэтому использовать небольшой штатный пакет — обоснованное направление, но это изменение трёх связанных частей: **размер заказа, резервирование количества, приём нескольких готовых инженеров**. Просто увеличить число в шаблоне нельзя.

Native механизм распределения очереди между поддерживающими заводами из доступных Lua-исходников не восстановлен. Увеличение пакета не объявляется доказанным способом загрузить N заводов одновременно: для этого нужен игровой замер. Производство и игровой ZIP в этой разведке **не менялись**.

## 1. Что именно исследовано

1. Текущие исходники мода и сохранённый ZIP **OBJECTIVETRACKING1.1 v30**, 178 925 B, SHA-256 `667696322d474ae017a5cfb2579acc30198b447841d86d97fb1a85c01e78222e`.
2. Pinned FAF `f643861f1a37c4f7d72d66582d7cd495c442a515`: BaseManager, campaign-ai, объявления native API CAiBrain/CAiPersonality, FactoryUnit. Это сравнительный источник, не доказательство идентичности всей установленной цепочки модов.
3. Пользовательский `game_28247042.log`: SHA-256 `31f751b2d3e11b54bca2abd6c961efc6ae7ad06c452f87862c97f8ad04bbea86`. Приватный полный лог не публикуется.
4. Изолированные вызовы реальных Lua-функций на stubs. Native `BuildPlatoon`, фактическое распределение производства, очереди движка и native `FormPlatoon` **не подменялись выдуманной реализацией**.

Все три непосредственно исследованных файла мода — `hook/lua/aibrains/campaign-ai.lua`, `hook/lua/AI/OpAI/BaseManager.lua`, `lua/CoopBonusFactoryEngineers.lua` — **побайтово совпадают с локальным v30 ZIP**. Это отдельно проверено тестом; file/method SHA сохранены в [source parity](evidence/engineer-production-source-parity.json). Совпадение этих файлов не означает совпадения всех прочих исходников ветки с архивной базой 5657294.

## 2. Цепочка исполнения

```text
BaseManager.LoadDefaultBaseEngineers
  ├─ обычный штат: шаблоны размера 1…5 → обычные counters
  └─ bonus helpers: шаблон 1 → отдельный pending[tech]
       ↓
PBMSetPrimaryFactories (унаследованный FAF, когда вызывается PBM)
  → primary на базу/тип + factory-assist остальных
       ↓
PlatoonBuildManagerThread
  → проверка primary и guards
  → выбор builder по priority / conditions / handle
  → CanBuildPlatoon(template, {primary}) [native]
  → PBMBuildNumFactories(template, ..., factories) [Lua]
  → BuildPlatoon(preparedTemplate, factories, personalitySize) [native]
  → BUILDING handle + timeout + build callback
       ↓
следующие PBM проходы: PBMFormPlatoons
  → ожидание пустых очередей primary/guards в construction-ветке
  → CanFormPlatoon / FormPlatoon из ArmyPool [native]
       ↓
CoopBonusFactoryEngineerPlatoon → AdoptPlatoon
  → отдельный single-engineer assistant platoon
  → выбор получателя и IssueGuard
```

Здесь **производитель инженера** и **получатель его помощи** — разные роли. Получатель из `CandidateFactory` не обязан совпадать с primary, который получил производственный заказ.

## 3. Главный завод и поддержка — что доказано

### Выбор и привязка

В [FAF campaign-ai](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/aibrains/campaign-ai.lua#L559-L616):

- `PBMSetPrimaryFactories` группирует доступные фабрики по location и Air/Land/Sea/Gate;
- `PBMUpdatePrimaryFactory` выбирает/заменяет primary, в частности при смерти/upgrade/появлении старшего tech;
- `PBMGetPrimaryFactory` предпочитает высший доступный tech;
- `PBMAssistGivenFactory` выдаёт остальным подходящим свободным фабрикам factory-assist на primary.

В моде `PBMAssistGivenFactory` сохраняет этот принцип; меняется форма вызова assist API. В build loop мод вызывает `PBMSetPrimaryFactories` при `BrainType == 'AI'`. Сценарии и сторонние hooks могут управлять группировкой иначе; это не утверждение «каждая миссия всегда использует ровно такую конфигурацию».

### Передача заказа

[Мод, campaign-ai:474–542](../Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua#L474-L542) передаёт в `CanBuildPlatoon` список `{primary}`, а затем возвращённый список — в `BuildPlatoon`.

Native declaration [CAiBrain:60–66](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/engine/Sim/CAiBrain.lua#L60-L66) прямо поясняет, что обычно передаётся одна primary, остальные assist. Это подтверждает организацию, но сам алгоритм native distribution там отсутствует: функции в engine API — объявления с пустыми телами, не реализация.

**Исправление прежнего предположения:** один explicit producer в Lua и одиночный заказ не доказывают неучастие поддержки. Нельзя обещать улучшение, просто раздав всем заводам независимые приказы поверх существующего factory-assist.

## 4. Размер шаблона и размер заказа — не одно и то же, что число заводов

[FAF CreateEngineerPlatoonTemplate](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/AI/OpAI/BaseManager.lua#L2052-L2079) создаёт:

```lua
{ 'EngineerThing', 'NoPlan', { engineerBP, 1, size, 'Support', 'None' } }
```

`size` по умолчанию 5, при переданном `j` — j. Это структура `{bp, min, max, squad, formation}`, а не поле «задействовать j заводов».

В нашем `CreateSingleBonusEngineerTemplate` ([BaseManager:18–37](../Campaign_AI_Overhaul/hook/lua/AI/OpAI/BaseManager.lua#L18-L37)) копируется стандартный шаблон и устанавливается max=1. Итого **min=1, max=1**, стандартный шаблон не мутируется.

`PBMBuildNumFactories` ([campaign-ai:733–824](../Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua#L733-L824)):

| Вход | Что Lua передаёт дальше |
|---|---|
| `min=1,max=1` | Остаётся 1 независимо от количества заводов-support |
| `min=1,max=4` | Остаётся 4; Lua не увеличивает и не урезает это до числа заводов |
| Отрицательный min, например `-1` | Другой режим: max пересчитывается по primary и поддерживающим FACTORY соответствующего/старшего tech |

**Инженеры, охраняющие фабрику, не являются дополнительными заводами** в этом расчёте. Тест отделяет FACTORY от ENGINEER guards и проверяет смесь tech.

Следовательно, гипотеза «одиночный инженерный шаблон сам развернётся в по одному на каждый support-завод» для нашей Lua-ветки **опровергнута**. Обратная гипотеза «одиночный шаблон гарантированно лишает поддержки native производство» **не доказана**.

`BuildPlatoon` также получает `personality:GetPlatoonSize()` третьим аргументом; по native declaration это параметр count. Его фактическое влияние нельзя универсально приравнять к единице без runtime-данных. В исследованном игровом логе все 158 bonus-order templates — **1/1**, все 155 bonus-formed groups — **units=1**. Пакеты в этой игре не скрывались под одиночным шаблоном.

## 5. Обычные инженеры уже имеют организацию пакетами

В текущем `LoadDefaultBaseEngineers` ([BaseManager:770–800](../Campaign_AI_Overhaul/hook/lua/AI/OpAI/BaseManager.lua#L770-L800)) есть варианты j=1…5 для каждого tech и производственного типа. `FactoryCountAndNeed` выбирает допустимый вариант с учётом factory counts и остатка обычной engineer quota. Это не просто безусловная очередь из пяти.

Обычный путь:

1. `BaseManagerEngineersStarted` увеличивает `EngineersBuilding` на `NumBuilding`.
2. Production-builder использует DisbandAI, возвращая состав в общий pool.
3. Form-only `EngineersWork` получает подходящих инженеров, а `BaseManagerEngineerPlatoonSplit` создаёт индивидуальные инженерные platoons, добавляет их в штат и уменьшает building count при принятии.

Это поддерживает идею пользователя: **производственный пакет не обязан оставаться рабочей бригадой**. После него инженеры могут работать по одному.

Но бонусных нельзя просто отправить в обычный splitter: он меняет `CurrentEngineerCount`, штатные death callbacks и связанные counters. Наша поддержка намеренно хранится отдельно. Нужен аналогичный разбор пакета в собственной bonus-ветке, сохраняющий границы учёта.

## 6. Где именно bonus-ветка ограничивает пакет

| Участок | Текущее поведение | Последствие для изменения |
|---|---|---|
| `CreateSingleBonusEngineerTemplate` | min/max 1/1 | Пакеты не запрашиваются |
| `InstanceCount=1` | Один handle конкретного builder | Это не число инженеров в пакете |
| `pending[techLevel]` | Один reservation на **базу/tier**, общий для Air/Land/Sea | Не независимые reservations по заводам или production stream |
| `BuildStarted` | Хранит получателя и время, резервирует одну единицу | Не умеет учитывать N ожидающих инженеров |
| `AdoptPlatoon` | Требует `table.getn(units)==1` | Пакет из двух распускается без bonus adoption |
| `AssistantThread` | Один инженер, один получатель, отдельное переназначение | Полезное индивидуальное поведение можно сохранить |

В тесте текущая одиночная доставка принимается, назначается на получателя и **не меняет обычный штат**. Доставка из двух инженеров проходит в ветку DisbandPlatoon, очищает pending, не регистрирует ни одного bonus helper. Это доказанное ограничение кода, **не утверждение, что такие пакеты уже терялись в игре**: в логе группы одиночные.

### Ещё одна найденная граница reservation

[CoopBonusFactoryEngineers:79–86](../Campaign_AI_Overhaul/lua/CoopBonusFactoryEngineers.lua#L79-L86) очищает pending после 30 секунд, если `pending.factory` не строит инженера нужного tech. Но `pending.factory` — **получатель поддержки**, а не подтверждённый производитель. Более того, `BuildStarted` вызывается PBM **после выдачи заказа**, а не по native событию фактического начала изготовления.

Изолированный контрпример: получатель idle, другой завод действительно строит инженера; после 31 секунды pending очищается. Это риск преждевременного снятия reservation, особенно важный для пакетов. В игровом trace нет producer IDs и reservation markers — фактическое проявление этой ошибки там не установлено.

Возвращаемое false из build callback также не отменяет уже выданный BuildPlatoon: scheduler вызывает callback после заказа и не использует его return как veto. Для будущего пакета резервирование должно согласовываться с реально выдаваемым количеством/handle, а не надеяться на поздний отказ callback.

## 7. Формирование, ожидание и pool

`PBMFormPlatoons` проверяет primary и guards: для construction-ветки BUILDING handle должен дождаться нулевых build orders; guard с `IsUnitState('Building')` тоже блокирует формирование. **Даже если primary queue уже пустая**, занятая поддержка может задержать переход к формированию.

После этого из ArmyPool запрашивается `CanFormPlatoon` по template и location/radius. Для `min=1,max=N` Lua не требует обязательно N: он передаёт native запрос с минимумом 1. В тесте проверены именно входные параметры, а не выдуманный результат native formation. Следовательно, будущий batch adopter должен выдерживать частичный состав, смерть/отмену, лишние units в pool и конкуренцию обычного `EngineersWork`. Нельзя обещать «каждый только что готовый инженер немедленно уйдёт», пока сам production-пакет ещё ждёт формирования.

PBM loop по умолчанию делает WaitSeconds(10), а formation выполняет до следующего build pass. После каждого singleton повторяются order/handle/wait/form/adopt. В пользовательском trace, например:

- order t=324.5 (8225) → formed t=344.6 (8726) → следующий order t=344.7 (8751);
- следующий formed t=364.8 (8888) → следующий order t=364.9 (8910).

Это задержка между диагностическими этапами, **не чистое время изготовления** и не измерение простоя каждого support-завода. Небольшой пакет потенциально сокращает число таких организационных циклов. Насколько это даст выигрыш реальному production — предстоит измерить.

`BuildTimeOut=60` и native очереди — не одна вещь: inherited timeout снимает BUILDING handle через заданное время, а не доказывает отмену всех очередей. Нельзя автоматически масштабировать размер пакета, сохраняя предположение, что вся его жизнь гарантированно помещается в один singleton timeout.

## 8. Что уже проверено вне игры

**15/15 новых recon probes PASS**:

- pinned snippets/SHA и source/archive parity;
- стандартные размеры, реальные current builders j=1…5 и bonus=1;
- фиксированный размер против отрицательного factory-scaled режима;
- factory-assist и выбор primary;
- занятая поддержка блокирует formation при пустой primary;
- min/max пакетного запроса на границе native formation;
- одиночный adopter работает, multi-unit delivery не поддерживается;
- pending общий на базу/tier;
- source-level контрпример recipient/producer при истечении pending.

Первый запуск одной новой пробы выявил недостаточную модель категорий в самом harness (TECH без FACTORY). Stub исправлен, чтобы различать ENGINEER guard и FACTORY guard; production-код не менялся. Итоговый вывод всех 15 проверок сохранён.

Дополнительно заново: **31/31** existing logical-objective stub tests и **4/4** проверки записанного Meltdown trace. Это три отдельных набора, не заявление о повторном прогоне всего исторического suite.

```sh
.cache/audit-venv/bin/python -m unittest discover -s campaign-ai-overhaul-audit/tests -p test_engineer_production_recon.py -v
.cache/audit-venv/bin/python -m unittest discover -s campaign-ai-overhaul-audit/tests -p test_logical_objective_tracking.py -v
python -m unittest discover -s campaign-ai-overhaul-audit/tests -p test_meltdown_game_28247042.py -v
```

Новые tests и fixture работают offline после установки Python+lupa. Fixture с provenance/SHA: `tests/fixtures/faf-engineer-production.json`. [Полный вывод](evidence/engineer-production-recon-tests.txt). Native scheduling, физическое распределение очереди, экономика, save/load и сетевой sim этими проверками **не воспроизводятся**.

## 9. Обоснованный следующий эксперимент — не новый per-factory scheduler

### Кодовый кандидат

Сохранить primary/support и существующий PBM. В bonus-ветке добавить **небольшой ограниченный производственный пакет**, по архитектуре сходный с обычным j=1…5, но с отдельным учётом:

1. Рассчитать допустимый N по оставшимся местам поддержки и уже ожидающим единицам, с небольшим верхним пределом. Не заказывать сразу весь дефицит базы и не считать buildpower числом заводов.
2. Зафиксировать **количество** reservations и получателей/непринятый остаток; не путать producer с recipient. Учитывать отмену, timeout, смену tier/фазы и гибель.
3. Принимать до N подходящих инженеров из сформированной группы и каждому создавать прежнее индивидуальное назначение. Корректно закрывать неиспользованный остаток; не смешивать со штатными counters.
4. Отдельно ограничить вытеснение боевой очереди. Пакет — один PBM-заказ, но может занять существенно больше production time; механическое «один пакет инженеров / один боевой пакет» не гарантирует справедливую долю времени.

Это рекомендация по результатам разведки, **не реализованный патч** и не обещание конкретного ускорения.

### Короткий игровой тест, который закрывает оставшуюся неопределённость

На одной базе сравнить singleton и небольшой пакет, например до трёх, **не меняя topology factory-assist**. Случаи: одна фабрика; primary с двумя совместимыми support; mixed tech; потеря support/отмена; одна оставшаяся helper vacancy. Дополнительно случай, где сценарий не использует support-связку.

Нужна bounded диагностика:

- перед BuildPlatoon: base/type, order serial, полный prepared template min/max, personality count, primary ID и возвращённые CanBuildPlatoon IDs;
- factory guards: ID, category/tech, guarded ID, queue length и Building/Upgrading;
- OnStartBuild/OnStopBeingBuilt: **кто реально произвёл** каждого инженера и когда;
- formation/adoption: состав группы, pending before/after, индивидуальные получатели;
- параллельно: боевые заказы и задержка их выдачи.

Так можно отличить три разных результата: действительно задействовались support-заводы; сократилось только число PBM пауз; выигрыш отсутствует, а пакет лишь удлинил блокировку боевой очереди. Пока такой тест не проведён, объявлять конкретный вариант гарантированным решением нельзя.

## 10. Что сохранено без изменений

Gameplay Lua, AttackManager dispatch, размеры групп, опции, mod version и ZIP не изменены. Успешная замена зданий в Meltdown M1 остаётся отдельным baseline. Эта разведка не касается переписывания pathfinding и не утверждает, что каждая миссия использует одинаковую производственную topology.
