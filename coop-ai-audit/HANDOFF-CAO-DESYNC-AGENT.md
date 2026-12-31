# HANDOFF: продолжение работы над CAO (детерминизм, зоны ТЗ Z0–Z12)

**Дата:** 2026-12-31. **Назначение:** новая сессия агента продолжает работу без контекста предыдущих. Прочитай этот файл целиком до любых действий.

**Источники истины:** комплект `desync_v3/` — `REPORT.md`, `PROMPT-CODE-CHANGES.md` (ТЗ), `REVIEW-V3.md`, `FILE-REFERENCES.md` — лежит в `/tmp/arena-coding-uploads/` (там же `HANDOFF-SCD-AGENT.md` — хэндофф параллельной SCD-линии). `/tmp` непостоянен: если файлов нет — **попроси владельца приложить заново; по памяти не работать**. `DESYNC-FIX-RULES-PROMPT.md` в комплекте отсутствует (владелец приложит, если понадобится для CAO-зон; для уже сделанного не нужен).

---

## 1. Где работаем

- Репозиторий: `IntenceResearching/Campaign-AI-Overhaul` (CAO), рабочая песочница `/home/user/Campaign-AI-Overhaul`.
- Ветка сессии: `arena/188623f4-campaign-ai-overhaul`, запушена. **tip = коммит(ы) handoff поверх релиза v65 `5130bffc19935b303e18d9ca1e173b6d1807e84a`** (сам sha tip не фиксирую — менялся бы при каждом amend; сверь по `git log --oneline -2`: ожидается `handoff: session report…` поверх `5130bff v65: …`). Дерево чистое.
- `main` @ `e4ace8fc2476f506d03fece0d9db64bc7b6043fe` (продвинут владельцем на 11 коммитов). **Релиз `5130bff` на main НЕ лежит** — перенос только по явной команде владельца (последовательность: свежий клон → `fetch` → `rev-parse FETCH_HEAD` = `5130bffc…` → `push origin FETCH_HEAD:main`, проверена).
- Цепочка работы (12 коммитов поверх базы `7fc82f4e6ec1edd7db25b387ecae096e928f90a7`):

| коммит | что |
|---|---|
| `f5a2225` | v64: дубли опций лобби/карты, два слоя |
| `67cc7a0` | хронология revenge-дублей по 27 архивам |
| `e909762` | Z0 (CAO): ResolveSelfMod в 18 файлах / 21 цикле |
| `f4e433e` | Z0 (SCD+PSG): отчёт зон, апплаеры, экспорт патчей |
| `41e103a` | Z12 (CAO): nondet-сканер + allowlist + T10 |
| `60d2e83` | WIP Z6 (честный лейбл: якорь BMPT не сведён) |
| `8fb7b5f` | Z6 ядро (CoopRandom + замены Z6c–Z6h) + T8 + T7/T11 |
| `2339029` | синк сканера CAO + отчёт шагов 0–2 |
| `ee341ac` | доставка патча v73-линии в evidence + SUPERSEDED-метка |
| `63b81a8` | идемпотентность апплаера (removal-пары) |
| `e4ace8f` | честный статус: CoopRandom.Report не подключён (пиннится тестом) |
| `5130bff` | **релиз v65** (uid `campaign_ai_overhaul_65`, zip, манифест, гейт-тест) |

- **Клоны `external/SCD` и `external/PSG` в песочнице НЕТ** (в `.gitignore`, снапшот их не хранит; песочница пересоздавалась трижды). Всё существенное из них **экспортировано патчами** в `coop-ai-audit/evidence/desync-patches/` (в git, см. §2). Если нужен живой клон: `git clone https://github.com/IntenceResearching/Supreme-Commander-Domain.git external/SCD` (база `331070e` = v66; v73-линия = ветка `arena/d6f5585f-supreme-commander-domain` @ `803b427`) и `.../PlatoonSquadGenerator.git external/PSG` (`feea5e9` = v82).
- `/tmp/venv` непостоянен: `python3 -m venv /tmp/venv && pip install lupa pytest` (lupa 2.9, Lua 5.1 — НЕ движок; в отчётах так и писать).

