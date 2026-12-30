# Протокол тегов: полный словарь категорий юнитов FAF для blueprint-less отборов

Снято 2026-12-30 по исходным blueprint-ам `FAForever/fa` (develop):
606 юнитов (`units/*/*_unit.bp`), распарсены все `Categories`.
Итого **186 различных тегов**. Числа ниже — сколько юнитов несут тег.

## Принципы протокола

1. Выражение отбора = минимум тегов по осям **слой × тир × роль**:
   `LAND * MOBILE * TECH2 * TANK` и т.п. Фракция фильтруется отдельно
   (теги `UEF/AEON/CYBRAN/SERAPHIM`), а не встраивается в выражение.
2. Исключения — только через `- TAG`; дефолтное исключение для боевых
   классов — `EXPERIMENTAL`, где это нужно по смыслу (`- DIRECTFIRE` у флаков,
   `- TRANSPORTATION` у ганшипов, `- ANTIAIR` у торпедных бомбардировщиков).
3. Не использовать для отбора: `OVERLAY*` (UI-оверлеи оружия), `SORT*`
   (UI-сортировка), `SIZE*` (размер/след юнита), `SHOW*`, `SELECTABLE`,
   `SNIPEMODE`, `PRODUCT*` (только если нужен срез по аддонам), `BUILTBY*`
   (тир уже задан `TECHn`; исключения — транспорты).
4. **Тегов, которых не существует** (частые ловушки): `FIGHTER`, `GUNSHIP`,
   `SUBMARINE`, `SPY`, `TORPEDO`, `BUILTBYEXPERIMENTALSUB`. Истребитель
   определяется парой `ANTIAIR + HIGHALTAIR`, ганшип — `GROUNDATTACK`,
   подлодка — `SUBMERSIBLE`/`T1SUBMARINE`/`T2SUBMARINE`/`NUKESUB`.
5. Шаблон PBM в рантайме обязан содержать конкретный blueprint id
   (`PBMBuildNumFactories` зовёт `GetUnitBlueprint(squad[1])`), поэтому
   категория резолвится в id на этапе регистрации (см.
   DETERMINISTIC-SQUADS-SPEC.md), а не в момент формирования.

## Текущие классы модуля (CoopDeterministicSquads.CATS)

Проверены по bp: T2-танк (`TANK`, 7 юнитов: UEF×2, Aeon×2, Cybran×2,
Seraphim×1), T2-бот (`BOT`, UEF/Cybran/Seraphim; у Aeon T2-бота нет),
T2-флак (`ANTIAIR - DIRECTFIRE`, ×4 фракции), T2-миссайлка
(`INDIRECTFIRE - BOT`, ×4; в FAF миссайл-траки именно TECH2), T2-истребитель
(`ANTIAIR * HIGHALTAIR`, ×4), T2-ганшип (`GROUNDATTACK`; тег `TRANSPORTATION` у него есть — не исключать),
T2-бомбардировщик (`BOMBER * ANTINAVY`, ×4), T3-истребитель (`ASF`, ×4),
T3-бомбардировщик (`BOMBER`, TECH3), T3-ганшип, фригат (`FRIGATE` ×4),
подлодка (`SUBMERSIBLE`), дестроер (`DESTROYER` TECH2 ×4), крейсер
(`CRUISER` TECH2 ×4 — да, TECH2), батлшип (`BATTLESHIP` TECH3).

## Резервные классы протокола (проверены, в CATS добавлены, вариантов пока нет)

