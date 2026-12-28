# v33 — folder renamed to Campaign_AI_Overhaul

[Скачать Campaign_AI_Overhaul-v33.zip](../downloads/Campaign_AI_Overhaul-v33.zip)

В архиве одна корневая папка: **`Campaign_AI_Overhaul/`**, сразу с `mod_info.lua` внутри.

- Версия по-прежнему **33**, UID `coop_ai_mod_v21` сохранён.
- Размер: **189 508 B**.
- SHA-256: `e317d327b31485468a490b3a9b76aa54ce8816b2a6ba4f591e70c862b364c1aa`.
- Это только переупаковка опубликованного v33: относительные пути и **всё содержимое файлов побайтово прежние**. Игровая логика, настройки и credits не менялись.

## Установка

1. Закрыть игру.
2. **Удалить прежнюю папку этого мода** (`Coop_AI_Mod` / прежнее имя coop_ai), а не просто распаковать новый архив рядом. Если уже есть `Campaign_AI_Overhaul`, заменить её целиком.
3. Распаковать `Campaign_AI_Overhaul` в sim-mods directory без дополнительного уровня вложенности.
4. Не включать две копии: у них одинаковый UID. Всем участникам одинаковый пакет; для проверки исправлений v33 начать новую игру.

Lua не содержит жёстких путей к старой папке. Собственные модули обнаруживаются по сохранённому UID и `mod.location`; hooks сохраняют прежние относительные пути. Переименование не является игровым тестом — FAF/install/mod stacking/multiplayer агент не запускал.

[Поведение, настройки и границы v33](STRUCTUREUPGRADE1.1-TEST.md) остаются прежними. Старая инструкция внутри этого отчёта описывает исходную упаковку; для нового ZIP использовать порядок установки выше.

## Проверки и сборка

- **6/6 packaging tests PASS**, включая единственный root, неизменность каждого файла, UID/version/credits, отсутствие старых hardcoded Lua paths, воспроизводимость и SHA gate.
- Полный repository suite: **270/270 PASS**, без skips.
- [Вывод](evidence/campaign-folder-tests.txt), [manifest](evidence/campaign-folder-archive-manifest.json).

```sh
python campaign-ai-overhaul-audit/tools/repack_campaign_folder.py
```

Сборщик принимает только точный прежний v33 ZIP с проверкой SHA. Старый архив и исторические builders не перезаписаны. Source directory `Coop_AI_Mod` в checkout пока оставлена для существующей цепочки source/archive tests; переименована именно установочная папка нового игрового ZIP. Следующие архивы с новым именем следует пропускать через этот этап упаковки, а не вручную zip всего source checkout.