---

## 2. Статус десинк-работы: **попытка фикса, в игре НЕ проверена**

**Это главное, что нужно знать.** Сделанные зоны — офлайн-верифицированная попытка устранить недетерминизм сим-слоя CAO/PSG/SCD (TZ `PROMPT-CODE-CHANGES.md` §Z0–Z12). **Ни одна зона не проверена живой партией** (TZ SS9). Запрещены заявления «исправлено/починено» — только «сделано офлайн, в игре не проверено».

| зона | статус | где |
|---|---|---|
| Z0 (ResolveSelfMod) | ✅ CAO в v65; SCD/PSG — патчами | `e909762`; `scd-z0-…patch`, `psg-z0-…patch` |
| Z12 (nondet-сканер) | ✅ CAO в дереве; PSG/SCD патчами; для v73-линии — канонический патч | `41e103a`; `scd-z12-on-v73.patch` |
| Z1/Z2/Z3/Z4 (SCD) | ✅ **параллельной линией** (не портированы на v73; см. §4) | `scd-z1/2/3/4-…patch` |
| Z5 (CAO, регрессия) | ✅ только тесты T7/T11, логика не тронута | `8fb7b5f` |
| Z6 (CAO) | ⚠️ ядро Z6c–Z6h в v65; **Z6a/Z6b не сделаны** (нужна игровая проверка); **Report не подключён** (TODO, пиннится тестом) | `8fb7b5f`, `e4ace8f` |
| Z8/Z9 (PSG) | ⬜ только комментарии и тесты; не сделано | — |
| Z10 | ⬜ нет подтверждённой пары модов; `after`-ограничения наугад не ставить | — |
| Z11 | ⬜ проба-инструмент (hash blueprint в desync-probe), не сделано | — |
| CI-workflow гейта в CAO | ⬜ сканер зелёный (0 findings); workflow-файл в CAO не добавлялся — добавить по указанию владельца | — |

Полный отчёт по зонам в формате ТЗ §8: **`coop-ai-audit/DESYNC-ZONES-REPORT.md`** (там же таблица «судьба активов параллельной линии» и список «сознательно не сделано»).

**Патчи в `evidence/desync-patches/` (11 файлов):** `scd-z0-selfmod-resolve`, `scd-z1-comparators`, `scd-z2-recruitwork`, `scd-z3-position-key`, `scd-z4-roster-tick`, `scd-z12-nondet-gate` (**SUPERSEDED** — нет фикса отсутствующего пути и workflow, не применять к v73), **`scd-z12-on-v73.patch` — канонический для v73-линии** (plain `git diff 803b427..5f0a8ee`, sha256 `100a41a6f05c75462c0e2949c6db58ad1299da0f0240fa80423a8a385ba0d0c5`), `psg-z0-selfmod-resolve`, `psg-z12-nondet-gate`, `cao-z6-wip-41e103a.patch` + `.txt` (снимок WIP, перекрыт финальными Z6-коммитами).

**Параллельная SCD-линия** (`HANDOFF-SCD-AGENT.md`, ветка `arena/d6f5585f-…` @ `803b427` v73): их Z0–Z4 — тоже офлайн, не проверены в игре. Единственный перенесённый туда артефакт из этой сессии — Z12-сканер (патч выше, применяет владелец). Их Z1/Z0-UI реализаций не трогать.

---

## 3. Релиз v65 — факты