| Класс | Выражение | Совпадений по фракциям |
|---|---|---|
| T1 танк | `LAND * MOBILE * TECH1 * TANK` | UEF uel0201, Aeon ual0201, Seraphim xsl0201 (у Cybran T1 — бот) |
| T3 танк | `LAND * MOBILE * TECH3 * TANK` | Aeon dal0310 (дизраптор!), Seraphim xsl0303; у UEF/Cybran T3-«танки» — боты |
| T1 бот | `LAND * MOBILE * TECH1 * BOT` | ×7 (у Cybran ещё scout/ассалт-бот) |
| T3 бот | `LAND * MOBILE * TECH3 * BOT` | ×10, включая T3-флаки-боты — при боевом отборе добавлять `- ANTIAIR` |
| T1 флак | `LAND * MOBILE * TECH1 * ANTIAIR` | ×4 фракции |
| T3 флак | `LAND * MOBILE * TECH3 * ANTIAIR` | ×4 (все — боты delk/dalk/drlk/dslk) |
| T1 артиллерия | `LAND * MOBILE * TECH1 * ARTILLERY` | ×4 + дебажный uxl0021 |
| T3 артиллерия | `LAND * MOBILE * TECH3 * ARTILLERY` | ×4 фракции |
| T2 артиллерия (моб.) | — | **не существует**: мобильная T2-артиллерия — боты Hoplite/Mongoose (`BOT`, без `ARTILLERY`) |
| Моб. щит | `LAND * MOBILE * SHIELD` | UEF×2 (вкл. эксп. uel0401), Aeon, Seraphim |
| Моб. стелс-поле | `LAND * MOBILE * STEALTHFIELD` | Cybran url0306 (+эксп.) |
| T1 истребитель | `AIR * MOBILE * TECH1 * ANTIAIR * HIGHALTAIR` | ×4 |
| T1 бомбардировщик | `AIR * MOBILE * TECH1 * BOMBER - ANTINAVY` | ×4 |
| T1 ганшип | `AIR * MOBILE * TECH1 * GROUNDATTACK` | только Cybran xra0105 |
| T3 торп. бомбардировщик | `AIR * MOBILE * TECH3 * BOMBER * ANTINAVY` | только Aeon xaa0306 |
| T2 транспорт | `AIR * TRANSPORTATION * TECH2 - GROUNDATTACK` | ×4 (без `- GROUNDATTACK` цепляет ганшип uea0203!) |
| T1 транспорт | `AIR * TRANSPORTATION * TECH1 - GROUNDATTACK` | ×4 |
| Шпион T3 | `AIR * TECH3 * INTELLIGENCE` | ×4 (uea0302…) |
| Подл. T2-охотник | `NAVAL * MOBILE * T2SUBMARINE` | Aeon xas0204, Cybran xrs0204 |
| Подл. T3-охотник | `NAVAL * MOBILE * SUBMERSIBLE * TECH3 - NUKESUB` | Seraphim xss0304 |
| Нук-подлодка | `NAVAL * MOBILE * NUKESUB` | UEF/Aeon/Cybran |
| Авианосец | `NAVAL * MOBILE * CARRIER - EXPERIMENTAL` | UeF нет T3 (только эксп. ues0401); Aeon/Cybran/Seraphim T3 |
| Миссайл-шип | `NAVAL * MOBILE * TECH3 * BATTLESHIP * INDIRECTFIRE` | только Aeon xas0306 (несёт тег `BATTLESHIP`!) |
| AA-фрегат T1 (Aeon) | `NAVAL * MOBILE * TECH1 * ANTIAIR - FRIGATE` | uas0102 |
| Лёгкая лодка | `NAVAL * MOBILE * LIGHTBOAT` | UEF xes0102, Aeon uas0102 |
| Щит/стелс-катер | `NAVAL * MOBILE * SHIELD` / `* STEALTHFIELD` | UEF xes0205 / Cybran xrs0205 (`DEFENSIVEBOAT` — у обоих) |
| Амфибии (боевые) | `LAND * MOBILE * AMPHIBIOUS - ENGINEER - COMMAND` | танки/боты/артиллерия с `AMPHIBIOUS`; тег есть и у инженеров/ACU |

## Полный словарь тегов (186), сгруппировано

