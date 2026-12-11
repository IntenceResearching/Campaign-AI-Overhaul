# Разведка существующего распределения инженеров

2026-12-09. Задача: найти готовую структуру прежде, чем проектировать новый диспетчер.
**Gameplay-код и архивы этим проходом не менялись.**

## База сравнения

Не develop: прочитаны исходники **FAF 3841, commit `f643861f1a37c4f7d72d66582d7cd495c442a515`** из пользовательского лога, co-op v66.
Публичные файлы:

- [BaseManager.lua](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/AI/OpAI/BaseManager.lua)
- [BaseManagerPlatoonThreads.lua](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/AI/OpAI/BaseManagerPlatoonThreads.lua)
- [BaseManagerBuildConditions.lua](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/editor/BaseManagerBuildConditions.lua)

Сравнены с `Coop_AI_Mod/hook/lua/AI/OpAI/{BaseManager,BaseManagerPlatoonThreads}.lua` и editor/BaseManagerBuildConditions.lua текущей ветки. Рассматривается campaign BaseManager, не skirmish AI/Sorian/сторонние AI-моды. Миссионные настройки конкретной карты целиком здесь не инвентаризированы.

## Главный результат: каркас уже есть

Это **не единый глобальный scheduler**, а BaseManager registry/counters + цикл приоритетов у каждого single-engineer platoon + вложенные рабочие потоки.

| Существующий механизм | Что делает | Важное ограничение |
|---|---|---|
| BaseManagerSingleEngineerPlatoon | Выбирает следующую работу | Вложенный рабочий вызов должен вернуть управление; нет универсального прерывания работ |
| ConstructionEngineers | Реестр инженеров, начавших обычные стройки | Это не список всех idle/assist инженеров |
| SetMaximumConstructionEngineers | Лимит одновременных инициаторов строительства | Не штат инженеров, не cap и не предел помощников на стройку |
| SetConstructionAlwaysAssist / ConstructionNeedsAssister | Разрешает предпочитать помощь строителям | По умолчанию false; predicate не учитывает насыщение, потребность в build power или экономику |
| BaseManagerAssistThread | Выбирает ведущего строителя, затем другой объект помощи | Есть балансировка по guards, но нет сформированных групп с размером/владельцем задачи |
| PermanentFactoryAssist | Закрепляет инженера за factory-assist | Долгоживущий поток, не возвращает его в общий выбор только из-за новой стройки |
| SetPermanentAssistCount / NeedPermanentFactoryAssist | Квота постоянных помощников | Квота входит в общий engineer count, не дополнительный штат поверх cap |
| BaseManagerEngineerThread | Строит/восстанавливает именованные объекты шаблона базы | Не произвольный экономический planner; зависит от LevelNames/priority/BuildTable |
| UnfinishedBuildingsCheck / BuildUnfinishedStructures | Возвращается к недостроенному | Отдельная ветка, а не единая очередь со всеми проектами |
| ConditionalBuildManager / conditional functions | Управление специальными заказами, например эксперименталами | В mod v21 используется старый ConditionalBuildData; нельзя без адаптации смешивать реализации |

## Реальный порядок решений

В FAF 3841 `BaseManagerPlatoonThreads.lua:1188–1250`:

1. Разрешено ли функционирование engineers базы?
2. Expansion (кроме command units).
3. Помощь/запуск conditional build (с ограничением категории canPermanentAssist).
4. Обычная стройка, если есть работа и свободен слот ConstructionEngineers.
5. Permanent factory assist, если предусмотрена квота.
6. Завершение недостроенного.
7. Generic assist.
8. Patrol.

Проверка раз в 75 ticks между возвратами из рабочих вызовов. Это не означает, что каждую работу можно прервать каждые 7.5 секунд.

Мод v21 переопределяет цикл: ordinary engineer выполняет похожую цепочку, но без ряда категорийных ограничений и с паузой 100 ticks; SACU имеет отдельную сокращённую цепочку (enhancements → base construction → unfinished → assist → patrol). Данные conditional builds отличаются от текущей базы.
Мод уже повышает MaximumConstructionEngineers с Difficulty до **Difficulty×2** (`BaseManager.lua:90`). Поэтому ещё одно увеличение без проверки может лишь отнять инженеров у assistance.

## Как уже работает помощь строительству

FAF BaseManager `955–1019`: регистрация/удаление construction engineer, лимит, ConstructionAssistBool. Дефолты `527–538`: ConstructionAssistBool=false, PermanentAssistCount=0, MaximumConstructionEngineers=Difficulty. Мод вызывает Create исходного BaseManager и не переопределяет эти assist методы/флаг в просмотренном hook; миссия может изменить настройки позже.

AssistThread (FAF `1069–1180`, mod около `800–903`):