- Состав: **Z0** (18 файлов, 21 цикл → один дословный `ResolveSelfMod`; старшая ЧИСЛОВАЯ версия, тай-брейк по uid, ровно один WARN `Coop AI: N copies of the mod are enabled` при дублях; `campaign-ai.lua` деградирует мягко при сбое диагностики) + **Z6 ядро** (`lua/CoopRandom.lua` — единственная точка движкового Random: `Int/OfArray/Report`, счётчик draws по тику, `Debug=false`; замены в aiarchetype-balanced, MiscBuildConditions, campaign-ai PBM, conditional-build BMPT; alias ScenarioPlatoonAI удалён). Лимиты бонус-факториков (`ProjectRoom`/`AvailableAtHome`) — без изменений логики (только экспорт для тестов).
- **Не вошло (честно, в Changelog):** scouting RNG `BaseManagerPlatoonThreads` :1544/:1572 **не тронут** (Z6a/Z6b — отдельный коммит с игровой проверкой: сокращение 10 приказов до 1 сдвигает всю RNG-последовательность сим-мода); `CoopRandom.Report` **без вызовов** — в CAO нет per-tick точки ИИ-мозга (единственный `WaitTicks(1)` внутри 10-секундного PBM-цикла), критерий ТЗ «одна строка `[COOP_RNG]` на тик на армию» этим пакетом не выполнен; состояние закреплено пиннинг-тестом `test_report_is_not_yet_wired`.
- Пакет: `downloads/Campaign_AI_Overhaul-v65.zip`, **278 094 байт**, sha256 `a1be221ab5751f90d1828d70a54d5ca9434287e3f23181a745ab0ebbda01083d`, 73 entry, 24 changed vs v64, 0 removed. Ссылки: `https://github.com/IntenceResearching/Campaign-AI-Overhaul/blob/arena/188623f4-campaign-ai-overhaul/downloads/Campaign_AI_Overhaul-v65.zip` и raw-вариант. Сборка: `tools/build_v65_archive.py` (сортированные entries, фикс-дата 2026-12-31, deflate9); манифест `evidence/v65-archive-manifest.json` (per-entry SHA-256 против опубликованного v64); гейт `tests/test_v65_archive.py` (10 тестов, zip == живая папка).
- uid `campaign_ai_overhaul_65`, version 65. Установка: ровно одна копия мода в `mods`; при старой копии в логе ровно один WARN с именем используемой копии.
- Тесты офлайн: зоны Z0/Z5/Z6/T10 + v65-гейт = **38 passed**; nondet-гейт на составе v65 — 0 findings / 21 allowlisted. Публичные имена и лог-теги сохранены (`[CAIO_LOBBY]`, `[PSG_PLAYTEST]`, `[COOP_RNG]`, `[DESYNC_PROBE]`).

---

## 4. Решения владельца — закрытые темы (не открывать заново)

1. **PR не открывать** без явной просьбы.
2. **Z6a/Z6b** — отдельный коммит, только с игровой проверкой (сдвиг общей RNG-последовательности).
3. **Подключение `CoopRandom.Report`** — отдельное решение владельца (нет per-tick точки; заводить тик-поток ради диагностики — новая механика).
4. **Пуш в SCD/PSG репо из этой сессии невозможен** (токен сессии без доступа, 403) — патчи применяет владелец; `desync-z12-on-v73` не пушить.
5. **Параллельную SCD-линию `desync-fixes`** не ребейзить/не мержить — замороженный артефакт; `scd-z12-nondet-gate.patch` SUPERSEDED.
6. **main ← `5130bff`** — только по явной команде владельца.
7. **`git reset --hard` по грязному дереву запрещён** (сначала снимок: `git diff > evidence/…patch` + перечень файлов + sha256; исключение — recovery-инструкция платформы при пересоздании песочницы, вся работа запушена).
8. **Публикованные зипы и `SHA256SUMS` руками не править никогда**; новый релиз = бамп +1 от текущей версии, сборка `build_vNN_archive.py`, манифест, гейт-тест, Changelog-блок первым.
9. Не трогать `coop-ai-audit/fixtures`, `tests/fixtures`, `mods/legacy`, `experiments/`, `downloads/` (прошлые релизы), легаси-тесты с предсуществующим сломом (5 файлов падают на collection; в полном наборе CAO 134 легаси-падения — состав сверять, не «чинить»).

---

## 5. Что осталось делать (по порядку)

### 5.1. Лог контрольной партии — **владелец приложит в следующем чате**

Владелец подтвердил: есть лог партии, где **ИИ отключён насовсем** («отключение» ИИ). Лог будет передан в следующем чате — это **первый приоритет** новой сессии, до любых правок кода.

