# CREDITS1.0 (v36) — автор и fork-описание

Экспериментальная тестовая сборка поверх v35. **Только metadata, логика игры байт-в-байт как в v35.**

- `author = "MacJoystick"` — в лобби теперь «created by MacJoystick».
- Описание начинается с «Fork of the original Coop AI Adjustments by Dhomie42. » и продолжает прежний текст; все credits сохранены (Dhomie42, power526 (Discord) / MacJoystick (FAF), AI assistance).
- UID `campaign_ai_overhaul_v34` и version **36**.

## Установка

[`Campaign_AI_Overhaul-v36.zip`](../downloads/Campaign_AI_Overhaul-v36.zip) (SHA256 `707a813bf6213185ade147aa6b002ea76bc69bf9e7c0da90217dfe68a9b69b1f`), папка `Campaign_AI_Overhaul/`, заменить целиком. Прежние копии (оригинал Dhomie и сборки до v35) удалить вручную — UID у всех свой.

## Доказательная база

297 изолированных проб PASS (18 env-skip). Архив собирается только из опубликованного v35 двумя отсмотренными записями: [tools/build_credits_archive.py](tools/build_credits_archive.py), манифест: [evidence/credits-archive-manifest.json](evidence/credits-archive-manifest.json). Тесты гарантируют: ровно 2 изменённые записи (mod_info, Changelog), игровая логика не тронута, архивы v30–v35 неизменны, credits не потеряны.
