# CONDITIONAL1.0 — тест совместимости conditional build

Неофициальная тестовая сборка основана на ASSIST1.2, UID `coop_ai_mod_v21`. Повод — [лог игры 28242844](evidence/assist1.2-game-28242844.md): потоки обычных инженеров падали в `CanConditionalBuild` при обращении к отсутствующему `ConditionalBuildData`. В этой сборке все ссылки в hook перенесены на `ConditionalBuildManager` exact FAF f643861, корректные методы вызываются с `self`: выбор, запуск, `OnUnitConstructionStarted`, assist, завершение, reset и сохранение ссылки на юнит. Retry, KeepAlive, лимит помощников проекта, lock и порядок callbacks не намеренно переписаны. Существующий upstream death callback использует тот же manager.

Изменение обязательно действует независимо от экспериментального лимита assist; само поведение ASSIST1.2 и lobby defaults не менялись. Retirement по-прежнему выключен; ни replacement, ни adaptive attack pressure, ни новая инженерная миграция не подключены. Транспорт, cap, производство, permanent quota и действующие планы не изменялись. Данные старых сохранений и отличные от f643861 реализации manager не проверены.

## Изолированная проверка

67/67 Python/Lupa probes PASS с локальным exact FAF f643861, включая 6 новых проверок реального hook-кода с настоящим исходником класса `ConditionalBuildManager`: выбор/начало/завершение, assist, KeepAlive/death lock, Retry и отказ, незавершённый проект, количество, FAF death callback, отсутствие старого поля. Точечная Lua 5.0 syntax-проверка изменённого hook прошла. Пробы используют stubs и адаптацию LuaPlus iteration, не моделируют FAF runtime, движок, все callback races, save/load, multiplayer или desync. Реального теста CONDITIONAL1.0 пока нет.

## Предлагаемый тест

1. Заменить предыдущую папку копией из `downloads/Campaign_AI_Overhaul-conditional1.0-test.zip`: UID одинаков, две копии рядом не оставлять, всем клиентам те же файлы. Начать новую игру — не загружать старое сохранение для проверки.
2. Повторить Overlord, сложность 3 и ту же конфигурацию, что в 28242844, с diagnostics Enabled. Для максимально сравнимого первого теста оставить `Experimental construction assist limit = Two` как последнее отправленное значение прошлого матча. Не включать иные новые опции. Если нужна изоляция именно лимита, позже отдельным тестом Disabled; в обеих версиях условное строительство активно.
3. После перехода ко второй стадии проверить Флетчера, серафимов M2 и, для сравнения, Ризу и стартовую базу. Нужны моменты появления/распределения инженеров, фактические строительство/ассист, conditional-проект от начала до завершения; по возможности отдельно смерть проекта/инженера и Retry/KeepAlive. Не выводить успех только по отсутствию сообщения об ошибке или по одному скриншоту.
4. В логе проверить `revision=conditional1.0`, отсутствие `CanConditionalBuild ... Attempt to set attribute 'Index' on nil`, другие sim errors, события формирования, `engineers/engineer_target`, `permanent_current/target`, строительство. Если ошибка снова возникла — остановить тест и сохранить полный лог. Передать replay ID и полный лог; это остаётся тестом, а не доказательством отсутствия всех проблем.

Изучение будущих template/переводов — [ENGINEER-STAFF-AND-TEMPLATES.md](ENGINEER-STAFF-AND-TEMPLATES.md).
