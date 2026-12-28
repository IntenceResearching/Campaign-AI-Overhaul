# game_28245861: пропуск v29 и переход к общему replacement lifecycle

> Этот отчёт описывает состояние до игрового прогона v30. Позже `game_28247042` подтвердил успешные замены и M1 progress 14/14 в Meltdown: [новый опорный тест и разбор](game-28247042-review.md). Ограничения по другим миссиям, save/load и общей совместимости остаются.

2026-12-09. Продолжение PR #14 на той же ветке. Новый код не содержит фильтров по карте, базе, фракции или blueprint.

## Факты лога, отдельно от гипотез

Исходное вложение `game_28245861.log`: 10 414 842 байта, 42 999 строк, SHA-256 `3cb47784b8782f7b0f0aa72f64e6e553c47e51c267df83469db8145555f0faae`. Исходник не изменялся, полный приватный лог не добавлен в Git. Ранее сохранённые логи не тронуты.

- Строка 1450: bonus engineers=4; 1451: auto-upgrade=2 (Enabled).
- Строки 1677/1730: x1ca_coop_004.v0023. Это описание запуска, не условие нового кода.
- Строки 1776/2575: marker v29; 2666: objective hook revision=objectivetracking1.0 загрузился. Marker не является checksum архива.
- Строка 4260, t=48.3: зарегистрирована Objective0 KillOrCapture.
- Весь objective trace: hook + registration + шесть killed + шесть progress. **Ни одного upgraded**.
- Последний progress: строка 32977, t=1396.4, **6/14**.
- 0 `Error running lua script`. 170 BM failsafe warnings о не найденном upgrade ID: North_FactoryT2=86, South_FactoryT2=84. Это не 170 успешных upgrades и не доказательство потери целей.
- После coop_ai_mod в цепочке Unit hook присутствуют другие sim-моды. Совместимость их реального наследования с новым lifecycle вне игры не подтверждена.

Terminal события, непосредственно наблюдаемые в trace:

| Строка killed | entity | blueprint | progress |
|---|---:|---|---:|
| 31301 | 2097191 | xsb1202 | 1/14 |
| 32072 | 2097202 | xsb1202 | 2/14 |
| 32078 | 2097162 | xsb5202 | 3/14 |
| 32565 | 2097212 | xsb1202 | 4/14 |
| 32595 | 2097194 | xsb1202 | 5/14 |
| 32976 | 2097248 | xsb0304 | 6/14 |

В v29 не печатались исходные IDs каждого target. Поэтому этот лог **не доказывает**, что все восемь оставшихся целей исчезли именно из-за upgrade; конкретная цепочка old→new для них отсутствует. Отсутствие Lua errors также не подтверждает правильность tracking.

## Подтверждённый дефект v29

Pinned FAF source `f643861f1a37c4f7d72d66582d7cd495c442a515` содержит upgrade-state delegates, передающие родителю только `(self, unitBuilding)`, без `order`. В частности, это реальные SAirFactoryUnit/SLandFactoryUnit/SSeaFactoryUnit; verbatim methods и SHA сохранены в fixture `tests/fixtures/faf-logical-targets.json`.

v29 требовал `order == 'Upgrade'` в общем Unit.OnStopBuild. При таком штатном делегировании order=nil, tracker молча пропускался, хотя engine продолжал NotifyUpgrade/Destroy. Новый negative test воспроизводит это со старым hook. Это доказанная ошибка реализации и правдоподобное объяснение отсутствия upgraded, но не полная реконструкция восьми целей в данной игре.

Исправление **не** добавляет Seraphim special case. Проблема — потеря контекста при наследовании. Поэтому hook ставится в общие `FactoryUnit.UpgradingState` и `StructureUnit.UpgradingState`, где контекст уже известен, до делегирования stock completion. Те же real delegates служат только regression examples. Есть отдельные tests обоих common states с произвольными blueprint и армией.

## Общая архитектура v30

1. `CoopUnitReplacement` хранит observers с логической записью и текущим физическим unit. Register дедуплицируется по owner/current. Core подтверждает пару/владельца/completion/structure и доставляет replacement один раз; snapshot и latch защищают от повторного входа. Ошибки независимых adapters изолированы и ограниченно диагностируются.
2. Common state bridges вызывают core независимо от BaseManager и настройки bonus upgrades, не полагаясь на `order` или timing engine Upgrading flag. Original Unit campaign hook восстановлен к baseline побайтово.
3. Objective adapter переносит только исходные стандартные structure slots. Ни terminal callback, ни progress на replacement не синтезируется. Shared Units arrays, заданные критерии, denominator/threshold, UI и условный named lookup сохраняются.
4. Пользовательские миссионные данные могут подключаться через то же API; общий core не копирует чужие callbacks и не делает category scan. Неизвестные closure/direct-reference алгоритмы не заявлены автоматически поддержанными.

Core означает общий слой и расширяемый контракт, **не** обещание, что все виды FAF replacement уже перехвачены. В этой версии автоматические bridges — upgrades структур; custom states, которые обходят common states, и прочие виды replacement требуют явного проверенного adapter/bridge. Capture/given стандартной цели сохраняют отдельную штатную семантику.

## Проверки

- 155/155 repository tests, без skips; 31 logical/lifecycle test.
- 14/14 archive attack-pressure probes с явной исторической diagnostic-stub адаптацией.
- Standard Lua 5.0 parser: 12 затронутых Lua-файлов. Это синтаксическая проверка, не engine.
- 14 исходных целей T1→T2→T3 дают 0 progress; последующие реальные terminal events дают 14/14 ровно один раз в тестах для обоих objective kinds.
- Отдельно: regression старого hook, lost-order real delegates, invalid pair/army/dead/partial/mobile, reentry из predicate и callback, adapter error, duplicate registration, inactive observer, независимый от objective observer на несколько tiers.
- Предыдущие checks capture/given/reclaim/shared-list/UI/threshold/ordinary production сохранены.

Источники real FAF methods исполняются на sim stubs, Class/State/native NotifyUpgrade и движок не эмулированы полностью. **FAF не запускался**. Игровой результат v30, реальная цепочка сторонних модов, save/load, multiplayer и rendering требуют нового запуска. Архив имеет test marker, не статус подтверждённого игрового fix.

## Сохранённый scope

Сравнение cc9a0bb против 5657294 остаётся в `mission-objective-upgrade-audit.md`: на cc9a0bb был strict-global lookup дефект, 5657294 исправлял lookup, но не objective migration. Эти исторические выводы не переносятся на marker нового лога. ZIP v30 патчится поверх точного 5657294 с проверкой SHA; 10 changed entries в текущем manifest. Все прочие записи, AttackManager/attackpressure/combined diagnostics сохранены. v29 hook Unit удалён; относительно baseline Unit не изменён.

[Инструкция и adapter API](../OBJECTIVETRACKING1.1-TEST.md). Полный тестовый вывод и stub trace хранятся отдельно с `1.1` в именах. Документы/вывод v29 оставлены историческими: их 149 PASS не считаются подтверждением текущей реализации.
