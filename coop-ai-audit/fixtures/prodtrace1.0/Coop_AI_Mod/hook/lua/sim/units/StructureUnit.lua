-- Bridge the actual upgrade state: faction overrides may omit `order` when
-- delegating, so Unit.OnStopBuild is not an order oracle. No faction-specific code.
local CoopReplacement
for _, mod in pairs(__active_mods or {}) do
    if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
        CoopReplacement = import(mod.location .. '/lua/CoopUnitReplacement.lua')
        break
    end
end
assert(CoopReplacement, 'Coop unit replacement module not found')
local Template = StructureUnit
local UpgradeState = Template.UpgradingState
StructureUnit = ClassUnit(Template) {
    UpgradingState = State(UpgradeState) {
        OnStopBuild = function(self, built, order)
            if self.CoopReplacementObservers then
                local ok, message = pcall(CoopReplacement.NotifyUpgradeComplete, self, built, 'structure_state', order)
                if not ok then
                    WARN('[COOP_UNIT_REPLACEMENT] event=error source=structure_state old='
                        .. tostring(self.EntityId) .. ' reason=' .. tostring(message))
                end
            end
            return UpgradeState.OnStopBuild(self, built, order)
        end,
    },
}
