# Dawn 28352770, v77

18 CAO formed, 18 attack_route; армия 4: 14 Land T2, армия 2: 2 Land и 2 Air. Нет can_build_error или прежнего get as string expected but got number. Последний formed армии 4 рядом с t=2243.5; это позднее обеих ошибок v76. Не доказательство непрерывности каждого штатного билдера.

Наблюдение игрока: у T3 Лоялистов длинная очередь атакующих перемещений. Лог не связывает её с ID отряда. Сценарный кандидат для наземного отряда: X1CA_Coop_002_m1loyalistai.lua, LoyalistM1MainLandAttacksAI (BasicLandAttack master) раз в 11 с проверяет not cmd or IsCommandDone(cmd) и повторяет PlatoonAttackChain. В публичном FAF f643861 ScenarioFramework.PlatoonAttackRoute для NoFormation выдаёт маршрут и возвращает {}, а не последний приказ. Проверить реальный план, формацию и результат/статус команды именно в установленной версии; пока не доказаны ни источник T3, ни повтор. Не менять все маршруты по одному наблюдению.
