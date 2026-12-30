# Хронология ошибки «Revenge повторяется в настройках лобби» (v33–v64)

Дата: 2026-12-30. Вопрос владельца: «отследи по предыдущим версиям, как менялась эта
ошибка; такое уже случалось — определи достоверно, в какой версии было, в какой
исправили». Ответ построен на трёх независимых источниках, каждый проверяем:

1. **Опубликованные архивы** `downloads/Campaign_AI_Overhaul-v33.zip … v64.zip`
   (байт-заморожены) — разбор каждого: что реально поставлялось
   (`coop-ai-audit/tools/analyze_lobby_options_timeline.py`, таблица ниже).
2. **Git-история** — коммиты бампов `version` в `mod_info.lua` и коммит введения
   `CoopAttackPressureRevenge` (`git log -S`).
3. **Свидетельства владельца** — `evidence/lobby-duplicate-revenge-{1,2}.png`,
   лог v55 `game_238023_28344434` (вне репо, факты пересказаны в HANDOFF).

## Короткий ответ

| Вопрос | Ответ | Основание |
| --- | --- | --- |
| В какой версии появилась опция | **v53** (коммит `d8d0d5d6` «v53: revenge limits…»); в v50–v52 её нет | архивы v33–v50 без неё, blobs v51/v52 без неё, v53 — первая публикация с ней |
| В какой версии появился симптом дублей | **окно v53–v55** (первый скриншот владельца после v54/v55; в релизе v54 «duplicate-option fix» уже значился) | скриншот 1, Changelog v54 |
| Сколько версий симптом держался | **v54–v60** (второй скриншот после v60: 4 строки; при этом опции применялись в игре — лог v55) | скриншот 2, HANDOFF |
| Поставлял ли мод дубли в данных | **Никогда**: во всех 27 архивах ровно 1 запись Revenge, 0 дублей ключей, 0 бесключевых строк | таблица ниже |
| В какой версии «исправили» | Попытки: **v54** (маркеры), **v59** (три хранилища), **v61** (идемпотентная вставка в сток), **v63** (дедуп стока, строковые ключи), **v64** (оба слоя + аудит-строки). Игровое подтверждение есть **только_pending у v64** | Changelog, скриншот 2 после v60 опровергает v54–v60 |
| Случалось ли такое раньше | В данных мода — нет. Похожий паттерн «фича v53 → побочный баг → серия фикс-релизов» был с диагностика­ми: лаг/краш v53/v55 → исправлен в v57 (dead-guard) и v58 (один trace-переключатель) | Changelog v57/v58 |

## Выводы по версиям (детально)

- **v33–v50** (архивы есть; даты в shallow-клоне недоступны): опций без Revenge;
  список рос 16 → 21 (v37, rework families) → 23 (v47) → 25 (v53 нет — 25 с v53).
- **v51, v52** (архивов нет; blobs из git `bf40f1df`, `0cb4233f`): Revenge ещё нет
  (0 определений). v52 — локальный тест-билд, публичного архива не было (Changelog v53).
- **v53** (`d8d0d5d6`, 2026-12-30): введена `CAIO:OPT Revenge batches per lost attack
  squad` (default=1, 11 значений, у всех значений есть text — форма корректная с первого
  дня). Список: 25 опций, дубли ключей отсутствуют. В этот же день началась серия
  релизов-фиксов.
- **v54** (`aede9d64`): первая попытка исправления дублей — «register only once per UI
  session» (маркер на стоковом модуле). Симптом у владельца после v54/v55: 7 строк.
- **v55–v57**: симптом сохраняется; параллельно фиксятся другие последствия v53
  (v56 — детерминированные отряды «actually form now», v57 — air-trace dead-guard).
- **v58** (`77bea01d`): 7 debug-опций удалены (один `CAIO:DEBUG Trace mode`) — список
  25 → **18**; это НЕ фикс дублей, но объясняет разницу в длине списка между
  скриншотами.
- **v59** (`55fc5b93`): «fixed harder» — проверка трёх хранилищ (ключ в стоке, маркеры
  модулей под обоими написаниями пути, глобал/ScenarioInfo).
- **v60** (`a82bb80`): fail-safe warn-once; опции не тронуты. **Симптом остался:
  скриншот владельца после v60 — 4 строки.**
- **v61** (`9fc494e2`): идемпотентная по данным регистрация — вставка в стоковый
  `AIOpts` обоих написаний + возврат `{}`.
- **v62** (`4244f0e7`): опции не тронуты (патрульная ротация).
- **v63** (`c49d3aa6`): нормализация стокового списка (первый wins, строковые ключи) +
  «Поправка v63» (честно: игрового подтверждения нет).
- **v64** (`f5a2225`): доказанный разбор исходника (рендер без дедупа в
  `RefreshOptionDisplayData` и `RefreshOptions`, отрисовка внутри стокового тела) →
  два слоя: нормализатор любых ключей + бесключевых стразов, аудит-строки
  `[CAIO_LOBBY]`; два новых UI-хука дедупят рисуемые списки на gate отрисовки
  (`[CAIO_HOOK]`). Игровое подтверждение — единственный открытый пункт.

## Почему «в какой исправили» нельзя назвать до v64

