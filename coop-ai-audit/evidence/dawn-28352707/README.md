# Dawn, 28352707 — проверка v75

SIM: v75, `x1ca_coop_002.v0025`. У армий 2/4 для Land и Air четыре сообщения `selection_rejected`: все `no_plan`, все `max_factory_tier=0`. `last_category=T2Missile` / `T3Gunship` — последняя попытка, не указание на неисправность этих ролей. Подтверждённых формирований CAO нет. Наблюдаемые владельцем истребители T3 не идентифицированы по билдеру.

При maxTier=0 BpBuildableOk не пропустит ни одного factory recipe с требованием тира 1–3. MaxFactoryTier возвращает 0 и при пустом списке, и когда не удалось определить тир ни одной фабрики через FactoryTierOfUnit. При этом в партии M1_Order_MainBase заказывает апгрейды uab0101 → uab0201 при t=60.8. Следующий минимальный тест: распознавание категорий живой фабрики как у CoopBonusFactoryEngineers.FactoryTech, различение пустого списка и нечитаемого тира; не обходить CanBuildPlatoon. Точный отказ вызова GetBlueprintId в этой партии не зарегистрирован.

Штатная волна (по [публичному скрипту Dawn M1](https://github.com/FAForever/faf-coop-maps/blob/2dd9766211bca5004438aa8638ed558d4e5e09d8/X1CA_Coop_002/X1CA_Coop_002_m1orderai.lua#L85-L104), не трасса dispatch из установленного v0025): Order M1_AirAttack1 регистрируется через AddOpAI; PatrolChainPickerThread и четыре цепочки указаны в задании master. Конкретный патруль и идентичность наблюдавшихся истребителей логом не доказаны.
