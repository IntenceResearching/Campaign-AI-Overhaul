# FA Mission 6 — Overlord: инженеры нескольких армий

Пользователь уточнил миссию: стандартная шестая миссия Forged Alliance с изменениями FAF. Публичный сценарий [X1CA_Coop_006](https://github.com/FAForever/faf-coop-maps/tree/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006), [scenario](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_scenario.lua#L1), соответствует названию и персонажам; совпадение с установленной vault-версией и конкретным runtime не подтверждено.

Наблюдения пользователя в текущем матче ASSIST1.2: 30 инженеров серафимов на rally point без других инженеров на этой базе; на другой базе серафимов инженеры распределены, но не участвуют в работе фабрик; на стартовой базе часть всё же помогает. У Флетчера аналогичное скопление, у Ризы пока не наблюдается. Пользователь сообщает, что без модов прежде такого не видел. Это сильный сигнал регрессии/взаимодействия в тестируемой конфигурации, но точный компонент и механизм ещё не установлены; без идентичного контрольного матча причинность отдельной правки не выделена. Связь с катсценой и сохранением старых приказов — гипотеза.

Заданные `StartNonZeroBase({{общий штат по сложности}, {permanent assist по сложности}})`:

| База | штат 1/2/3 | permanent 1/2/3 | ссылка |
|---|---|---|---|
| M1 Seraphim | 6/13/20 | 5/11/17 | [M1](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m1seraphimai.lua#L29-L32) |
| M2 Seraphim | 4/12/18 | 4/8/14 | [M2](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m2seraphimai.lua#L29-L33) |
| M2 Fletcher | 5/10/14 | 5/9/12 | [M2](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m2fletcherai.lua#L29-L34) |
| M2 Rhiza | 20/16/12 | 17/14/10 | [M2](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m2rhizaai.lua#L31-L35) |
| M2 Order | 6/11/23 | 6/10/20 | [M2](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m2orderai.lua#L29-L32) |
| M3 Seraphim main | 5/8/11 | 5/7/9 | [M3](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m3seraphimai.lua#L31-L34) |

[FAF SetEngineerCount](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/AI/OpAI/BaseManager.lua#L1076) выбирает первое значение как общую штатную квоту и второе — permanent внутри неё. Это не предел всех инженеров армии или числа реально стоящих на карте. M2 Seraphim дополнительно устанавливает `MaximumConstructionEngineers=3` — ограничение лидеров строительства, не общего числа. У Флетчера есть [расширение](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_006/X1CA_Coop_006_m2fletcherai.lua#L457-L458) с 0/1/2; у серафимов M3 есть морские базы. Фактическая база скопления и стадия по изображениям не установлены; нельзя сравнивать 30 с одной квотой как с жёстким армейским cap. Прямого явного лимита 30 в скачанных mission Lua не найдено.

Исследование после получения полного лога/replay: идентификация карты/сложности/настроек, стадий и баз; PBM builder, handles и pool; формирование, регистрация и распределение юнитов; `EngineerQuantity`, `CurrentEngineerCount`, `EngineersBuilding`, permanent и приказы. Проверить в том числе, не приводит ли отключение прежнего уничтожения старых инженеров к накоплению в конкретном сценарии, но это **не установленная причина** простоя или численности. Текущий опциональный лимит assist default Disabled — фактическое значение определить по логу; не предполагать. У Ризы проверять отдельно, а не считать отсутствием дефекта навсегда. Игровую сборку до результатов не изменять.