Симптом рисует UI сборки владельца (стоковые `lobby.lua`/`mapselect.lua` рисуют
недедуплицированное объединение источников). Модовые данные каждой версии чисты
(таблица), поэтому «исправление» могло работать только через нормализацию источников
или gate отрисовки — и каждая попытка до v64 покрывала не всё (доказано стабом:
v62 оставляет 5 строк в загрязнённом списке; скриншот 2 опровергает v54–v60; разбор
исходника опровергает достаточность v63 для рисуемого списка). **Единственная версия,
покрывающая оба доказанных слоя, — v64; её игровое подтверждение — лог/скриншот
владельца** (`[CAIO_LOBBY] registered: caio_keys=18/18`, `[CAIO_HOOK] dup_removed=…`).

Если и на v64 строки дублируются: прислать игровой лог (в нём будут строки
`[CAIO_LOBBY] …` и `[CAIO_HOOK] …` с уровнем и числом удалений) + скриншот — по ним
однозначно определяется, какой источник всё ещё дублирует (стоковый список / список
карты / список лобби).

## Разбор всех публикаций (машинный, tools/analyze_lobby_options_timeline.py)

# Revenge option timeline across published releases

| rel | options file | Revenge defs (source) | shipped list: entries | Revenge entries | dup keys | keyless | markers | UI hooks | Revenge refs (all lua) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v33 | 1 | 0 | 16 | 0 | - | 0 | - | - | 0 |
| v34 | 1 | 0 | 16 | 0 | - | 0 | - | - | 0 |
| v35 | 1 | 0 | 16 | 0 | - | 0 | - | - | 0 |
| v36 | 1 | 0 | 16 | 0 | - | 0 | - | - | 0 |
| v37 | 1 | 0 | 21 | 0 | - | 0 | - | - | 0 |
| v38 | 1 | 0 | 21 | 0 | - | 0 | - | - | 0 |
| v39 | 1 | 0 | 21 | 0 | - | 0 | - | - | 0 |
| v40 | 1 | 0 | 21 | 0 | - | 0 | - | - | 0 |
| v41 | 1 | 0 | 21 | 0 | - | 0 | - | - | 0 |
| v42 | 1 | 0 | 21 | 0 | - | 0 | - | - | 0 |
| v43 | 1 | 0 | 21 | 0 | - | 0 | - | - | 0 |
| v47 | 1 | 0 | 23 | 0 | - | 0 | - | - | 0 |
| v48 | 1 | 0 | 23 | 0 | - | 0 | - | - | 0 |
| v49 | 1 | 0 | 23 | 0 | - | 0 | - | - | 0 |
| v50 | 1 | 0 | 23 | 0 | - | 0 | - | - | 0 |
| v51 | 7 | 0 | 23 | 0 | - | 0 | - | - | 0 |
| v52 | 7 | 0 | 23 | 0 | - | 0 | - | - | 0 |
| v53 | 1 | 1 | 25 | 1 default=1 values=11 text=y/vt=n | - | 0 | - | - | 3 |
| v54 | 1 | 1 | 25 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker | - | 3 |
| v55 | 1 | 1 | 25 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker | - | 3 |
| v56 | 1 | 1 | 25 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker | - | 3 |
| v57 | 1 | 1 | 25 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker | - | 3 |
| v58 | 1 | 1 | 18 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker | - | 3 |
| v59 | 1 | 1 | 18 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker | - | 3 |
| v60 | 1 | 1 | 18 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker | - | 3 |
| v61 | 1 | 1 | 18 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker,stock-insert | - | 3 |
| v62 | 1 | 1 | 18 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker,stock-insert | - | 3 |
| v63 | 1 | 1 | 18 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker,stock-insert,dedupeStockOpts | - | 3 |
| v64 | 1 | 1 | 18 | 1 default=1 values=11 text=y/vt=n | - | 0 | session-marker,stock-insert,dedupeStockOpts,anyKeyIdentity,audit-lines | yes | 3 |

## Release dates (mod_info version bumps in git)

- v50: first commit with version=50: d49f63132c (2026-12-15)
- v51: first commit with version=51: bf40f1df61 (2026-12-30)
- v52: first commit with version=52: 0cb4233f18 (2026-12-30)
- v53: first commit with version=53: d8d0d5d62b (2026-12-30)
- v54: first commit with version=54: aede9d640d (2026-12-30)
- v55: first commit with version=55: 2120d06ede (2026-12-30)
- v56: first commit with version=56: daad2b798b (2026-12-30)
- v57: first commit with version=57: e2af12b49e (2026-12-30)
- v58: first commit with version=58: 77bea01d00 (2026-12-30)
- v59: first commit with version=59: 55fc5b93ea (2026-12-30)
- v60: first commit with version=60: a82bb800f0 (2026-12-30)
- v61: first commit with version=61: 9fc494e201 (2026-12-30)
- v62: first commit with version=62: 4244f0e750 (2026-12-30)
- v63: first commit with version=63: c49d3aa6dc (2026-12-30)
- v64: first commit with version=64: f5a22255fa (2026-12-30)

## Notes

- v53: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v54: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v55: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v56: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v57: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v58: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v59: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v60: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v61: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v62: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v63: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
- v64: first Revenge entry label='CAIO:OPT Revenge batches per lost attack squad'
