# Red Revenge 28352083 — исходная партия v73, не проверка v74

`game_238023_28352083.log.gz` — полный лог (gzip), `.fafreplay` — исходный реплей без изменения содержимого. Один игрок, Red Revenge v0002, CAIOLogLevel/TraceMode = 3. Основной объём лога — COOP_AIR_TRACE, а не ошибки.

**Контроль карты.** В `SeraphimaiP1.lua` карта напрямую задаёт blueprint, базу, функцию и список маршрутов. `P1SB1LandAttackBuilder2`: в t=37.9 заказан xsl0104 на P1Seraphimbase, в t=50.0 сформированы 7 юнитов с PatrolChainPickerThread. Это не наблюдение CAO-отряда.

**Путь CAO.** OnCreateAI → StartBrain → TryRegister → ResolveBlueprint → PBMAddPlatoon. Мод не подписан на заказы миссии. Армия 3 зарегистрировала 17 билдеров; подтверждения их формирования нет. Фактический исходный blueprint CAO в этом логе не установлен. В v73 нулевой индекс UEF в FACTION_TAGS расходится с однобазовым GetFactionIndex; при Seraphim=4 фильтр своей фракции терялся. v74 исправляет только это.

**Следующая проверка:** запустить ту же фазу с v74 и одной копией CAO, искать `order:CoopDeterministic_` и `formed:CoopDeterministic_`, сверить фракцию blueprint и базу. При отсутствии заказа проверить исходный шаблон на primary factory до VariantSelected. Отдельно исследовать LocationType (nil снимает ограничение радиусом при FormPlatoon) и передачу функции/маршрутов конкретного сценарного билдера. Не считать альтернативное объяснение доказанной причиной. Мщение и замену инженеров в этот эксперимент не включать.
