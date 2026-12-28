# UIDCLEANUP1.0 — v40 (тестовая сборка)

Одна правка: UID мода перестаёт нести номер версии —
`campaign_ai_overhaul_v34` → `campaign_ai_overhaul`. Игровая логика внутри v40
побайтово совпадает с v39.

Артефакт: `downloads/Campaign_AI_Overhaul-v40.zip`
(195 041 B, SHA-256 `4e7d1498b81557a88964a7175242c71e49ff9ed17871ae1eb6f08e18be5119ea`).
Папка установки `Campaign_AI_Overhaul` и поле `name` не менялись, `version = 40`.
Опубликованные v30-v39 побайтово не изменяются (SHA v37/v38/v39 перепроверяются
в тестах).

## 1. Зачем

Идентификатор был привязан к релизу: `campaign_ai_overhaul_v34` появился в v35
как «независимый от coop_ai_mod_v21 UID», но сохранил номер версии. Из-за этого
любая проверка «свой ли это мод» в коде зависела от исторической версии, и
идентификатор пришлось бы менять при каждом переименовании релиза. Теперь в UID
нет версии: `campaign_ai_overhaul`.

## 2. Что изменено

| Место | Было | Стало |
| --- | --- | --- |
| `mod_info.lua` | `uid = "campaign_ai_overhaul_v34"`, `version = 39` | `uid = "campaign_ai_overhaul"`, `version = 40` |
| Самопоиск через `__active_mods` | `mod.uid == 'campaign_ai_overhaul_v34'` | `mod.uid == 'campaign_ai_overhaul'` |

Самопоиск — 17 модулей и 20 сравнений (`hook/lua/AI/OpAI/BaseManager.lua`,
`BaseManagerPlatoonThreads.lua`, `campaign-ai.lua`, `SimObjectives.lua`,
`editor/BaseManagerBuildConditions.lua`, `sim/units/FactoryUnit.lua`,
`sim/units/StructureUnit.lua`, `AttackManager.lua`, файлы `*_EditorFunctions.lua`,
`lua/Coop*.lua` и `lua/AI/LobbyOptions/LobbyOptions.lua`). Сборщик заменяет UID
побайтово и проверяет, что каждая правка сокращает файл ровно на длину суффикса
`_v34` за каждое вхождение — то есть изменён идентификатор и ничего больше.

Старый UID остался только там, где он и должен быть: `conflicts =
{ "coop_ai_mod_v21" }` называет оригинальный мод Dhomie42, а исторические
секции changelog сохраняют свой текст.

## 3. Порядок обновления

Клиент FAF различает моды по UID, поэтому v39 и v40 — разные моды, хотя папка
установки у них одна (`Campaign_AI_Overhaul`). При обновлении удалите старую
папку вручную перед установкой v40, иначе в менеджере модов могут оказаться две
копии с разными UID и включёнными одновременно. Шаг описан и в changelog.

## 4. Проверки

- `python -m pytest campaign-ai-overhaul-audit/tests -q` → **313 passed, 18 skipped**
  (18 skips — отсутствующая в этой среде замороженная игровая подложка, как и раньше).
- Новый `tests/test_uidcleanup_archive.py` (7 тестов): guard базового SHA,
  неизменность v39, «изменён только идентификатор», отсутствие версионного UID в
  поставляемом коде, метаданные + все 20 самопоисков, воспроизводимость и
  манифест, секция changelog.
- Сборщик `tools/build_uidcleanup_archive.py` пишет
  `evidence/uidcleanup-archive-manifest.json` (SHA всех записей до/после).

## 5. Историческая дисциплина

Тесты на смену UID вскрыли, что часть исторических сборщиков читала живое дерево
`Coop_AI_Mod/` и потому переставала быть воспроизводимой после каждой следующей
правки. Это исправлено: входы релиза теперь заморожены фикстурами, и ни один
исторический архив не пересобирается из текущих файлов.

- `build_options_archive.py` (v37) — все 15 входов из
  `tests/fixtures/releases/v37/`;
- `build_vaultdesc_archive.py` (v39) — `mod_info.lua`, `Changelog.md` и
  `lua/CoopStructureAutoUpgrade.lua` из `tests/fixtures/releases/v39/`;
- `build_structure_upgrade_archive.py` (v32) — секция changelog из
  `tests/fixtures/releases/v32/ChangelogSection.md`;
- `build_uidcleanup_archive.py` (v40) — `mod_info.lua` и `Changelog.md` из
  `tests/fixtures/releases/v40/`.

Результат проверяется побайтово: пересборка v37, v39 и v40 даёт ровно те SHA,
что лежат в `downloads/`.

## 6. Ограничения

- Игровой прогон v40 не выполнялся: проверка выполнена на stubs и на архивах.
- Клиентская сторона не проверялась: занято ли имя/UID `campaign_ai_overhaul`
  другим содержимым в Vault, можно увидеть только в клиенте.
- Смена UID не влияет на совместимость с миссиями и на десинхроны; в
  многопользовательской игре версия мода должна совпадать у всех игроков, как и
  раньше.
