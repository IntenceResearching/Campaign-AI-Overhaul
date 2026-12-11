# Игра 28242844: аварийное завершение потоков инженеров

Источник: предоставленный пользователем `game_28242844.log` (разбор нормализованных переводов строк; исходный лог не включён в репозиторий). Пользователь досрочно вышел. `Exit code: 0` в конце нельзя трактовать как падение всей игры; список исключений после него содержит повторные дампы ранее возникших ошибок.

## Условия

- `ScenarioFile=/maps/x1ca_coop_006.v0024/x1ca_coop_006_scenario.lua`, Difficulty 3. Идентичность публичному git-снимку миссии всё ещё не доказана.
- Список sim: `Coop AI Adjustments [ASSIST1.2 TEST]`, `Roguelike Mode`, `No Unit Cap`, `Low Commander Upgrades Costs`; UI-моды в список причин не включаем без свидетельств.
- Diagnostics и engineer trace отправлены как 2. `CoopAssistHandoffLimit` сначала отправлен 1, затем последняя видимая перед запуском запись 2 (Two guards). Это указание настройки, но отдельного runtime-подтверждения прочитанного значения нет. Нет событий `assist_handoff` в логе; их отсутствие само по себе не доказывает отсутствие всех действий assist. Ошибка ниже возникает до ветки permanent/generic assist и не доказывает, что виноват лимит 2.

## Ключевой факт: повторяющаяся ошибка в engineer thread

Начиная сразу после формирования PBM-отрядов Флетчера в t=1071.8, **57** предупреждений `Error running lua script` вида:

`BaseManagerPlatoonThreads.lua(2261): Attempt to set attribute 'Index' on nil` → `CanConditionalBuild` → функция на строке 2033/2062.

В загрузке зафиксирован hook `/mods/coop_ai_mod2/hook/lua/ai/opai/basemanagerplatoonthreads.lua`. В exact FAF f643861 файл имеет 1699 строк; 1699 + строка hook 562 = 2261, 1699 + hook 334 = 2033, 1699 + hook 363 = 2062, 1699 + hook 508 = 2207. Это сильное сопоставление concat-номеров стека с [hook](https://github.com/IntenceResearching/PrivateStuff/blob/1fc26b0/Coop_AI_Mod/hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua#L334-L364) и [присваиванием](https://github.com/IntenceResearching/PrivateStuff/blob/1fc26b0/Coop_AI_Mod/hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua#L558-L564). Унаследованный [FAF BaseManager.Create](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/AI/OpAI/BaseManager.lua#L589) создаёт `ConditionalBuildManager`, не `ConditionalBuildData`; [FAF CanConditionalBuild](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/AI/OpAI/BaseManagerPlatoonThreads.lua#L82) работает с первым. [Конфигурация Lua](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/system/config.lua#L12-L20) разрешает чтение отсутствующих атрибутов nil, но запрещает присваивание. Это объясняет, почему старый путь может пройти проверки и упасть на записи `Index`, когда найден подходящий conditional build. Другие старые ссылки `ConditionalBuildData` в callbacks/assist/build тоже требуют согласованного переноса API, а не только замены одной строки или обхода ошибки.

В блоке exception dump удалось сопоставить 50 разных entity в 50 дампах этой ошибки: 14 `M2_Fletcher_Base`, 2 `M2_Fletcher_EastExp_Group`, 21 `M2_Order_MainBase`, 13 `M2_Seraph_Base`. Это не 57 отдельных подтверждённых entity, не все инженеры и не доказательство полного соответствия выделенной пользователем группе. Например Fletcher `uel0309` entity 2097240 имеет стек single-engineer thread → CanConditionalBuild → Index nil. В сводке ошибок временные метки напрямую отсутствуют; ближайший предшествующий диагностический t=1071.8, последующие вспышки перемежаются данными до t≈1123. Дамп не является покадровым replay.

Эта ошибка прерывает соответствующий выполняющийся поток до веток строительства и permanent factory assist; сильное прямое объяснение части наблюдаемого простоя и нулевых permanent counters. Не доказано, что каждый визуально простаивающий инженер затронут именно ею или что все другие механизмы исправны. До постановки этого потока код split уже увеличивает учёт `CurrentEngineerCount`, поэтому наличие счётчика не гарантирует живой рабочий поток. Исходная строка с `ConditionalBuildData` присутствует ещё в исходном commit `cbda6b3`, до наших ASSIST/SAFETY/DIAG изменений; не приписывать эту конкретную несовместимость новой assist-правке. Однако тестируемая сборка содержит и выполняет этот hook: проблема реальна для неё.

## Сопоставление snapshots

Около t=1364–1367, поля `engineers/engineer_target`, `permanent_current/permanent_target`:

- Fletcher main: 14/14, 0/12, construction_current 0/6.
- Order main: 23/23, 0/20, construction 0/6.
- Seraphim M2: 18/18, 0/14, construction 0/3.
- Seraphim M1: 20/20, 17/17, construction 0/6.
- Rhiza M2 около t=1363.7: 12/12, 7/10, construction 6/6.

Snapshots — внутренние счётчики, не число всех физических инженеров на экране; показатели construction могут включать ACU/SACU. Начальное M1 около t=94.4 уже имело permanent 17/17, до массовых ошибок M2. У Ризы сбои этой конкретной функции в дампах не обнаружены, но это не гарантия отсутствия других проблем. Контраст согласуется с пользовательским наблюдением.

## Дальнейшие действия

Нужно адаптировать весь цикл conditional build к `ConditionalBuildManager` exact FAF с сохранением callback/death/assist/lock/retry и совместимости, покрыть старыми/новыми API там, где это действительно требуется, и затем испытать отдельно. Не делать фиктивный `ConditionalBuildData={}` или пропуск всех conditional builds: это скрывает ошибку и ломает задачу. Не менять очереди, лимиты, existing platoon plans и возврат транспорта. Отдельный игровой тест должен показать отсутствие ошибки и успешные реальные conditional builds, корректную регистрацию/cleanup и работу permanent assist, в том числе на базе с проблемой. ASSIST1.2 не считать прошедшей in-game тест.
