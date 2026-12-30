# Нативный патруль сценария и создание отрядов: детерминированная основа (v62)

**Статус:** разбор по отчёту ветки + изменение роута уже сформированных
детерминированных отрядов в `Campaign_AI_Overhaul/lua/CoopDeterministicSquads.lua`.
Механизм **создания/переформирования** отрядов (PBM/AM) не менялся.

## 0. Отчёты и источники, которые легли в основу

| Источник | Что дал |
| --- | --- |
| [`ATTACK-MANAGER-RECON.md`](ATTACK-MANAGER-RECON.md), §§1–3, 5–8 | PBM/AM-счётчики, handles, lock-стили, «патруль ≠ монитор покрытия точки», список обязательных проверок перед «+1» |
| [`DETERMINISTIC-SQUADS-SPEC.md`](DETERMINISTIC-SQUADS-SPEC.md), §§«Детерминированность симуляции», «Роут атаки: сценарный AM-патруль (v54)» | синхронный поток `Random()` против несинхронного `math.random`; стоковый порядок поиска `BasePatrolChain` |
| FAF [`f643861f`](https://github.com/FAForever/fa/tree/f643861f1a37c4f7d72d66582d7cd495c442a515): `lua/ScenarioPlatoonAI.lua` | `DefaultOSBasePatrol` :39–54, `PatrolThread` :420–443, `RandomPatrolThread` :448, `RandomDefensePatrolThread` :478, `PatrolChainPickerThread` :497–510 |
| FAF `lua/sim/ScenarioUtilities.lua` :176–189, :1522–1580, :1770–1782 | `ChainToPositions`, `LoadOSB`: копирование `builderData.PlatoonData` в master-spec и `AIThread` |
| FAF `lua/ScenarioFramework.lua` :555–574, `lua/system/utils.lua` :648–650 | `PlatoonPatrolRoute` (`IssueFormPatrol`), `table.random = array[Random(1, getn)]` |
| FAF `lua/aibrains/campaign-ai.lua` :319–327, `lua/AI/AttackManager.lua` :197–225, :281–410 | `AttackData`/`AMAddPlatoon`/`Platoons`, `FormAttackPlatoon`, назначение AI-плана |
| [`faf-coop-maps` X1CA_Coop_006](https://github.com/FAForever/faf-coop-maps/tree/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006), `X1CA_Coop_006_m1seraphimai.lua` :60–65, :91–103 | живой пример миссии: `MasterPlatoonFunction = {'/lua/ScenarioPlatoonAI.lua', 'PatrolChainPickerThread'}` и три `PatrolChains` у master с `SetLockingStyle('None')` |
| [`evidence/game-28247042-review.md`](evidence/game-28247042-review.md) :112, [`evidence/overlord-air-28243021.md`](evidence/overlord-air-28243021.md) :39, [`evidence/assist1.0-game-28242653.md`](evidence/assist1.0-game-28242653.md) :11/:19 | 209 маркеров dispatch (`PatrolChainPickerThread65`, `PatrolThread29`, …), M3-цепочки, сохранённый `DefaultOSBasePatrol` у child ≠ реальный dispatch |

## 1. Главный вывод разведки: патруль не создаёт отряды

Сценарный план (`PatrolThread`, `RandomPatrolThread`,
`RandomDefensePatrolThread`, `PatrolChainPickerThread`) исполняется **у уже
созданного** platoon: `platoon:Stop()` и выдача patrol-приказов. В этих
четырёх функциях нет мониторинга «точка осталась без патруля — заказать
новый отряд» (`ATTACK-MANAGER-RECON.md` §5). `PatrolChain` — маршрут, а не
резервируемый слот.

Создание/повторное формирование идёт другими путями (§§2–3): PBM ищет
builder со свободным handle и подходящей фабрикой, `PBMPlatoonDestroyed`
освобождает handle (в т.ч. при disband), `SetPartOfAttackForce` увеличивает
`AttackData.PlatoonCount[name]`, `AMAddPlatoon` кладёт master-spec в
`brain.AttackData.Platoons`, `FormAttackPlatoon` раз в `AttackCheckInterval`
(по умолчанию 10 с) объединяет child и назначает `AIThread`. `SetLockingStyle`
(`None` / `DeathTimer` / `BuildTimer` / `DeathRatio` / `RatioTimer`) лишь
открывает доступность master. Overlord `28242844` (`M1_AirAttacks3`, 13
dispatch с `PatrolChainPickerThread`) показывает повторные заказы, но не
доказывает причину каждого и боевую гибель.

Поэтому честная граница задачи: **на детерминированную основу переводится
выбор сценарного патрульного маршрута**, а не «создание отрядов по свободной
точке патруля». Ни новый dispatcher, ни «+1 за погибший отряд», ни монитор
покрытия цепочек не добавлены; §8 разведки остаётся в силе.

## 2. Как нативный патруль выбирает цепочку

Два разных стоковых механизма:

1. **AM-патруль базы** (`DefaultOSBasePatrol`, `ScenarioPlatoonAI.lua:39`):
   ищет в `Scenario.Chains` `<Brain>_<LocationType>_BasePatrolChain`, затем
   `<master>_BasePatrolChain` (`string.sub(BuilderName, 11)`), затем
   `<Brain>_BasePatrolChain`; первую найденную ставит в
   `PlatoonData.PatrolChain` и зовёт `PatrolThread`.
2. **Пикер цепочек миссии** (`PatrolChainPickerThread`, :497):
   `local chain = table.random(data.PatrolChains)` →
   `ScenarioFramework.PlatoonPatrolRoute(platoon,
   ScenarioUtils.ChainToPositions(chain))`. `PatrolChains` приходят из
   миссии (`AddOpAI('AirAttacks', …, {MasterPlatoonFunction = …,
   PlatoonData = {PatrolChains = {…}}})`) и через `LoadOSB` попадают в
   `spec.PlatoonData` master-а, затем в `brain.AttackData.Platoons`
   (`AIThread` = пикер).

`table.random` использует движковый `Random(1, n)` — **синхронизированный**
поток сима, так что сам по себе это не источник десинка (в отличие от
`math.random` в FAF-симе, `DETERMINISTIC-SQUADS-SPEC.md` §«Детерминированность
симуляции»). Но это всё ещё случайный выбор, а не детерминированное правило:
последовательность цепочек зависит от всех прочих бросков в симе. Запрошенная
«детерминированная основа» здесь означает правило без RNG вообще.

## 3. Что сделано в v62

`CoopDeterministicSquads.lua`, функции `ChainMatchesDomain`,
`PatrolChainCandidates`, `PickPatrolChain`, `AdvancePatrolChain`, `AttackThread`:

1. **Инвентарь цепочек для пары `армия + домен`** собирается только из
   сим-данных, одинаковых на всех клиентах:
   - ключи `Scenario.Chains` (загруженные движком цепочки карты);
   - `PlatoonData.PatrolChains` / `PatrolChain` у AM-master-спеков
     `brain.AttackData.Platoons`, отфильтрованные по `PlatoonType == domain`
     (это те самые списки нативного `PatrolChainPickerThread`);
   - результат стокового поиска `FindScenarioPatrolChain` (brain+location →
     master → brain), сохранённый для совместимости с v54.
2. **Фильтр по имени** (`ChainMatchesDomain`): цепочка должна содержать токен
   домена (`land`/`basepatrolchain`, `air`/`basepatrolchain`, `naval`/`sea`)
   и токен маршрута (`attack`/`assault`/`basepatrolchain`); исключаются
   `def`, `scout`, `return`. Так `M1_Seraph_Base_AirDef_Chain` и
   `M2_Order_NavalDef_2_Chain` не попадают в атакующий пул. Имя должно
   существовать в `Scenario.Chains`, а явно пустой `Markers` отбрасывается:
   `ChainToPositions` упал бы на неизвестном имени, пустой маршрут вёл бы в
   никуда. Консервативный фильтр по токенам — намеренно: лучше пропустить
   нестандартно названную цепочку и уйти в фолбэк, чем отправить отряд по
   оборонному маршруту.
3. **Полный порядок:** дедуп по имени → `table.sort(names)`. Порядок обхода
   `pairs` по строковым ключам на результат не влияет.
4. **Round-robin:** счётчик
   `ScenarioInfo.CoopDeterministicSquads[army].chainCursors[domain]` хранит
   индекс последней выданной цепочки; следующий выбор
   `names[math.mod(cursor, n) + 1]`. Счётчик двигается только после успеха
   `PatrolThread`; пул пересчитывается на каждом вызове, поэтому добавление
   AM-master-ов миссией mid-game не ломает правило (остаётся `mod` от нового
   `n`). Счётчики независимы для каждой армии и домена.
5. **Приказы остаются стоковыми:** `platoon.PlatoonData.PatrolChain = chain`,
   затем `import('/lua/ScenarioPlatoonAI.lua').PatrolThread(platoon)` →
   `ScenarioFramework.PlatoonPatrolRoute` → `IssueFormPatrol`, контактный бой
   по пути, бесконечный patrol. При успехе пишется существующий лог
   `attack_route domain=... chain=...`.
6. **Фолбэк как раньше:** нет пригодной цепочки (или `PatrolThread`
   недоступен/упал) → `FindTargetPoint` + `AggressiveMoveToLocation` к
   ближайшей вражеской структуре, иначе юниту, иначе ACU, с
   `AttackFormation`.
7. **Морские отряды:** в отличие от v54, теперь могут брать `NavalAttack`-
   цепочки (`M2_Rhiza_NavalAttack_Chain`), но никогда
   `<Brain>_..._BasePatrolChain`: у `Sea` нет токена `basepatrolchain`, так
   что сухопутная MAIN-цепочка в морской пул не попадает.

### Чего в коде нет

`Random`, `SimRandomInt`, `engineRng`, `math.random`, `table.random`,
`PatrolChainPickerThread`, `RandomPatrolThread`, UI/сессионные маркеры в
новом блоке выбора цепочки. Все чтения внешних таблиц под `pcall`, глобалы
`Scenario`/`LOG` берутся через `rawget(_G, …)`, типы движковых функций
проверяются как `function` или `cfunction`, синтаксис только Lua 5.0.
Существующая 50%-я случайная подмена варианта каждые три формирования
(`PickPlan` → `SimRandomInt` → движковый `Random()`) **не тронута**: это
синхронизированный поток сима и отдельная логика состава, а не роута.

## 4. Тесты

`coop-ai-audit/tests/test_deterministic_squads.py` (32 теста, 7 новых):
классификация имён по домену и исключение defense/scout; сортированный,
дедуплицированный инвентарь из `Scenario.Chains` + AM `PatrolChains` +
стокового lookup; отсев цепочек без маркеров и отсутствующих в `Scenario.Chains`;
round-robin отдельно для двух армий и двух доменов с `Random`/`math.random`/
`table.random`, которые бросают ошибку при вызове; рост пула mid-game;
пять последовательных `AttackThread` через заглушку `PatrolThread` и лог
`attack_route`; фолбэк при пустом инвентаре; статический гейт «в коде ротации
нет RNG».

`coop-ai-audit/tests/test_v62_archive.py` (8 тестов): побайтово замороженный
ZIP, UID/версия, совпадение с живой папкой, область изменений ровно три файла
(`Changelog.md`, `lua/CoopDeterministicSquads.lua`, `mod_info.lua`),
отсутствие `table.random(` в коде ZIP, сохранение v61-фикса опций.
`test_v61_archive.py` больше не сравнивает замороженный v61-архив с живой
папкой (папка ушла вперёд), проверка перенесена в v62-гейт.

## 5. Ограничения и что проверить в игре

- Проверки — исходники + изолированные Lua-стабы, **не игровой прогон**.
  Нужны свежий лог/скриншот владельца с v62: строки `attack_route` с именами
  цепочек, отсутствие `ERROR: Invalid Chain Named`, реальное движение отрядов
  по ротированным маршрутам, отсутствие десинков.
- Токенный фильтр — эвристика по именам цепочек карты. Карты с нестандартными
  именами атакующих цепочек просто получат прежний attack-move фолбэк; это
  безопасный откат, а не ошибка.
- Ротация не знает о «занятости» цепочки: это round-robin по данным карты, а
  не монитор покрытия точек. `ATTACK-MANAGER-RECON.md` §5 как раз и описывает
  нативный патруль; §8 (диагностика гибели, независимое формирование, +1)
  остаётся отдельной задачей.
- `ScenarioInfo` и `brain.AttackData.Platoons` — сим-состояние; поведение при
  save/load и смене фаз в игре не проверялось.
- Установка: ровно одна папка мода в `mods`, UID `campaign_ai_overhaul_62`,
  version 62, `#RELEASE1.9 (v62)`, архив
  `downloads/Campaign_AI_Overhaul-v62.zip` и манифест
  `evidence/v62-archive-manifest.json`. Все игроки в сессии должны быть на
  одной версии.
