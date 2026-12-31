# HANDOFF: CAO v73 — отчёт, TODO-реестр, состояние базы

Дата: 2026-12-31. Ветка: `arena/983c7b3c-campaign-ai-overhaul`, tip `3bcc0b5`.
Последний релиз: **v73** (`fcfea30`) — чистая база после вырезания механики
attack pressure / revenge. Этот документ: (§1) отчёт о проделанной работе
сессии v65→v73, (§2–3) что есть / чего нет в базе, (§4) TODO-реестр с
источниками («с моих слов» / «с логов» / «по коду»), (§5) handoff по среде
и сборке, (§6) следующие шаги.

Связанные документы: `PRESSURE-REVENGE-REVERSE-SCAN.md` (намерение vs
достигнутая логика, разрывы R1–R9), `COOP-ATTACK-PRESSURE-REVENGE-MAP.md`
(карта связей удалённой механики в дереве v71), `HANDOFF-CAO-DESYNC-AGENT.md`
(предыдущий handoff, desync-сессия).

## 1. Отчёт о проделанной работе (сессия v65 → v73)

| Релиз | Что сделано | Корень / источник |
|---|---|---|
| v65 | База входа: desync-скан (0 находок, 21 allowlisted), handoff desync_v3 | Логи/реплей 28349583: десинков нет, один клиент |
| v66 | Лобби-фикс слоя A: `canonicalByIdentity`, `rowValuesUsable`, расширенный `dedupeStockOpts` (дедуп по ключу при регистрации) | Симуляция легаси-лобби FAF `f643861` воспроизвела дубли опций |
| v67 | Dialog-time cleaner: обёртка `RefreshOptions` в mapselect + аудит `dialog-time normalized` | Лог 28349901: регистрация чистая 18/18, а в диалоге 7 пустых строк Revenge (pollution после регистрации) |
| v68 | Фикс «ИИ не производит юнитов»: `CoopRandom` переведён с return-таблицы на env-globals (`Int/OfArray/Report`) — движок отбрасывает return чанка (E-2); `SafeTick` через `rawget(_G,…)`; длина массива через ipairs (E-47) | Лог 28349583: `OfArray` nil ×2 из `campaign-ai.lua:2445`, `COOP_RNG`=0 |
| v69 | Фикс чёрного экрана лобби: bare `...` в обёртке cleaner'а — parse error Lua 5.0 → чанк не грузится → `AIOpts=nil` → коллектор умирает. Заменён явным параметром `skipRefresh` + статический запрет в тестах. Парс стоковой Lua 5.0: 69/70 → 70/70 | Аудит S1–S15; скриншоты владельца подтвердили: лобби открывается |
| v70 | Label-pass в дедупе (дубли под **чужими** ключами с нашим canonical label и негодными values удаляются; пригодная чужая строка не трогается) + диагностика cleaner'а (`mapselect cleaner installed`, `revenge_label_keys`) | Лог 28349970: 70× `StringFormat nil` (`LOCF(nil)`) из mapselect |
| v71 | Унификация мщения: один источник правды в `CAIOResolve` (поле пресета `CoopAttackPressureRevenge`, `Apply()` перезаписывает опцию, `Boost()` — единственный ридер, дубль-таблица читателя и мёртвый side-channel удалены) | Диагноз владельца «кривой вырез» подтверждён: обе стороны запинены тестами по отдельности |
| — | Карта механики (`COOP-ATTACK-PRESSURE-REVENGE-MAP.md`, `1d50c6a`): все связи двух опций, точка регистрации, 4 точки перехода pressure→revenge, карта переменных, костыли K1–K12, предложение унификации | Запрос владельца по скриншоту диалога (image-5) |
| — | Ревёрс-скан (`PRESSURE-REVENGE-REVERSE-SCAN.md`, `c684179`): намерение vs достигнутая логика, разрывы R1–R9, минимум реконструкции | Запрос владельца «по логике, не по фактам» |
| v72 | Механика вырезана целиком (`577e851`): модуль, обе опции, поля пресетов+`Boost()`, хуки AttackManager/OpAI-local возвращены к стоку, детерминированные отряды отвязаны от scope, прототипы вынесены из zip в `coop-ai-audit/prototypes/`. 12 изменённых + 3 удалённые записи vs v71 (73→70 записей в архиве) | Решение владельца: «вырежи всю механику, создай базу, от неё реконструируем» |
| — | Проверка происхождения `CoopAttackPressure`: **не Dhomie, а форк** (см. §4, T5) | Вопрос владельца; граница по зипам в `downloads/` |
| v73 | Re-issue базы v72 под новым UID (`fcfea30`): байт-в-байт контент v72, двинулись только Changelog и mod_info | Запрос владельца «+1 от самой свежей» |
| — | `AGENTS.md` (`3bcc0b5`): правило «никогда не выкладывать архив из воркспейса Arena при живом GitHub-коннекте — только ссылкой с репозитория» | Запрос владельца |