### Слой, мобильность, тир, статус
LAND (265) · AIR (80) · NAVAL (62) · MOBILE (198) · STRUCTURE (387) ·
HOVER (19) · AMPHIBIOUS (26) · SUBMERSIBLE (15) · CANLANDONWATER (1) ·
FAVORSWATER (1) · TECH1 (128) · TECH2 (141) · TECH3 (141) ·
EXPERIMENTAL (18) · COMMAND (4) · SUBCOMMANDER (4) · NEEDMOBILEBUILD (15)

### Оружие и роль (ядро отбора)
DIRECTFIRE (69) · INDIRECTFIRE (39) · ANTIAIR (50) · WEAKANTIAIR (14) ·
ANTINAVY (34) · WEAKANTINAVY (5) · ANTISUB (1 — только Aeon-дестроер) ·
ANTITORPEDO (18) · ANTIMISSILE (22) · ARTILLERY (21) · BOMBER (18) ·
STRATEGICBOMBER (4) · GROUNDATTACK (9) · ASF (4) · HIGHALTAIR (37) ·
HIGHPRIAIR (1 — Mercy) · TANK (12) · BOT (25) · SNIPER (3) · BOMB (2) ·
NUKE (9) · STRATEGIC (22) · SILO (29) · TACTICALMISSILEPLATFORM (4) ·
TARGETCHASER (2) · DUMMYGSRWEAPON (15 — маркер отсутствия настоящего оружия,
признак флаков) · WEAKDIRECTFIRE (9) · VOLATILE (34) · WALL (15)

### Классы кораблей и подлодок
FRIGATE (4) · DESTROYER (4) · CRUISER (4) · BATTLESHIP (7 — включая
Aeon-миссайл-шип xas0306) · CARRIER (7) · NAVALCARRIER (4) ·
LIGHTBOAT (2) · DEFENSIVEBOAT (2) · NUKESUB (3) · T1SUBMARINE (4) ·
T2SUBMARINE (2)

### Воздух: классы и носители
TRANSPORTATION (10) · TRANSPORTFOCUS (10) · CANNOTUSEAIRSTAGING (11) ·
AIRSTAGINGPLATFORM (11) · PODSTAGINGPLATFORM (4) · SATELLITE (1) ·
ORBITALSYSTEM (1) — последние два — орбитальный спутник Номадов, в кампании
обычно не встречается

### Защита, разведка, РЭБ
DEFENSE (70) · SHIELD (18) · PERSONALSHIELD (4) ·
BUBBLESHIELDSPILLOVERCHECK (4) · DIESTOOCDEPLETINGSHIELD (3) ·
ANTISHIELD (2) · STEALTH (10) · STEALTHFIELD (7) ·
COUNTERINTELLIGENCE (15) · INTELLIGENCE (53) · RADAR (21) · SONAR (20) ·
MOBILESONAR (4) · SCOUT (12) · OPTICS (2) · OMNI (4)

### Экономика, строительство, поддержка
ENGINEER (33) · CONSTRUCTION (100) · REPAIR (36) · CAPTURE (27) ·
RECLAIM (29) · RECLAIMFRIENDLY (2) · RESEARCH (24) · MASSEXTRACTION (12) ·
ECONOMIC (49) · ENERGYPRODUCTION (25) · MASSFABRICATION (8) ·
ENERGYSTORAGE (4) · MASSSTORAGE (4) · HYDROCARBON (4) · MASSPRODUCTION (29) ·
FACTORY (71) · SUPPORTFACTORY (24) · EXTERNALFACTORY (7) ·
EXTERNALFACTORYUNIT (1) · ENGINEERSTATION (5) · FIELDENGINEER (1) ·
GATE (4) · FERRYBEACON (4) · TELEPORTBEACON (3) · CANTRANSPORTCOMMANDER (5) ·
POD (8) · STATIONASSISTPOD (4) · CRABEGG (5 — кrab eggs Cybran) · OPERATION (13)