Это контрольная партия для проверки гипотезы: если десинк случается **без AI-активности** — гипотеза «причина в недетерминизме AI-модов (Z0/Z6-мишени)» не объясняет наблюдавшиеся десинки, и это нужно зафиксировать честно; если не случается — согласуется с гипотезой, но одну партию нельзя считать доказательством.

Как разбирать:
1. Сохранить лог в workspace (не редактировать), определить реальный состав: блок `Active game mods for blueprint loading` — какие моды реально активны и их **относительные позиции** (не верить описанию «ИИ отключён» — сверить по логу; отметить наличие/отсутствие CAO/PSG/SCD в списке).
2. Инструменты SCD — `tools/desync_scan.py`, `desync_verdict.py`, `desync_manifest.py`, `modfinger.py` (клон SCD: достаточно `331070e`; `nondet_scan/logtriage/simjournal` НЕ существуют). Для modfinger — фингерпринты модов против эталона.
3. Ключевые строки: `Inconsistent mod order lists`; `mismatched` (движок пишет только их); WARN-пары `Desync at beat N tick T` — модель REPORT §2: N/T ≈ 10 в секунду, checksum-бит `M` кратен 50, сдвиг M−N = 212–527 внутри партии; **нельзя** делить M на T и переводить M в секунды глобальным коэффициентом.
4. Сверить с известными партиями: 28320264 (10 модов), 28306683 (7 модов) — REPORT §3.
5. Отчёт с метками [код]/[лог]/[вычисл.]/[гипотеза]/[внешн.]; вывод — в `DESYNC-ZONES-REPORT.md` (раздел «не установлено»/гипотезы), не выдавать гипотезу за доказанное.

### 5.2. Игровая проверка v65 (TZ §9) — сторона владельца, разбор — агент

Два клиента, 15+ минут; набор партии 28320264 (или минимальный 28306683: PSG v126 + CAO v50 + Low Commander Upgrades Costs + No Unit Cap + Roguelike + 1.3x Build Range + SCD v61). Критерии в логах обоих клиентов:
- относительные позиции сим-модов совпадают; нет `Inconsistent mod order lists`;
- `WARN … copies of the mod are enabled` — **только** при искусственном дубликате;
- при `CoopRandom.Debug=true` строки `[COOP_RNG] tick=… draws=N` совпадают по тикам (в v65 Debug выключен — для этого критерия нужна тестовая сборка);
- `[DESYNC_PROBE] bp … h=` совпадают по всем BlueprintId (SCD-проба);
- разбор: `python3 tools/desync_scan.py <лог1> <лог2>` + `desync_verdict.py` из клона SCD; расходящихся тиков быть не должно;
- регресс геймплея: домены ремонтируют/перестраивают (SCD), отряды собираются (PSG), базы ИИ без изменений (CAO).

### 5.3. Дальше — по результатам 5.1/5.2 и указанию владельца

- Z6a/Z6b (только после игровой проверки процедуры из ТЗ Z6a/Z6b), подключение Report, порт Z3 (формат `PositionKey` + проба сырых позиций) на v73-линию — это shipped-правка = бамп v74, решение владельца;
- Z8/Z9 (PSG, только комментарии и тесты; нужен клон PSG);
- Z10 (пара модов — только после стабилизации порядка через Z0), Z11 (hash blueprint в пробе);
- CAO CI-workflow гейта (гейт зелёный — можно добавить когда владелец скажет);
- новые релизы v66+ — только по задаче владельца: бамп +1, сборка, манифест, гейт, Changelog.

---

## 6. Модель мира ТЗ (краткая шпаргалка — полная в ТЗ/REPORT)