## 2. Что есть в базе v73

- **Релиз:** `downloads/Campaign_AI_Overhaul-v73.zip` — 265 942 байта, 70 записей,
  sha256 `d471ae3eab2b11aec8325cc71b9e8a49b309e028a7095896b261924097e9dd36`;
  uid `campaign_ai_overhaul_73`, version 73. Манифест `evidence/v73-archive-manifest.json`,
  билдер `tools/build_v73_archive.py`, гейты `tests/test_v73_archive.py`.
- **16 лобби-опций** (ключ / default-индекс): `CAIODifficulty` 1, `CoopFactoryAutoUpgrade` 2,
  `CoopStructureAutoUpgrade` 2, `CoopEngineerMinimum` 5, `CoopFactoryEngineerAssist` 3,
  `CoopBonusConstructionGuard` 2, `CoopEngineerPoolFirst` 1, `CoopAssistHandoffLimit` 1,
  `CoopBaseReclaim` 2, `CampaignAICheat` 1, `CampaignAINukes` 1, `CampaignCheatMult` 1,
  `CampaignBuildPower` 1, `EngineerBuildDelay` 1, `CAIOLogLevel` 2, `CAIOTraceMode` 1.
- **Пресеты сложности** (`CAIOResolve`): 4 поля (EngineerMinimum / FactoryEngineerAssist /
  StructureAutoUpgrade / FactoryAutoUpgrade), Easy 2/0/1/1, Medium 4/1/2/1, Hard 6/3/2/2,
  Ultrahard 6/8/2/2; Custom — no-op; `Apply()` идемпотентен. Значения 1 у *AutoUpgrade
  в пресетах = «выключено» (читатели требуют ровно 2).
- **Лобби-ремонт v66–v70 жив:** регистрация без дублей (fail-safe v60: `AIOpts` всегда
  валиден, чужие записи под `pcall`), dialog-time cleaner, label-pass, парс Lua 5.0.
  Удалена только Revenge-специфичная диагностика cleaner'а (вместе с опцией).
- **Диспетчеризация — сток:** AttackManager-хук без PrepareBatch/BatchFormed/observer/revenge;
  OpAI child-count хуки и GenerateNaval — стоковые условия; у шести хуков удалены
  ставшие мёртвыми резолверы сам-мода. Z0-хелпер остался в 11 файлах (пин в
  `test_desync_z0_selfmod.py` обновлён 18→11).
- **CoopDeterministicSquads** без pressure-связок (гейт VariantSelected, `IsTarget`-фильтр
  и регистрация наблюдателей удалены; `ResolveMasterName`/`MASTER_TOKENS` удалены как осиротевшие).
- **Проверки на v73:** Lua 5.0 parse — 67/67 файлов; nondet_scan — 0 находок, 20 allowlisted;
  архивные тесты v73/v72 + лобби-регистрация — зелёные; дифф полного pytest против v71
  (worktree) показал ровно 1 новую пиновую правку (Z0 18→11), остальное — предсуществующий легаси.

## 3. Чего нет (вырезано в v72, восстановлению подлежит только реконструкцией)