### Кто строит (BUILTBY*)
BUILTBYTIER1FACTORY (69) · BUILTBYTIER2FACTORY (109) · BUILTBYTIER3FACTORY (150) ·
BUILTBYTIER1ENGINEER (60) · BUILTBYTIER2ENGINEER (126) · BUILTBYTIER3ENGINEER (201) ·
BUILTBYTIER2COMMANDER (90) · BUILTBYTIER3COMMANDER (152) · BUILTBYCOMMANDER (36) ·
BUILTBYTIER2SUPPORTFACTORY (12) · BUILTBYQUANTUMGATE (4) ·
TRANSPORTBUILTBYTIER1FACTORY (4) · TRANSPORTBUILTBYTIER2FACTORY (8) ·
TRANSPORTBUILTBYTIER3FACTORY (9) · BUILTBYAIRTIER2FACTORY (1) ·
BUILTBYAIRTIER3FACTORY (1) · BUILTBYLANDTIER2FACTORY (1) ·
BUILTBYLANDTIER3FACTORY (1) · BUILTBYNAVALTIER2FACTORY (1) ·
BUILTBYNAVALTIER3FACTORY (1) — одиночные легаси-теги, для отбора не нужны

### Фракции и срез по аддонам
UEF (173) · CYBRAN (168) · SERAPHIM (124) · AEON (121) ·
PRODUCTSC1 (279) · PRODUCTFA (129) · PRODUCTDL (12)

### UI, сортировка, оверлеи (для отбора НЕ использовать)
SORTDEFENSE (55) · SORTCONSTRUCTION (67) · SORTECONOMY (44) · SORTINTEL (29) ·
SORTSTRATEGIC (25) · CONSTRUCTIONSORTDOWN (49) · OVERLAYDIRECTFIRE (91) ·
OVERLAYANTIAIR (71) · OVERLAYSONAR (71) · OVERLAYRADAR (62) ·
OVERLAYDEFENSE (56) · OVERLAYINDIRECTFIRE (45) · OVERLAYANTINAVY (35) ·
OVERLAYMISC (17) · OVERLAYOMNI (16) · OVERLAYCOUNTERINTEL (13) ·
OVERLAYCOUNTERMEASURE (1) · SIZE4 (94) · SIZE16 (69) · SIZE12 (38) ·
SIZE20 (6) · SIZE8 (4) · SHOWQUEUE (134) · SHOWATTACKRETICLE (63) ·
LOWSELECTPRIO (15) · ABILITYBUTTON (2) · USEBUILDPRESETS (4) · VERIFYMISSILEUI (3)

### Служебные/движковые (для отбора НЕ использовать)
VISIBLETORECON (597) · SELECTABLE (577) · RECLAIMABLE (574) · DRAGBUILD (205) ·
CIVILIAN (160) · CIVILLIAN (2 — опечатка в бипи, существует отдельно!) ·
BENIGN (100) · CQUEMOV (95) · RALLYPOINT (71) · SNIPEMODE (123) ·
PATROLHELPER (28) · UNTARGETABLE (20) · INSIGNIFICANTUNIT (9) ·
INVULNERABLE (8) · UNSELECTABLE (7) · UNSPAWNABLE (6) · DUMMYUNIT (4) ·
NOFORMATION (5) · SPECIALHIGHPRI (1) · SPECIALLOWPRI (1) · DEBUG (1)

## Метод

`git clone --depth 1 --filter=blob:none --sparse` FAForever/fa, sparse
только `/units/*/*_unit.bp` (606 файлов), парсинг блока `Categories` в
каждом bp, словарь юнитов сохранён в анализ-сессии; выражения выше
проверены прямым матчем по словарю (совпадения перечислены по фракциям).

## Модовые юниты-ловушки и контракт резолвера

Модовые/балансировочные юниты могут: не нести нужный тег (класс пуст —
вариант пропускается ротацией), нести чужой тег (например, `TANK` на
артиллерии), не иметь фракции, требовать иной способ постройки
(quantum gate, support factory, экспериментальный цех), иметь пустой или
иной по роли арсенал. Резолвер (`ResolveBlueprint`) поэтому кандидатом
считает только blueprint, прошедший все слои:

