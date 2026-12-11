        -- Independent of PBM templates and bonus engineer production. The
        -- manager-owned thread is disposed with its normal Trash bag.
        if not self.CoopStructureAutoUpgradeThread then
            for _, mod in pairs(__active_mods or {}) do
                if mod.uid == 'coop_ai_mod_v21' then
                    local upgrades = import(mod.location .. '/lua/CoopStructureAutoUpgrade.lua')
                    self.CoopStructureAutoUpgradeThread = self:ForkThread(upgrades.Worker)
                    break
                end
            end
        end