- Модуль `lua/CoopAttackPressure.lua` (наблюдатель когорт, очередь пачек, revenge).
- Опции `CoopAttackPressure` (scope 1–4) и `CoopAttackPressureRevenge` (счётчик 0–10),
  поля пресетов под них, ридер `Boost()`.
- Revenge-диагностика cleaner'а (`revenge_label_keys`, снимок `dialog-time first pass`).
- Прототипы в shipped-дереве: `CoopRevengePolicy.lua` / `CoopRevengeBuilder.lua`
  (переехали в `coop-ai-audit/prototypes/`, в zip не пакуются; тест политики перетаргетен туда).
- Тест `test_revenge_dispatch.py` (удалён вместе с механикой).
Полная карта удалённого — `COOP-ATTACK-PRESSURE-REVENGE-MAP.md`; разрывы для
реконструкции — `PRESSURE-REVENGE-REVERSE-SCAN.md` §3/§5.

## 4. TODO-реестр по последней версии

Колонка «Источник»: **В** — с ваших слов (владелец), **Л** — с логов/реплеев,
**К** — по коду/артефактам репозитория.

### Подтверждения в игре (не закрыты, проверяются одним запуском v73)

| # | Пункт | Источник | Критерий закрытия |
|---|---|---|---|
| T1 | Лобби открывается (нет чёрного экрана), диалог без pressure/revenge опций, всего 16 CAIO-опций ×1, в логе `registered: caio_keys=16/16` и `mapselect cleaner installed` | Л (28349970: `StringFormat`×70), В (скриншоты v69: «диалог открывается, Revenge пусто») | Лог партии на v73 + скриншот диалога |
| T2 | ИИ-базы производят юнитов (фикс CoopRandom v68) | Л (28349583: `OfArray` nil, `COOP_RNG`=0; 28349901) | В логе нет OfArray-ошибок; фабрики реально строят; `[COOP_RNG]` не обязан (Report без вызовов — честный TODO зоны Z6) |
| T3 | Дублей опций в диалоге нет (label-pass v70) | Л (28349970), В (скриншоты дублей) | Каждая опция один раз с непустым значением; нет пустых строк; при pollution — `label_dup_removed>0` |

### Дизайн и код

| # | Пункт | Источник | Критерий закрытия |
|---|---|---|---|
| T4 | **Реконструкция механики единым механизмом от базы v73** (решение владельца). Подзадачи по ревёрс-скану: R1 срок жизни/приоритет revenge-задачи (не висит бессрочно); R2 тир — требование, а не преференс, либо осознанный фолбэк; R3 не перекраивать стоковые пачки после взведения («только revenge» по духу); R4 scope и count — единая нормализация (`tonumber`+clamp/whitelist у обеих); R5 устойчивость подтверждения полной потери (пополнение когорты не убивает наблюдение); R6 без связки с детерминированными отрядами; R7 один рычаг (квота детей XOR лимит задач, не произведение); R8 видимость событий при CAIO:LOG=Compact; R9 без мёртвых прототипов в shipped-дереве | В («унифицируй бесобразие», «вырежи… будем реконструировать») | Новый релиз с механикой одним путём (лобби → Apply → ридеры → наблюдение → очередь → сток-диспетч → атакмув), тесты сквозным пином «пресет → живой читатель», обновление MAP/REVERSE-SCAN статусов |
| T5 | Происхождение `CoopAttackPressure` — **закрыто**: форк, не Dhomie. Доказательство по репо: 23 зипа версии 21 (uid `coop_ai_mod_v21`) в `downloads/` не содержат ни модуля, ни ключа опции; впервые — форк v30 baseline («Experimental…TEST ONLY»), дальше v37 (привязка к сложности) и v53 (revenge) форковыми релизами. Git-история сквошена (1 коммит) — блейм недоступен | К (артефакты репо) | Остаток (низкий приоритет): pristine v21 с FAF Vault — сверить локально у владельца одним гре­пом `CoopAttackPressure` по дереву v21 |
| T6 | Легаси-тесты вне базы: 5 файлов не коллектятся (`Coop_AI_Mod/…` пути), `test_attack_lifecycle` — 10 предсуществующих падений, полный прогон — 115 FAILED/ERROR как на v71 (доказано worktree-диффом) | К | Только если будут чинить легаси; к базе v73 отношения не имеет |
| T7 | Двухклиентский desync-прогон: 2 клиента, 15+ мин, нет `Inconsistent mod order lists`, нет лишних WARN про копии мода, одинаковое Random-поведение | Л/В (протокол handoff desync_v3) | Лог двух клиентов без десинков; в 28349583 десинков не было, но клиент был один |
| T8 | После реконструкции: снять статусы в MAP/REVERSE-SCAN, Changelog релиза, пины «пресет→читатель» в тестах | К | Документы не врут про текущее дерево |

