# Разведка: как AI реагирует на исчезновение отрядов и от чего зависят новые атаки

**Статус: анализ, а не патч.** Сборка для игры не менялась, +1 за гибель не подключён. Источники: активный hook после CONDITIONAL1.0, exact [FAF f643861](https://github.com/FAForever/fa/tree/f643861f1a37c4f7d72d66582d7cd495c442a515), публичный [X1CA_Coop_006](https://github.com/FAForever/faf-coop-maps/tree/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006) и лог `game_28242844.log`, предоставленный пользователем. Vault `x1ca_coop_006.v0024` не сравнен побайтно с исходником. Доказательства из кода обозначают возможные пути, не факт выполнения каждого из них.

## Короткий ответ

AI действительно имеет **несколько способов восстанавливать отряды и открывать возможность их повторного формирования**. Но это не единый сигнал «потеряли отряд, увеличить напор на +1». Часто восстанавливается доступность слота builder, становится меньше подготовленных child, снимается lock после смерти/таймера или пересчитываются условия; затем PBM периодически выбирает допустимый заказ и AttackManager снова пытается собрать master. Это может происходить и без гибели уже отправленного отряда. План `PatrolThread` сам по себе выдаёт маршрут, но в просмотренной реализации нет отдельного учёта «эта точка осталась без патруля — заказать новый». Сценарий может содержать другие условия; общий отрицательный вывод обо всех картах делать нельзя.

## 1. Кто и за что отвечает

- **PBM**: выбор builder, фабрики, приказ производства `BuildPlatoon`, `BUILDING`/handle, формирование из `ArmyPool`, отдельные build conditions. Цикл [campaign-ai.lua](../Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua#L418) по умолчанию 10 сек, формирование сначала, потом проверка фабрик и заказ. Точная скорость зависит от ресурсов, фабрик, очередей, условий, таймаутов, phase и настроек.
- **Child**: созданный PBM отряд, если его `PlatoonData.AMPlatoons` непустой, регистрируется в attack force. **Master**: результат объединения подходящих child, выбирается и отправляется AttackManager. Не каждый PBM-отряд становится child: некоторые получают отдельный план напрямую.
- **AttackManager**: [FormAttackPlatoon](../Campaign_AI_Overhaul/hook/lua/AI/AttackManager.lua#L282) раз в `AttackCheckInterval` (default 10 сек) проверяет каждый master builder, условия, собирает matching child и объединяет; назначает AI и callbacks. Он не производит отдельную новую армию непосредственно из факта уничтожения.
- **Сценарный план** исполняется у уже созданного отряда: patrol, target hunting, десант и т. п.; `PatrolChain` — маршрут, не автоматически резервируемая уникальная позиция для контроля заполненности.

## 2. Обратная связь при исчезновении PBM child

1. При заказе PBM ищет активный builder с доступным handle, нужной базой, способной свободной primary factory и положительными build conditions; [BuildPlatoon затем PBMSetHandleBuilding](../Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua#L487-L550). `InstanceCount`/handle описывают слоты **конкретного builder**, не универсальную квоту всех атакующих.
2. При формировании из pool записывается handle; [PlatoonNameCounter увеличивается и ставится PBMPlatoonDestroyed](../Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua#L621-L706). Функция [PBMPlatoonDestroyed](../Campaign_AI_Overhaul/hook/lua/aibrains/campaign-ai.lua#L815-L820) снимает handle и уменьшает счётчик имени; унаследованная [PBMRemoveHandle](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/aibrains/campaign-ai.lua#L1105-L1117) находит точную ссылку и пишет `false`. Источник прямо упоминает destroyed **или disband**: освобождение слота — сигнал доступности, не доказательство боевой гибели. Для объединения `CombinePlatoons` порядок native destruction/reassignment нужно проверить в runtime.
3. При [`SetPartOfAttackForce`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/platoon.lua#L120-L164) child увеличивает `AttackData.PlatoonCount` для **каждого имени** в `AMPlatoons`, ставит destroy callback [DecrementCount](../Campaign_AI_Overhaul/hook/lua/AI/AttackManager.lua#L494-L500). Если один child перечисляет несколько имён, он засчитывается каждому; для одной регистрации нельзя считать это несколькими физическими отрядами. `AMPlatoonCounter` [читает именно этот счётчик](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ScenarioFramework.lua#L1515-L1526). Его назначение — учёт зарегистрированных участников attack force и соответствующих имен, **не доказанный счётчик живых уже отправленных masters**.
4. На следующем проходе свободный handle и уменьшившийся счётчик могут снова разрешить производство. Не всегда: нужен живой builder, активная база, разрешённые условия/таймеры, соответствующие фабрики и место/возможность производства. Callback сам не обещает немедленного создания.

Примечание: унаследованный Lua `OnDestroy` вызывает callbacks объекта platoon, но движковые моменты вызова и `CombinePlatoons` здесь полностью не доказаны. Не приравнивать по одному событию `OnDestroy` гибель состава, disband, merge и смену владельца.

## 3. Ограничения и обратная связь master

В OpAI master [LoadOSB](../Campaign_AI_Overhaul/hook/lua/sim/ScenarioUtilities.lua#L330-L380) преобразует старые поля builder: `BuildConditions` → `AttackConditions`, `PlatoonBuildCallbacks` → `DestroyCallbacks`, `PlatoonAddFunctions` → `FormCallbacks`. Поэтому названия из `*_save.lua` надо интерпретировать в контексте преобразования. Типичный [AirAttacks master](../Campaign_AI_Overhaul/hook/lua/AI/OpAI/AirAttacks_save.lua#L1284-L1307): condition количества child + `AMCheckPlatoonLock`, при формировании `AMLockPlatoon`, callback уничтожения `AMUnlockPlatoon`. В этом пути потеря/уничтожение **объекта** master может разблокировать аналогичный новый отряд; фактическая боевая гибель объекта, обработка живых при disband и момент callback зависят от runtime. Это восстановление допуска, не +1 к будущему лимиту.

[SetLockingStyle](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/AI/OpAI/BaseOpAI.lua#L791-L830):

| Стиль | Что делает код | Чего это не гарантирует |
|---|---|---|
| `None` | Убирает condition `AMCheckPlatoonLock` и сразу выходит. | Не отключает остальные conditions, производство/ресурсы; не означает мгновенное или бесконечное число готовых отрядов. |
| `DeathTimer` | Навешивает `AMUnlockPlatoon`, `LockTimer`; [callback](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/editor/AMPlatoonHelperFunctions.lua#L51-L64) после события объекта запускает таймер либо сразу открывает. | Не доказывает, что все юниты погибли в бою; другие условия продолжают действовать. |
| `BuildTimer` | На form callback запускает [таймер](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/AI/OpAI/BaseManagerPlatoonThreads.lua#L1551-L1554). | Следующий отряд может быть разрешён, пока предыдущий ещё жив. |
| `DeathRatio` | [hook AMUnlockRatio](../Campaign_AI_Overhaul/hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua#L1278-L1305): снимок живых исходных юнитов, destruction trigger на каждом, `LivingUnits` уменьшается; один раз снимает lock при `Ratio > LivingUnits/MaxUnits`. | Это death trigger юнита, не доказательство именно боевой причины и сохранения членства при передаче; сам по себе не добавляет +1. Порог строгий: при 4 исходных и 0.5 после 2 потерь равно 0.5 и ещё закрыто; после 3 открыто. |
| `RatioTimer` | [тот же подсчёт](../Campaign_AI_Overhaul/hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua#L1310-L1336), затем `UnlockTimer`. | Не немедленная отправка; сохраняются те же ограничения состава/callback и прочие условия. |

Тестирование этих веток в Lua stub не равно доказательству поведения FAF scheduler, отложенных callbacks или работы при смене состава. `None` не обязательно удаляет уже существующие callbacks: в коде return до удаления следующих callback-записей; следует проверять фактическую историю назначения стиля.

## 4. Зависимость отрядов друг от друга

- **Сборка по ролям:** [BomberEscort](../Campaign_AI_Overhaul/hook/lua/AI/OpAI/BomberEscort_EditorFunctions.lua#L18-L53) ждёт одновременно нужные счётчики `BomberChildren` и `EscortChildren`; нехватка одного блокирует общий master. [HeavyLandAttack](../Campaign_AI_Overhaul/hook/lua/AI/OpAI/HeavyLandAttack_EditorFunctions.lua#L17-L91) проверяет direct fire, artillery, AA и defensive; defensive условен по `CheckDefensiveBuildable`. [NavalFleet](../Campaign_AI_Overhaul/hook/lua/AI/OpAI/NavalFleet_EditorFunctions.lua) отдельно считает флот и подлодки. Иначе говоря готовые бомбардировщики могут ждать escort/условий, не будучи неисправными сами по себе.
- **Общий ресурс:** разные builders конкурируют за одни фабрики, очередь, ArmyPool, ресурсы, приоритет и handles. Повышение child-порога меняет одновременно child `< number` и master `>= number`, а потому может увеличить размер/время сборки вместо добавления нового параллельного master. Для инженеров условия [<1 / >=1](../Campaign_AI_Overhaul/hook/lua/AI/OpAI/EngineerAttack_save.lua#L15-L30), но `1` нельзя назвать лимитом живых отправленных отрядов.
- **Условные связи:** [PlatoonCountBuildConditions](../Campaign_AI_Overhaul/hook/lua/editor/PlatoonCountBuildConditions.lua#L43-L92) может сравнивать `PlatoonNameCounter` разных builders или с переменной; фактические вызовы зависят от сценария. Есть также условия количества юнитов союзных/вражеских армий. Например Overlord M1 AirAttacks7 на hard требует у игроков ≥20 T3 units ([сценарий](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m1seraphimai.lua#L152-L168)); исчезновение части армии игрока может закрыть условие нового заказа — это реакция на категорию, не точку патруля.
- **Транспорты:** у Ризы M2 `RhizaTransportAttack3` условно требует больше 2 `uaa0104`; другие атаки используют DeathTimer 30/60 секунд ([сценарий](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m2rhizaai.lua#L561-L603)). Потеря транспорта может повлиять на доступность десанта через этот condition. Не менять штатный возврат транспорта/инженеров.
- **Не все через AM:** у Ризы есть [прямой PBM builder](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m2rhizaai.lua#L61-L87) с собственным `PlatoonAIFunction`, `InstanceCount`, BaseActive. Свободный PBM handle может разрешить его повторное формирование без master-lock. Какие из таких миссионных отрядов являются именно атакой, нельзя надёжно выводить только из имени функции.

## 5. Патрули и «пропажа точки»

[PatrolThread, RandomPatrolThread, RandomDefensePatrolThread, PatrolChainPickerThread](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ScenarioPlatoonAI.lua#L420-L512) останавливают отряд и выдают patrol по заданным позициям/случайной цепи. В этих просмотренных функциях нет отдельного мониторинга покрытия точки и вызова заказа при отсутствии охраны. Переформирование может происходить через PBM/AM lock и counters, описанные выше, или через другие сценарные условия. Миссионные custom-функции имеют свои циклы и решения — см. [пример Ризы](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m2rhizaai.lua#L279-L310). Не делать глобальный вывод о каждой точке всех миссий.

[AirScoutDeath](../Campaign_AI_Overhaul/hook/lua/AI/OpAI/AirScout_EditorFunctions.lua#L59-L78) — отдельный пример callback разблокировки разведки: задержка default 300 секунд или `AirScoutUnlockDelay`; это не общий механизм боевых потерь.

## 6. Что реально видно в Overlord 28242844

В snapshot лога ASSIST1.2 diagnostics для армии 5 (серафимы), `M1_AirAttacks3`:

| sim t, сек | запись |
|---:|---|
| 43.9 | `order` child `T2SeraphimPlatoon1`, шаблон xsa0203 ×6 + xsa0202 ×6 |
| 94.3 | `formed` child, 12 units |
| 100.1 | `dispatch` master, 12 units, `PatrolChainPickerThread` |
| 155.0 | новый `order` того же child-builder |
| 205.4 | новый `formed` child, 12 units |
| 210.1 | новый `dispatch` того же master-builder, 12 units |

Далее записи отправок этого master встречаются 310.1, 370.1, 480.1, 580.1 и т. д.; в логе всего 13 для этого имени. Исходная публичная миссия [задаёт `SetLockingStyle('None')`](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m1seraphimai.lua#L91-L103). Лог показывает повторный заказ и dispatch, **не показывает**, жил ли первый master в момент второго, почему исчез/освободился child handle, была ли его гибель или почему был сделан повторный заказ. Внутри лога разные table IDs — идентификаторы Lua-объектов в этой диагностике, не устойчивые IDs для cross-save и не proof события смерти. Текст условия может быть throttled на 30 сек; отсутствие строки за каждый проход не равно отсутствию проверки.

## 7. Новая находка об учёте и диагностике — важное ограничение

[Mod PlatoonCountBuildConditions](../Campaign_AI_Overhaul/hook/lua/editor/PlatoonCountBuildConditions.lua#L16-L32) для некоторых функций читает `aiBrain.AttackData.AMPlatoonCount[name]`; exact FAF реализации и `AMPlatoonCounter` читают **`AttackData.PlatoonCount[name]`**, который действительно увеличивается `SetPartOfAttackForce`. В просмотренных mod + FAF + co-op исходниках присваивание `AMPlatoonCount` не найдено. Если таблица отсутствует в конкретном FAF runtime, поведение обращения к nil зависит от LuaPlus (в отличие от обычного Lua); нельзя заранее утверждать конкретный результат, падение или влияние на Overlord. В скачанных файлах Overlord прямых вызовов этих отдельных функций не обнаружено; динамические вызовы/другие карты не исключены.

Кроме того, [CoopAIDiagnostics.Snapshot](../Campaign_AI_Overhaul/lua/CoopAIDiagnostics.lua#L163-L165) ищет тот же `AMPlatoonCount` и fallback `{}`. Поэтому **отсутствие `am_counter` в логе не означает отсутствия активного `PlatoonCount`**, а снимок не даёт необходимой численной трассы. Это обнаруженный пробел диагностики, не новая ошибка напора. В рамках разведки игровой код не менялся. Три изолированные source-пробы, включая строгий ratio и разные имена полей: [test_attack_manager_recon.py](tests/test_attack_manager_recon.py).

## 8. Что нужно прежде чем создавать +1

1. В отдельной opt-in диагностике логировать **оба** поля count (различая absent/empty), состояния lock и `PlatoonNameCounter`, точный builder/handle и состояние factory order/pool, реальные child→master соответствия. Ограничить объём и обеспечить cleanup; не изменять назначения.
2. Идентифицировать конкретный master и события исходных/добавленных/переведённых юнитов. При подтверждённой гибели всех членов, отличать disband, reassignment, scripted cleanup и фазу; неизвестное оставлять неизвестным. Проверить транспорт/инженеров и PBM-only отряды отдельно. Не перехватывать или заменять планы действующих отрядов.
3. Доказать, какой штатный механизм разрешает **дополнительное независимое формирование**, не заставляя каждый master ждать больше child и не обходя сценарные ограничения. Учитывать активные и pending, одинаковые события, handle lifecycle и фабрики. Без второго dispatcher; без добавочного hard cap по текущему решению, но с отдельным TODO контроля неограниченного роста и утечек.

Пока это исследование и тесты источников: нет готовой диагностики смерти, +1, игровых изменений или доказательства работы во всех типах отрядов.