Движок FAF 3841 `f643861`; `__active_mods` — **массив** в порядке загрузки, порядок у клиентов различается; ModTopSort — хеш-обход (PR #7410 только в develop); `after` ≠ `requires`; цикл `after` отбрасывает весь топосорт; WARN-пара 10/с, checksum-бит M кратен 50 со сдвигом 212–527 внутри партии; движок пишет только `mismatched`; пауза не останавливает биты; UI-поток ≠ сим. Lua 5.0: нет `#`/`goto`; не полагаться контрактно на `string.match/gmatch`/`%`; `table.getn`, `math.mod`, `string.find/format/sub`. `tostring(unit)` адрес не «печатает» — это недоказанное; `CurrentTick()` не существует — `GetGameTick()`. Каждое место правки: `-- [DESYNC-FIX Z<n>] почему: …; см. REPORT.md §k`. Версионная привязка обязательна (SCD v66 `331070e` / v73-линия `803b427`; PSG `_82` `feea5e9`; CAO — дерево сессии, ТЗ писалось про v50 `7fc82f4`).

---

## 7. Проверка состояния при старте (первые команды новой сессии)

```bash
git fetch origin arena/188623f4-campaign-ai-overhaul
git log --oneline -2 FETCH_HEAD
# ожидание: 'handoff: session report…' поверх '5130bff v65: deterministic self-mod resolve…'
git rev-parse FETCH_HEAD~1
# ожидание: 5130bffc19935b303e18d9ca1e173b6d1807e84a
git status --porcelain          # пусто
python3 -m venv /tmp/venv && /tmp/venv/bin/pip install lupa pytest
/tmp/venv/bin/python -m pytest coop-ai-audit/tests/test_desync_z0_selfmod.py \
  coop-ai-audit/tests/test_z5_deterministic_limits.py \
  coop-ai-audit/tests/test_z6_coop_random.py \
  coop-ai-audit/tests/test_nondet_scan.py \
  coop-ai-audit/tests/test_v65_archive.py -q     # ожидание: 38 passed
/tmp/venv/bin/python coop-ai-audit/tools/nondet_scan.py \
  --allowlist coop-ai-audit/tools/nondet_allowlist.txt --out /tmp/nd  # 0 findings, 21 allowlisted
sha256sum downloads/Campaign_AI_Overhaul-v65.zip  # a1be221ab5751f90d1828d70a54d5ca9434287e3f23181a745ab0ebbda01083d
ls coop-ai-audit/evidence/desync-patches/         # 11 файлов (§2)
```

Не сошлось что-то — **остановись и доложи**, а не «чини по ходу». (Если песочница пересоздана и платформа предлагает recovery — вся работа запушена: `fetch` + `reset --hard FETCH_HEAD` безопасен.)

---

## 8. Стартовый промпт новой сессии (вставить первым сообщением)

```text
Ты — агент продолжения работы над CAO (IntenceResearching/Campaign-AI-Overhaul).
Сначала прочитай coop-ai-audit/HANDOFF-CAO-DESYNC-AGENT.md целиком и комплект desync_v3
(REPORT.md, PROMPT-CODE-CHANGES.md) из /tmp/arena-coding-uploads/; если файлов нет —
попроси владельца приложить заново, по памяти не работать.
Выполни проверки из §7 handoff и доложи, что сошлось/не сошлось. Код не трогать до отчёта.
Первый приоритет: владелец приложит лог партии, где ИИ отключён насовсем (контрольная
партия) — разобрать его инструментами SCD (desync_scan.py, desync_verdict.py, modfinger.py
из клона Supreme-Commander-Domain) и доложить: был ли десинк без AI-активности и с каким
набором модов. Помни: v65 (5130bff) — попытка фикса десинка (Z0 + Z6 ядро), В ИГРЕ НЕ
ПРОВЕРЕНА — никаких «исправлено»; в игре не проверялась ни одна зона.
Статус: ветка arena/188623f4-campaign-ai-overhaul (tip = handoff поверх релиза v65 5130bffc), main @ e4ace8fc.
PR не открывать; reset --hard по грязному дереву запрещён; публикованные зипы не править;
пуш в SCD/PSG и мерж параллельных линий — только владелец; Z6a/Z6b, Report wiring,
Z3-порт (v74), Z8/Z9, Z10, Z11, CI-workflow CAO — по §5 handoff, в этом порядке.
```