## 5. Handoff: среда, сборка, грабли

- **Ветка/коммиты:** `arena/983c7b3c-campaign-ai-overhaul`, цепь после v71:
  `65084d5` (v71) → `1d50c6a` (MAP) → `c684179` (REVERSE-SCAN) → `577e851` (v72) →
  `fcfea30` (v73) → `3bcc0b5` (AGENTS.md). База ветки `e4ace8f`; история до неё сквошена в 1 коммит.
- **Сборка релиза:** bump `mod_info.lua` (uid `campaign_ai_overhaul_NN`, version NN) →
  блок сверху Changelog → клон `tools/build_v(fN)_archive.py` (baseline = прошлый зип,
  manifest в `evidence/`) → клон теста архива с точными `CHANGED`/`REMOVED` списками →
  собрать, прогнать архивные тесты, коммит+пуш. Архив владельцу — **ссылкой с репозитория**
  (`AGENTS.md`), не презентацией воркспейс-файла.
- **Тесты:** нужен pytest+lupa. В свежей песочнице могут отсутствовать:
  `python3 -m pip install --target /tmp/pylibs pytest lupa` + `PYTHONPATH=/tmp/pylibs`.
  Таргетный набор: `test_lobby_option_registration`, `test_options_archive`,
  `test_lua50_compat`, `test_ui_hook_dedupe`, `test_revenge_policy`, `test_desync_z0_selfmod`,
  архивы v72/v73. Полный прогон: игнорировать 5 uncollectable (см. T6), ожидать те же
  115 legacy FAILED/ERROR, что на v71.
- **Lua 5.0 parse:** `/tmp/lua50bin -e 'loadfile(…)'` по всем `*.lua` (67/67 на v73);
  bare `...` как выражение запрещён (parse error 5.0) — только явные параметры.
- **nondet_scan:** из корня репо:
  `python3 coop-ai-audit/tools/nondet_scan.py --allowlist coop-ai-audit/tools/nondet_allowlist.txt --fail-on=all`
  → `0 finding(s), 20 allowlisted`. Без `--allowlist` показывает 20 ложных «находок».
- **Грабля песочницы (была на v73):** между ходами HEAD может откатиться к `e4ace8f`
  при живом рабочем дереве (и пакеты pytest/lupa пропадают). Восстановление:
  `git fetch origin` → `git reset --soft origin/arena/983c7b3c-campaign-ai-overhaul` →
  `git reset` (mixed; рабочее дерево не трогается) → проверить, что status = только
  текущая дельта → коммит → пуш.
- **Порча файлов:** пакетные правки однажды внесли NUL-байты в LobbyOptions.lua —
  править по одной, после каждой `tr -cd '\000' | wc -c` = 0 + Lua 5.0 parse + `git diff` глазами.
- **Fail-safe v60 не ослаблять:** `AIOpts` всегда валиден, все записи в чужие таблицы
  только под `pcall`, синтаксис Lua 5.0-совместимый.

## 6. Следующие шаги

1. **Подтверждение v73 в игре** (T1–T3 одним заходом: лог + скриншот диалога).
2. **Реконструкция механики** (T4) от базы v73 по `PRESSURE-REVENGE-REVERSE-SCAN.md` §5 —
   единым путём, с закрытием R1–R9; релиз следующей версией (+1 от v73).
3. По желанию: двухклиентский desync-прогон (T7), сверка pristine v21 (T5), чистка легаси-тестов (T6).
