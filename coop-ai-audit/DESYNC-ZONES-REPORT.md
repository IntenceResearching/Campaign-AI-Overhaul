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

## Итоговая таблица

| Зона | Репо | Статус | Коммит | Тест |
|---|---|---|---|---|
| Z0 | CAO | ✅ выполнено, запушено | `e909762` | T1/T2: 11/11 |
| Z0 | SCD | ✅ выполнено (локально; push 403) | `a216dfa` @ desync-fixes | T1/T2 + набор: 294 passed |
| Z0 | PSG | ✅ выполнено (локально; push 403) | `d5aa69b` @ desync-fixes | T1/T2 + набор: 3631 passed / 24 предсущ. failed == pristine |
| Z12 | все | ✅ выполнено (CI-шаг отложен до Z1) | SCD `b540994`, PSG `8ce7b25`, CAO — этот коммит | T10: 4/4 ×3 репо |
| Z1 | SCD | ⬜ (гейт SCD ждёт ровно 5 компараторов) | — | — |
| Z2 | SCD | ⬜ | — | — |
| Z3 | SCD | ⬜ | — | — |
| Z4 | SCD | ⬜ | — | — |
| Z5 | CAO | ⬜ (код уже детерминирован — только T7/T11) | — | — |
| Z6 | CAO | ⬜ (без Z6a/Z6b — отдельные решения владельца) | — | — |
| Z8/Z9 | PSG | ⬜ (только комментарии и тесты) | — | — |
| Z10 | SCD | ⬜ | — | — |
| Z11 | SCD | ⬜ | — | — |

## Сознательно не сделано (с причиной)

1. **Z6a/Z6b и семантика AvailableAtHome** — исключения владельца, вне базового пакета (ТЗ).
2. **Push веток `desync-fixes` во внешние репо SCD/PSG** — токен сессии не имеет доступа (403); коммиты локальные, полные патчи в `coop-ai-audit/evidence/desync-patches/`.
3. **Повтор коммита 9f39e38 (restore mods/current → v82) в PSG** — меняет состояние релизного пайплайна репо; решение владельца (см. Z0 PSG «не установлено»).
4. **Игровая проверка** — TZ SS9, требует живого клиента; не имитируется.
5. **experiments/ PSG не тронуты** — исторические копии версий, в ТЗ вне объёма правок (учтены в allowlist сканера Z12).
6. **CI-workflow-шаг гейта Z12 не добавлен в workflows** — с `--fail-on=all` он красный на текущем SCD HEAD (5 открытых Z1-мишеней); по ТЗ гейт включается на HEAD после Z0–Z6. Сканер, allowlist и T10 поставлены; команда шага зафиксирована в отчёте Z12.
7. **CAO default-пути сканера = `hook/lua/**` целиком (буква ТЗ)** — UI-файлы этого дерева дают 15 BRIDGE-UI-IMPORT совпадений, погашенных allowlist-ом с обоснованием «UI-поток ≠ сим» (3 file-level записи вместо 15 построчных — тот же смысл, меньше дублей).

## Что осталось не установлено

1. Причина наблюдавшихся десинков конкретной партией/зоной — не заявляется ни одной зоной (правило ТЗ; счётчики/проверки §8 шагов 3–7 — впереди по зонам).
2. Поведение WARN-пути хелпера на живом клиенте при дубликате копий — требует игры (SS9).
3. [вычисл.] вопрос о CI-шаге пересборки v82 в PSG после возможного пуша — см. выше.
4. Тип операндов компаратора SCD :3126 (`tostring(a) < tostring(b)`) — классифицируется в Z1 (там же счётчик достижимости, ТЗ §8 шаг 7).
