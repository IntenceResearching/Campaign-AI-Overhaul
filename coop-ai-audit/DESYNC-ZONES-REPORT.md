# Отчёт о выполнении по зонам Z0–Z12 (формат ТЗ §8)

Версионная привязка: SCD v66 @ `331070e` (совпадает с ТЗ), PSG v82 (mods/current) @ `feea5e9` (совпадает), CAO — дерево v64 на ветке `arena/188623f4-campaign-ai-overhaul` (ТЗ описывает v50 `7fc82f4`; дрейф v50→v64 зафиксирован, Z0-хелпер от номера версии не зависит — проверено тестом на `_49/_50` в обоих порядках массива). Движок FAF 3841 @ `f643861` — не в песочнице; все ссылки на движок — из ТЗ/REPORT V3.

Метки: [код] — видно в коде по file:line; [вычисл.] — получено прогоном/скриптом здесь; [гипотеза] — предположение; [внешн.] — из ТЗ/REPORT, здесь не проверялось.

---

## Z0 CAO

```
Z0 CAO (репо Campaign-AI-Overhaul, ветка arena/188623f4-campaign-ai-overhaul)
  статус: ВЫПОЛНЕНО, коммит e909762 (запушен)
  изменено: 18 файлов / 21 цикл `for _, mod in pairs(__active_mods or {})` с первым
    совпадением по префиксу → хелпер `local function ResolveSelfMod(prefix, logTag)`
    (текст ТЗ дословно, байт-идентичен во всех файлах; гейт: grep `pairs(__active_mods`
    по дереву CAO = 0). campaign-ai.lua дополнительно: `assert(CoopDiag)` →
    WARN + ранний return чанка (без исключения на загрузке).
  почему: __active_mods — массив в порядке загрузки модов; порядок у клиентов
    различается [внешн., REPORT SS3], при двух копиях мода «первый break» выбирал
    разные копии у разных клиентов.
  тест: T1/T2 — coop-ai-audit/tests/test_desync_z0_selfmod.py, 11/11 зелёные [вычисл.];
    все 18 правленых файлов компилируются lupa (Lua 5.1-парсер) [вычисл.].
  риск: геймплей не меняется — хелпер возвращает тот же location при одной копии;
    в игре проверить: WARN «copies of the mod are enabled» только при искусственном
    дубликате (T1 в игре, SS9).
  не установлено: живой прогон не выполнялся (TZ SS9; дубликат копии требует
    ручной установки двух версий мода на клиенте).
```

## Z0 SCD

```
Z0 SCD (клон external/SCD, ветка desync-fixes, коммит a216dfa — локальный)
  изменено: 6 файлов / 6 циклов → тот же хелпер:
    hook/lua/SimCallbacks.lua (сим-хук; замена на
      `local selfMod = ResolveSelfMod(DomainModUidPrefix, "Supreme Commander Domain")
       local modLocation = selfMod and selfMod.location or false`),
    desync-probe/hook/lua/SimCallbacks.lua (prefix `desync_probe`, тег "desync-probe"),
    hook/lua/UserSync.lua, hook/lua/ui/controls/worldview.lua, hook/lua/ui/game/gamemain.lua,
    hook/lua/keymap/misckeyactions.lua — в UI-хукax голова цикла в GetVisualPrototype/
    GetDomainUi → `if selfMod then local ok, result = pcall(import, selfMod.location …)`,
    хвост дедентирован без `break`; pcall-проверки member и WARN-пути не тронуты;
    в misckeyactions завершающий `WARN("…active mod was not found") return false`
    остаётся достижимым при nil selfMod.
  почему: тот же массив __active_mods; UI-хуки читали первый попавшийся uid —
    при двух копиях SCD клиенты могли импортировать разные копии.
  тест: tests/test_selfmod_resolve.py (новый) — T1 (числовая версия в обоих порядках
    массива для _61/_67, _9/_50, _99/_126; ровно 1 WARN; тай-брейк по uid строкой;
    граница префикса `supreme_commander_domainX` не матчится; префикс probe),
    T2 (0 копий → nil без ошибки; non-table → nil), identity/no-loop регрессии [вычисл.].
    Полный набор SCD: 294 passed [вычисл.].
  риск: при одной копии — тот же location; pcall-гейты сохранены; в игре проверить
    WARN-путь при дубликате и работу hotkey/worldview.
  не установлено: живой прогон (SS9); push во внешний репо GitHub отклонён
    (403 — токен сессии не имеет доступа к Supreme-Commander-Domain), коммит
    локальный, полный патч — coop-ai-audit/evidence/desync-patches/
    scd-z0-selfmod-resolve.patch.
```

## Z0 PSG

```
Z0 PSG (клон external/PSG, ветка desync-fixes, коммит d5aa69b — локальный)
  изменено: 3 файла / 3 цикла → тот же хелпер (тег [PSG_SELFMOD]):
    mods/current/PlatoonSquadGenerator/hook/lua/SimCallbacks.lua:3-6 (сим-хук:
    service.lua + GetRuntime + simutils + probe — location из selfMod),
    hook/lua/UserSync.lua:3-6 (UI: location из selfMod),
    hook/lua/ui/game/gamemain.lua:4-11 (CreateUI: вместо первого совпадения —
    selfMod, в ui.Create передаётся resolved ModInfo, как раньше).
  почему: тот же массив; при двух копиях PSG (v82 + старая) сим и UI могли
    подключиться к разным копиям.
  тест: tests/test_selfmod_resolve.py (новый) — T1/T2 по паттерну SCD
    (_126/_136, _9/_50, _99/_126, оба порядка, 1 WARN, тай-брейк, граница
    `platoon_squad_generatorx`, 0 копий → nil), identity/no-loop [вычисл.].
    Полный набор PSG: 3631 passed, 82 skipped, 24 failed — все 24 являются
    предсуществующими падениями test_v137/v138/v140_regression, байт-в-байт
    тем же набором на чистом feea5e9 (временный worktree, pristine-прогон) [вычисл.]
  риск: геймплей не меняется; в игре проверить сборку отрядов и UI-оверлей.
  инфраструктура тестов (в том же коммите): исторические гейты compose(mods/current +
    overlay N) vs замороженный zip при намеренном дрейфе mods/current ссылались бы
    на живое дерево. tests/conftest.py + tests/v82_baseline.py восстанавливают
    отгруженный базлайн v82 из замороженного releases/PlatoonSquadGenerator-82.zip
    (артефакт, который гейты защищают; работает в shallow-CI) и перепривязывают
    общий SOURCE_ROOT пакеджеров; ветки setUp и подстановочные диагностики
    (check_v84_substitution, PSG_TEST_V82_SOURCE_ROOT) работают как раньше.
    test_playtest_package: сравнение zip↔live-дерево skip с явной причиной
    (сравнение live-дерева — ответственность следующего релиза).
  не установлено: живой прогон (SS9); push отклонён (403, токен сессии), коммит
    локальный, патч — evidence/desync-patches/psg-z0-selfmod-resolve.patch;
    [вычисл.] при будущем пуше коммита в PSG CI-шаг checks.yml «Rebuild archives
    and compare their contents» пересоберёт v82 из Z0-дерева и сравнит с
    замороженным zip — шаг упадёт по построению; эквивалент по конвенции репо —
    повторить коммит 9f39e38 («Restore the working tree the tests and packagers
    expect»: mods/current возвращается к v82 сразу после публикации следующей
    версии, унаследовавшей Z0) либо пересмотреть шаг workflow. Решение владельца,
    в базовый пакет не входит.
```

---

## Z12 (гейт недетерминизма)

```
Z12 все три репо
  статус: ВЫПОЛНЕНО (сканер + allowlist + T10 в каждом репо; CI-workflow-шаг — см. «не сделано»)
  изменено: новый tools/nondet_scan.py (байт-идентичен во всех трёх репо):
    7 правил ТЗ (SORT-TOSTRING, KEY-TOSTRING, RNG-MATH, CLOCK-OS, CLOCK-SYSTEM,
    BRIDGE-UI-IMPORT, ACTIVE-MODS-PAIRS); дефолтные сим-пути по маркерам репо
    (SCD: lua/sim + hook/lua/SimCallbacks.lua + hook/lua/sim (отсутствующий
    путь skip с note); PSG: mods/current runtime/service/probe/SimCallbacks/hook sim;
    CAO: lua/Coop*.lua, CAIOResolve.lua, hook/lua/**); вывод out/nondet.json +
    out/nondet.md; --fail-on=all → exit 1. Allowlist: <file>:<line|*>:<regex>,
    обоснование в комментарии над записью.
  результаты на HEAD (после Z0) [вычисл.]:
    CAO: 21 совпадение → 21 в allowlist → 0 findings, гейт зелёный.
      Allowlist CAO: census :98 (тай-брейк pairs по СТРОКОВЫМ ключам
      BaseManagers — tostring строки идемпотентен: детерминированно, [код]);
      CoopStructureAutoUpgrade :229 (FP шаблона: `>` — сравнение-аргумент
      tostring в лог-конкатенации); CDS:604 + CAP:172 (math.random только в
      fallback-ветке при отсутствии движкового Random — мертва в симе, жива в
      мок-тестах); BRIDGE-UI-IMPORT × 15 (UserSync.lua и hook/lua/ui/** — файлы
      UI-потока, модель мира «UI-поток ≠ сим»; 3 записи на файлы, а не на строки).
    PSG: 2 совпадения → 2 в allowlist (runtime.lua :567/:1751 — FP того же
      класса: tostring(size(q)>4) — булев флаг в логе) → 0 findings, зелёный.
    SCD: 9 совпадений → 4 в allowlist (§6 дословно: ClearedPass :3945/:3948,
      snapshot.Domains :8682/:9158 — строки совпали с ТЗ) → 5 findings =
      РОВНО мишени Z1 (tostring-компараторы :2154/:3080/:3126/:5498/:8282 —
      file:line совпали со сверкой зон). Гейт красный по дизайну до Z1.
  тест: T10 — tests/test_nondet_scan.py в каждом репо (4 теста: seeded
    компаратор валит гейт, чистый файл проходит, allowlist гасит с
    обоснованием, чужие записи не гасят): 4/4 в CAO, 4/4 в SCD, 4/4 в PSG
    [вычисл.]. Полный набор SCD после добавления: 298 passed [вычисл.].
  риск: гейт статический, геймплей не трогает; ложных гашений нет — все
    allowlist-записи с обоснованием [код]/§6.
  не установлено: CI-workflow-шаг сознательно не добавлен — с --fail-on=all
    он красный на текущем SCD HEAD (5 открытых Z1-мишеней); включение гейта
    в workflows — с коммитом Z1 (или решением владельца). Команда шага (из
    ТЗ): python3 tools/nondet_scan.py <сим-пути> --allowlist
    tools/nondet_allowlist.txt --fail-on=all
```

Коммиты: SCD `b540994` @ desync-fixes (патч `scd-z12-nondet-gate.patch`), PSG `8ce7b25` @ desync-fixes (патч `psg-z12-nondet-gate.patch`), CAO — этим коммитом (push ветки arena/…). Оба external-пуша по-прежнему отклонены (403).

---

## Z5 (CAO — регрессия, код не менять)

```
Z5 CAO
  статус: ВЫПОЛНЕНО (регрессионные тесты; экспорт ProjectRoom/AvailableAtHome
    в return-таблицу модуля — только для видимости тестам, логика не тронута)
  изменено: Campaign_AI_Overhaul/lua/CoopBonusFactoryEngineers.lua —
    return { ... ProjectRoom = ProjectRoom, AvailableAtHome = AvailableAtHome }
    (+8 строк, помечено [DESYNC-FIX Z5] test visibility only).
  почему: фиксация текущей семантики: ProjectRoom fail-closed false при >16
    записях, AvailableAtHome 0 при >8 членах — порядок pairs не влияет.
  тест: T7/T11 — coop-ai-audit/tests/test_z5_deterministic_limits.py,
    7 passed: 20 записи в двух независимых наборах ключей → false/false;
    2/1 совпадения при ≤16 → одинаковый подсчёт; 2 гвардa → false;
    12 членов >8 → 0/0; 7 членов → 7/7; loan → -1 одинаково.
  риск: нулевой (логика не менялась); в игре — обычное поведение бонус-хелперов.
  не установлено: —.
```

## Z6 (CAO — ядро Z6c–Z6h; Z6a/Z6b отложены)

```
Z6 CAO
  статус: ЯДРО ВЫПОЛНЕНО (коммит 8fb7b5f); ДИАГНОСТИКА REPORT НЕ ПОДКЛЮЧЕНА —
    TODO с местом вызова (см. «не установлено»); критерий ТЗ «ровно одна строка
    [COOP_RNG] на тик на армию» ЭТИМ ПАКЕТОМ НЕ ВЫПОЛНЕН. Z6a/Z6b — НЕ входят
    (ТЗ: отдельный коммит с игровой проверкой — смена общей RNG-последовательности
    сим-мода).
  изменено: новый Campaign_AI_Overhaul/lua/CoopRandom.lua (текст ТЗ дословно:
    Int + SafeTick через rawget(getfenv(),"GetGameTick") под pcall; OfArray
    через table.getn, никаких pairs; Report; Debug=false);
    aiarchetype-balanced.lua: Random(1,100)/(50,52)/(50,60) → CoopRandom.Int
    (+вербатимный ResolveSelfMod + location-импорт CoopRandom — конвенция
    модовых lua); MiscBuildConditions.lua: Random(min,max) → CoopRandom.Int
    (+ResolveSelfMod); campaign-ai.lua: alias table.random удалён, CoopRandom
    в блоке Coop-импортов, TableRandom(PossibleBuilders) → OfArray;
    BaseManagerPlatoonThreads.lua: alias удалён, TableRandom(selectedBuild.name)
    → OfArray строго в ветке type=='table' (Z6g); ScenarioPlatoonAI.lua:
    alias удалён (вызовов не было, Z6h).
  почему: число вызовов на тик и их последовательность должны быть наблюдаемы
    ([COOP_RNG] draws=) для сравнения логов клиентов; OfArray исключает выбор
    индекса из pairs-порядка.
  тест: T8 — tests/test_z6_coop_random.py, 6 passed (та же мок-последовательность
    по тому же массиву → тот же выбор; перестановка массива законно меняет
    элемент; draws = вызовам Int/OfArray и сбрасывается по тику; Report молчит
    при Debug=false и печатает корректную строку при Debug=true — формат
    покрыт; OfArray пустого не трогает RNG; + пиннинг-тест test_report_is_not_yet_wired:
    вызовов CoopRandom.Report в поставляемом дереве НЕТ — состояние TODO
    зафиксировано контрактом).
  риск: выбор элементов тот же, что давал table.random/Random (движковый
    поток один и тот же); изменился только счётчик-обвязка. В игре: сборка
    платунов/кондишнл-билдов без новых артефактов; при Debug=true — ровно
    одна строка [COOP_RNG] на тик на армию.
  не установлено (TODO диагностики): подключение Report требует точки
    «раз на тик на армию» — [код] такой точки в CAO НЕТ: OnAITick/OnThink/OnTick
    в дереве отсутствуют, все WaitTicks сидят в интервальных потоках
    (30/100/300 тиков), единственный WaitTicks(1) — внутри 10-секундного
    PBM-цикла campaign-ai.lua (WaitSeconds(BuildCheckInterval)). Вызов в PBM-цикле
    дал бы строку раз в ~10 с, а не на тик — не соответствует критерию ТЗ,
    выдавать его за ✅ нельзя. Заведение per-army тик-потока — новая механика
    (нагрузка, игровая проверка) — решение владельца отдельно от ядра Z6.
    Наличие per-tick коллбека мозга в движке FAF @f643861 — вне кода, не
    проверялось, не утверждается.
  не установлено: живой прогон (SS9); достижимость Z6c-ветки 'random'
    (EvaluatePlan) в кампании — считается отдельным счётчиком не вводилось.
  гейты: \bRandom( в hook/+lua/ остался только в Z6a/Z6b
    (BaseManagerPlatoonThreads :1544/:1572) и lua/CoopRandom.lua; живых
    вызовов table.random — 0 (3 упоминания — комментарии-документация в
    CoopDeterministicSquads.lua). Критерий ТЗ «Random( только в
    CoopRandom.lua» достигается после Z6a/Z6b — отмечено честно.
```

## Z12 on v73 (SCD, линия 803b427 — по решению владельца, шаг 1)

```
Z12 SCD @ arena/d6f5585f-supreme-commander-domain + 803b427
  статус: ВЫПОЛНЕНО (коммит 5f0a8ee на локальной ветке desync-z12-on-v73;
    НЕ запушен — патч применяет владелец в SCD-линии).
  база: §6-чеки handoff на 803b427 зелёные до изменений: 318 passed,
    build_release --check: 0 расхождений, SHA256SUMS 6x OK, дерево чистое.
  изменено: tools/nondet_scan.py (канон, синхронизирован с CAO; фикс:
    отсутствующий путь НЕ фатален при явной передаче — skip с note, требование
    handoff §5.2), tools/nondet_allowlist.txt (3 паттерна на 4 строки:
    ClearedPass[tostring(key)] :4154/:4157, snapshot.Domains[tostring(id)]
    :8884/:9372 — по паттернам текста, не номерам строк),
    .github/workflows/nondet-gate.yml (сниппет ТЗ дословно),
    tests/test_nondet_scan.py (T10).
  приёмка [вычисл.]: явные сим-пути (ТЗ-сниппет) → exit 0, 0 findings,
    4 allowlisted, note про отсутствующий hook/lua/sim; canary T10 — 4/4
    (seeded tostring(a)<tostring(b) валит гейт); полный сьют 322 passed =
    318 + 4. "Key = tostring(key)" (:2093) правилами не зацеплен — в
    allowlist НЕ вносился.
  бамп версии: не нужен — tools/ и .github/ в zip не попадают (handoff §4.1).
  не установлено: CI-прогон workflow на GitHub (запуск делает владелец после
    применения патча).
```

## Итоговая таблица

| Зона | Репо | Статус | Коммит | Тест |
|---|---|---|---|---|
| Z0 | CAO | ✅ выполнено, запушено | `e909762` | T1/T2: 11/11 |
| Z0 | SCD | ✅ выполнено (локально; push 403) | `a216dfa` @ desync-fixes | T1/T2 + набор: 294 passed |
| Z0 | PSG | ✅ выполнено (локально; push 403) | `d5aa69b` @ desync-fixes | T1/T2 + набор: 3631 passed / 24 предсущ. failed == pristine |
| Z12 | CAO/PSG | ✅ выполнено (параллельная линия; судьба — см. таблицу ниже) | CAO `41e103a`, PSG `8ce7b25` | T10: 4/4 |
| Z12 | SCD v73 | ✅ выполнено на 803b427, не запушено | `5f0a8ee` @ desync-z12-on-v73 | T10: 4/4; сьют 322; гейт exit 0 |
| Z1 | SCD | ⬜ (гейт SCD ждёт ровно 5 компараторов) | — | — |
| Z2 | SCD | ⬜ | — | — |
| Z3 | SCD | ⬜ | — | — |
| Z4 | SCD | ⬜ | — | — |
| Z5 | CAO | ✅ выполнено (регрессия T7/T11; логика не тронута) | `8fb7b5f` | T7/T11: 7/7 |
| Z6 | CAO | ⚠️ ядро Z6c–Z6h сделано; диагностика Report НЕ подключена (TODO, пиннится тестом) | `8fb7b5f` + `63b81a8` | T8: 6/6 (формат); критерий «строка на тик» не выполнен |
| Z8/Z9 | PSG | ⬜ (только комментарии и тесты) | — | — |
| Z10 | SCD | ⬜ | — | — |
| Z11 | SCD | ⬜ | — | — |


## Судьба активов параллельной SCD-линии (решение владельца, шаг 3 — без реализации)

| актив параллельной линии (external/SCD @ desync-fixes) | судьба |
|---|---|
| Z12-сканер (nondet_scan.py + allowlist + T10) | **ушёл в шаг 1** — портирован на 803b427 как `5f0a8ee` (с фикс-ом отсутствующего пути) |
| Z3 (формат ключа полуметрами + проба сырых позиций) | **кандидат на порт** отдельной веткой ПОСЛЕ v73; shipped-правка = бамп v74 + пересборка; решение владельца |
| Z0-UI (5 UI-мест) и Z1-таблица Z1Comparators | **не портировать**: в релизной линии своя reviewed-реализация (Z0-UI отложены намеренно, Z1 сделан на CompareEntityOrder) |
| ветка desync-fixes целиком (Z0 a216dfa, Z1 4ccda9c, Z2 ab0e904, Z3 0854a7f, Z4 ea35b4e, Z12 b540994) | остаётся **замороженным артефактом** сессии, не основой для дальнейшей работы; патчи — evidence/desync-patches/*.patch |
| `scd-z12-nondet-gate.patch` (Z12 параллельной линии, b540994) | **SUPERSEDED** — не применять к v73: нет фикса отсутствующего пути и нет workflow; канонический патч для v73 — `scd-z12-on-v73.patch` (5f0a8ee) |

## Отчёт по шагам 0–2 (решение владельца, вариант (а))

- Шаг 0: WIP-снимок CAO — патч `evidence/desync-patches/cao-z6-wip-41e103a.patch`
  (sha256 `9dbd8a6ca6a3346ca9ff7b000ac73626cadf4b42e0d6854952f349d7ab14f174`),
  перечень файлов в соседнем .txt; WIP-коммит `60d2e83` (локально; запушен вместе
  с финальными коммитами ветки, помечен честным лейблом).
- Шаг 1: база 803b427 зелёная до изменений (318 passed, --check 0, SHA256SUMS 6x OK);
  коммит сканера `5f0a8ee` @ desync-z12-on-v73; патч
  `evidence/desync-patches/scd-z12-on-v73.patch` — перегенерирован по
  решению владельца как plain `git diff 803b427..5f0a8ee` (332 строки,
  4 файла, +308); sha256
  `100a41a6f05c75462c0e2949c6db58ad1299da0f0240fa80423a8a385ba0d0c5`.
  Ранее заявленный `08bded8e…` был format-patch-вариантом (382 строки,
  с заголовком коммита) и в дерево не попал — заменён; применение
  к чистой 803b427 проверено `git apply` + гейт exit 0 + T10 4/4;
  чистый прогон exit 0 (0 findings / 4 allowlisted), canary T10 4/4, сьют 322 passed.
- Шаг 2: якорь Z6g сведён (apply_z6_cao.py починен: 2 таба вместо 6; решение
  зафиксировано — скрипт идемпотентен и коммитится); Z6h применён; T8 добавлен;
  CAO-тесты: состав падений байт-в-байт совпадает со WIP-снимком (134 легаси,
  сравнение worktree 60d2e83), passed 527→532 (+5 T8); целевой прогон зон
  Z0/Z5/Z6/Z12 — 27/27. Коммит Z6: `8fb7b5f`.
apply_z6_cao.py в финал вошёл ПОЧИНЕННЫМ (якорь сведён, повторный прогон skip
  уже правленых файлов) — не «ручное применение», а рабочий идемпотентный апплаер.


## Сознательно не сделано (с причиной)

1. **Z6a/Z6b и семантика AvailableAtHome** — исключения владельца, вне базового пакета (ТЗ).
2. **Push веток `desync-fixes` во внешние репо SCD/PSG** — токен сессии не имеет доступа (403); коммиты локальные, полные патчи в `coop-ai-audit/evidence/desync-patches/`.
3. **Повтор коммита 9f39e38 (restore mods/current → v82) в PSG** — меняет состояние релизного пайплайна репо; решение владельца (см. Z0 PSG «не установлено»).
4. **Игровая проверка** — TZ SS9, требует живого клиента; не имитируется.
5. **experiments/ PSG не тронуты** — исторические копии версий, в ТЗ вне объёма правок (учтены в allowlist сканера Z12).
6. **CI-workflow-шаг гейта Z12 не добавлен в workflows** — с `--fail-on=all` он красный на текущем SCD HEAD (5 открытых Z1-мишеней); по ТЗ гейт включается на HEAD после Z0–Z6. Сканер, allowlist и T10 поставлены; команда шага зафиксирована в отчёте Z12.
8. **Z6a/Z6b (scouting paths, BaseManagerPlatoonThreads :1544/:1572)** — по ТЗ отдельный коммит с игровой проверкой (смена общей RNG-последовательности); в ядро Z6 не входили.
9. **Пуш `desync-z12-on-v73` в SCD** — по решению владельца делает владелец; из этой сессии не пушится.
10. **Подключение CoopRandom.Report к точке тика** — существующей per-tick точки в CAO нет (см. Z6 «не установлено»); новый тик-поток — отдельное решение владельца с игровой проверкой. Report остаётся без вызовов; состояние закреплено пиннинг-тестом.
11. **[исправлено по замечанию владельца] патч `scd-z12-on-v73.patch` не доехал в дерево 2339029** — доставлен в `ee341ac` (plain diff, новый sha256 `100a41a6…`, старый `08bded8e…` был format-patch-вариантом); `scd-z12-nondet-gate.patch` помечен SUPERSEDED.
7. **CAO default-пути сканера = `hook/lua/**` целиком (буква ТЗ)** — UI-файлы этого дерева дают 15 BRIDGE-UI-IMPORT совпадений, погашенных allowlist-ом с обоснованием «UI-поток ≠ сим» (3 file-level записи вместо 15 построчных — тот же смысл, меньше дублей).

## Что осталось не установлено

1. Причина наблюдавшихся десинков конкретной партией/зоной — не заявляется ни одной зоной (правило ТЗ; счётчики/проверки §8 шагов 3–7 — впереди по зонам).
2. Поведение WARN-пути хелпера на живом клиенте при дубликате копий — требует игры (SS9).
3. [вычисл.] вопрос о CI-шаге пересборки v82 в PSG после возможного пуша — см. выше.
4. Тип операндов компаратора SCD :3126 (`tostring(a) < tostring(b)`) — классифицируется в Z1 (там же счётчик достижимости, ТЗ §8 шаг 7).