- При ConstructionNeedsAssister выбирает ведущего из ConstructionEngineers с наименьшим числом guards.
- Учитывает разброс числа guards (high > low+1), но все guards не обязательно инженеры и это не сумма build rate.
- Если подходящий construction leader не выбран, перебирает категории строящихся объектов и ищет construction unit в радиусе.
- Выдаёт **IssueGuard на строящего инженера** — именно предложенная пользователем базовая схема уже есть.
- Для фабрик есть отдельная помощь цепочкам factory guards / AIEngineersAssistFactories.
- Generic помощь ограничена по длительности вызова (default 150 ticks); у мода шаг 50 ticks, у FAF 30. Это позволяет затем вернуться в основной цикл, но не гарантирует смены текущей guard-команды.

То есть модель «несколько ведущих строителей и распределённые помощники» частично уже реализована. Отсутствуют явные квоты на проект, резервирование помощников, учёт полезной мощности/пути и полноценный жизненный цикл строительной группы.

## Почему помощник фабрики может не переключаться

**Подтверждено структурой кода, не отдельным игровым A/B.** В обеих реализациях выбор новой assist-цели ограждён условием:

```lua
not guardedUnit or (
    not guardedUnit:IsUnitState('Building')
    and not bManager:ConstructionNeedsAssister()
    and not bManager:IsConstructionUnit(guardedUnit)
)
```

Если инженер guard-ит работающую фабрику, `not IsUnitState('Building')` = false, весь второй путь false. До внутренней ветки «переназначить с фабрики на construction leader» выполнение не доходит. Даже если ConstructionNeedsAssister=true, это само по себе не открывает внешний gate.
Если guard-цель уже есть, true у ConstructionNeedsAssister тоже блокирует второй путь. Это важный кандидат для узкого исправления условий переключения; **не следует просто переворачивать все and/or** без проверки сохранения действующих стройзадач.
Однако это не абсолютное закрепление: основной инженерный цикл раньше assist может назначить инженера непосредственным строителем, если есть свободный construction slot. Ограничение касается переназначения **как помощника**, когда выбран AssistThread.

PermanentFactoryAssist (FAF `1004–1050`, mod около `746–798`) ещё жёстче: while PlatoonExists, балансировка только между фабриками, WaitTicks(150), нет выхода при новой потребности стройки. Даже исчезновение фабрик не гарантирует возврата. Поведение соответствует «permanent», его изменение должно быть отдельной явной политикой с учётом PermanentAssisters/NumPermanentAssisting и cleanup callbacks.

## Что есть для конфигурации без нового scheduler

- SetMaximumConstructionEngineers(n): несколько параллельных ведущих, а не все на одной стройке.
- SetConstructionAlwaysAssist(true): включение приоритета помощи этим ведущим; сначала выяснить настройки каждой базы миссии, не включать глобально молча.
- SetEngineerCount / SetPermanentAssistCount: штат и его постоянная factory-assist часть; base SetEngineerCount принимает также difficulty tables/пары total+permanent.
- PlatoonData.Assist: BeingBuiltCategories, AssistRange, Time.
- StructurePriorities и приоритеты base groups: выбор/восстановление объектов самим строителем.

Для текущего Meltdown эти значения ещё не все логируются; существующая диагностика не доказывает, что ConstructionAlwaysAssist разрешён или сколько guards у лидеров.

## Рекомендация по реализации

**Не писать второй независимый dispatcher.** Расширять существующую цепочку:

1. Отдельно завершить безопасную замену инженеров/проверку реальных производственных возможностей — это не задача assist scheduler.
2. Добавить в наблюдение construction maximum/current, ConstructionAssistBool, permanent target/current, entity/цель guard, состояние лидера/стройки и причину отказа в переназначении. Исправить распознавание callable sim methods в diagnostic helper, прежде чем опираться на unavailable-поля.
3. Узко исправить gate переназначения *временного* factory assist на construction engineer. Нужны тесты: работающая фабрика, остановившаяся фабрика, помощь активному строителю, гибель лидера, исчезновение строительной задачи, переход фазы.
4. На базе уже существующих ConstructionEngineers добавить ограничение помощи на лидера/проект и аккуратное освобождение назначений. Не дублировать имена построек и callbacks: ведущий инициирует проект, помощники guard-ят его.
5. PermanentFactoryAssist оставить неизменным по умолчанию. Опциональный отзыв — с гарантированной квотой фабрикам и корректным уменьшением/возвратом permanent counters, не только IssueClearCommands.
6. Динамический дополнительный штат и cap-aware replacement — следующая отдельная итерация, после подтверждения полезной загрузки имеющегося штата.

### Границы проверки

Source-level разведка на точном FAF commit + текущем mod, без новой игровой сборки. Не доказана исправность выбранной настройки для всех миссий. Из прежнего игрового лога уже известно, что отсутствие Assist не обрывает наблюдаемый SACU-поток: прежнюю isolated-Lua гипотезу падения не использовать как обоснование переписывания диспетчера.