1. **Совпадение тегов** категории (`BpMatches`).
2. **Sanity**: исключены `CIVILIAN`, `CIVILLIAN`, `DUMMYUNIT`, `DEBUG`,
   `UNSELECTABLE`, `UNSPAWNABLE`, `EXPERIMENTAL`, `STRUCTURE`,
   `NOFORMATION` (отряды только в формации), `BUILTBYQUANTUMGATE`;
   пустой `Weapon` запрещён.
3. **Роль по оружию** (`ROLE_WEAPON`): танки/боты/ганшипы — `Direct Fire`,
   флаки/истребители — `Anti Air`, миссайлки — `Missile`/`Indirect Fire`
   (строки сверены с bp FAF).
4. **Фракция**: чужой фракционный тег исключает; отсутствие тега фракции —
   понижение приоритета, не исключение.
5. **Buildable**: минимальный `BUILTBYTIERnFACTORY` (или
   `TRANSPORTBUILTBYTIERnFACTORY`) юнита не выше максимального тира
   существующих заводов домена этой армии; без `BUILTBY*FACTORY` юнит
   не заводский и отклоняется, когда тиры известны.
6. **Приоритет**: известные ванильные blueprint'ы (`KNOWN_GOOD` в модуле,
   порядок — как в списке) раньше любых модовых; модовый юнит берётся,
   только если known-good недоступен/непостроим. Свойства «тот же id, но
   мод его переопределил» отсекаются слоем 1 по фактическим тегам.
7. **Blacklist при зависании**: если текущий pick не сформировался за
   240 с при доказанно работающей системе (армия уже формировала такие
   отряды), его blueprint'ы заносятся в per-army blacklist
   (`[COOP_DETERMINISTIC] stall_blacklist` в логе), pick сбрасывается,
   ротация пробует следующего кандидата. Ложные срабатывания от простой
   бедности армии защищены условием «система уже работала».

В самой ваниле тоже есть ловушки, уже закрытые слоями выше: Seraphim
дестроер xss0201 с `SUBMERSIBLE`, Cybran мобайл-бомба xrl0302 с `BOT`,
Aeon миссайл-шип xas0306 с `BATTLESHIP`, UEF T2-ганшип uea0203 с
`TRANSPORTATION`.

## Чередователь похожих юнитов (alternator)

Внутри одного класса-тега живёт несколько разных юнитов (UEF T2: Rhino
uel0202 и амфибия Wagner uel0203 — оба `TANK`; Cybran T2: Mongoose и
мобайл-бомба — оба `BOT`). Резолвер вместо вечного первого кандидата
чередует ранжированный пул по формированиям: `altIndex` на каждый pick
категории (per-army счётчик в `ScenarioInfo`), выбор =
`candidates[altIndex % #candidates + 1]`. Неперечисленные похожие юниты
получают свои собственные отряды по очереди, первичный кандидат остаётся
первым в списке.

Несовместимые юниты из пула исключены целиком, а не чередуются:

- носители `BOMB` (камикадзе: Cybran мобайл-бомба xrl0302, Aeon Mercy
  daa0206) — в теге `BOT`/истребителей они есть, но одноразовые;
- для класса подлодок: надводные (`DESTROYER`, `FRIGATE`, `CRUISER`,
  `BATTLESHIP`, `CARRIER` — у Seraphim xss0201 есть `SUBMERSIBLE`) и
  `NUKESUB` (стратегические, не рядовые).

Примеры после чередования: UEF T2-танки чередуются Rhino/Wagner;
Aeon T3-баттлшипы — uas0302 и миссайл-шип xas0306; Cybran T2-боты всегда
Mongoose (бомба исключена); Seraphim подлодки — xss0203/xss0304.
