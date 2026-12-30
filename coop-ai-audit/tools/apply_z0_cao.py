#!/usr/bin/env python3
"""Apply Z0 (deterministic self-mod resolve) across the CAO tree.

One canonical ResolveSelfMod helper (PROMPT-CODE-CHANGES.md Z0, verbatim)
inserted at file scope in every file that had a pairs(__active_mods)
first-match loop; each loop is replaced by the helper call. Strict count
assertions: every replacement must hit exactly the expected number of
places, else the script aborts without writing.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAO = ROOT / 'Campaign_AI_Overhaul'

HELPER = '''-- [DESYNC-FIX Z0] Детерминированный поиск собственной копии мода по префиксу uid.
-- Почему: __active_mods — массив в порядке загрузки модов, а этот порядок у
-- клиентов различается. При двух копиях "первый break" мог выбрать разные
-- копии. Выбираем максимальную ЧИСЛОВУЮ версию (поле version, иначе хвост uid),
-- при равенстве — максимальный uid строкой: одинаково на всех клиентах.
-- См. REPORT.md §4.1. ВНИМАНИЕ: лексикографический max uid выбирать нельзя
-- (_9 > _50, _99 > _126 строково).
local function ResolveSelfMod(prefix, logTag)
    local active = __active_mods
    if type(active) ~= "table" then return nil end
    local best, bestVer, copies = nil, -1, 0
    local plen = string.len(prefix)
    for i = 1, table.getn(active) do
        local m = active[i]
        if type(m) == "table" and type(m.uid) == "string" then
            local low = string.lower(m.uid)
            local head = low:sub(1, plen)
            local boundary = (low:sub(plen + 1, plen + 1) == "_" or string.len(low) == plen)
            if head == prefix and boundary then
                copies = copies + 1
                local ver = tonumber(m.version) or 0
                if ver == 0 then
                    local s = string.find(low, "_%d+$")
                    if s then ver = tonumber(low:sub(s + 1)) or 0 end
                end
                if not best or ver > bestVer
                    or (ver == bestVer and low > string.lower(best.uid)) then
                    best, bestVer = m, ver
                end
            end
        end
    end
    if copies > 1 then
        WARN((logTag or "desync-fix") .. ": " .. copies .. " copies of the mod are enabled; using "
            .. tostring(best.uid) .. " v" .. tostring(bestVer) .. " - remove the old mod folder")
    end
    return best
end

'''


def edit(path, inserts, replaces):
    p = CAO / path
    src = p.read_text(encoding='utf-8')
    if '[DESYNC-FIX Z0]' in src:
        print(f'skip (already applied): {path}')
        return
    for anchor, count in inserts:
        found = src.count(anchor)
        assert found == count, f'{path}: anchor {anchor[:60]!r} found {found} times, want {count}'
        src = src.replace(anchor, HELPER + anchor, count)
    for old, new, count in replaces:
        found = src.count(old)
        assert found == count, f'{path}: pattern {old[:60]!r} found {found} times, want {count}'
        src = src.replace(old, new, count)
    p.write_text(src, encoding='utf-8')
    print(f'ok: {path}')


def loop_single(var, module):
    """One-import loop -> helper call."""
    old = (
        "for _, mod in pairs(__active_mods or {}) do\n"
        "    if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then\n"
        f"        {var} = import(mod.location .. '/lua/{module}.lua')\n"
        "        break\n"
        "    end\n"
        "end\n"
    )
    new = (
        "local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')\n"
        "if selfMod then\n"
        f"    {var} = import(selfMod.location .. '/lua/{module}.lua')\n"
        "end\n"
    )
    return old, new, 1


def loop_multi(pairs):
    """N-import loop -> helper call."""
    body_old = ''.join(
        f"        {var} = import(mod.location .. '/lua/{module}.lua')\n"
        for var, module in pairs)
    body_new = ''.join(
        f"    {var} = import(selfMod.location .. '/lua/{module}.lua')\n"
        for var, module in pairs)
    old = (
        "for _, mod in pairs(__active_mods or {}) do\n"
        "    if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then\n"
        + body_old +
        "        break\n"
        "    end\n"
        "end\n"
    )
    new = (
        "local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')\n"
        "if selfMod then\n"
        + body_new +
        "end\n"
    )
    return old, new, 1


# ---------------------------------------------------------------- hook files
edit('hook/lua/AI/AttackManager.lua',
     [("-- New modules live under the active mod, not in the base game's hook namespace.\n", 1)],
     [loop_multi([('CoopLife', 'CoopAttackLifecycle'),
                  ('CoopDiag', 'CoopAIDiagnostics'),
                  ('CoopPressure', 'CoopAttackPressure')])])

edit('hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua',
     [("-- New modules live under the active mod, not in the base game's hook namespace.\n", 1)],
     [loop_multi([('CoopAssist', 'CoopAssistDiagnostics'),
                  ('CoopDiag', 'CoopAIDiagnostics'),
                  ('CoopBonusFactoryEngineers', 'CoopBonusFactoryEngineers')])])

edit('hook/lua/SimObjectives.lua',
     [("-- Keep the stock objective constructors/counters/criteria. Only their explicitly\n-- registered structure targets gain logical identity across completed upgrades.\n", 1)],
     [loop_multi([('CoopTracking', 'CoopObjectiveTracking'),
                  ('CoopReplacement', 'CoopUnitReplacement')])])

edit('hook/lua/AI/OpAI/GenerateNaval.lua',
     [("local ScenarioFramework = import('/lua/scenarioframework.lua')\n", 1)],
     [loop_single('CoopPressure', 'CoopAttackPressure')])

edit('hook/lua/AI/OpAI/AirAttacks_EditorFunctions.lua',
     [('local ScenarioFramework = import("/lua/scenarioframework.lua")\n', 1)],
     [loop_single('CoopPressure', 'CoopAttackPressure')])

edit('hook/lua/AI/OpAI/BasicLandAttack_EditorFunctions.lua',
     [('local ScenarioFramework = import("/lua/scenarioframework.lua")\n', 1)],
     [loop_single('CoopPressure', 'CoopAttackPressure')])

edit('hook/lua/AI/OpAI/LandAssault_EditorFunctions.lua',
     [('local ScenarioFramework = import("/lua/scenarioframework.lua")\n', 1)],
     [loop_single('CoopPressure', 'CoopAttackPressure')])

edit('hook/lua/AI/OpAI/NavalAttacks_EditorFunctions.lua',
     [('local ScenarioFramework = import("/lua/scenarioframework.lua")\n', 1)],
     [loop_single('CoopPressure', 'CoopAttackPressure')])

edit('hook/lua/AI/OpAI/lightairattack_EditorFunctions.lua',
     [('local ScenarioFramework = import("/lua/scenarioframework.lua")\n', 1)],
     [loop_single('CoopPressure', 'CoopAttackPressure')])

edit('hook/lua/sim/units/FactoryUnit.lua',
     [("-- delegating, so Unit.OnStopBuild is not an order oracle. No faction-specific code.\n", 1)],
     [loop_single('CoopReplacement', 'CoopUnitReplacement')])

edit('hook/lua/sim/units/StructureUnit.lua',
     [("-- delegating, so Unit.OnStopBuild is not an order oracle. No faction-specific code.\n", 1)],
     [loop_single('CoopReplacement', 'CoopUnitReplacement')])

edit('hook/lua/editor/BaseManagerBuildConditions.lua',
     [("local CoopStaff\nlocal CoopBonusFactoryEngineers\n", 1)],
     [loop_multi([('CoopStaff', 'CoopEngineerStaffPolicy'),
                  ('CoopBonusFactoryEngineers', 'CoopBonusFactoryEngineers')])])

# campaign-ai.lua: special (multi import + optional pcall imports + assert -> WARN/return)
OLD_CAI = """for _, mod in pairs(__active_mods or {}) do
    if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
        CoopLife = import(mod.location .. '/lua/CoopAttackLifecycle.lua')
        CoopAssist = import(mod.location .. '/lua/CoopAssistDiagnostics.lua')
        CoopCensus = import(mod.location .. '/lua/CoopEngineerCensus.lua')
        CoopDiag = import(mod.location .. '/lua/CoopAIDiagnostics.lua')
        CoopAirTrace = import(mod.location .. '/lua/CoopAirUnitTrace.lua')
        CoopProd = import(mod.location .. '/lua/CoopProductionTrace.lua')
        -- Optional module: isolate its import so a load failure there
        -- cannot take down the whole campaign brain (PSG ENGINE-RULES E-30).
        local detOk, detModule = pcall(import, mod.location .. '/lua/CoopDeterministicSquads.lua')
        if detOk then CoopDeterministic = detModule end
        -- Base reclaim watcher: same isolation, feature is optional.
        local recOk, recModule = pcall(import, mod.location .. '/lua/CoopBaseReclaim.lua')
        if recOk then CoopBaseReclaim = recModule end
        break
    end
end
assert(CoopDiag, 'Coop AI diagnostics: active mod campaign_ai_overhaul not found')
"""
NEW_CAI = """local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
if selfMod then
    CoopLife = import(selfMod.location .. '/lua/CoopAttackLifecycle.lua')
    CoopAssist = import(selfMod.location .. '/lua/CoopAssistDiagnostics.lua')
    CoopCensus = import(selfMod.location .. '/lua/CoopEngineerCensus.lua')
    CoopDiag = import(selfMod.location .. '/lua/CoopAIDiagnostics.lua')
    CoopAirTrace = import(selfMod.location .. '/lua/CoopAirUnitTrace.lua')
    CoopProd = import(selfMod.location .. '/lua/CoopProductionTrace.lua')
    -- Optional module: isolate its import so a load failure there
    -- cannot take down the whole campaign brain (PSG ENGINE-RULES E-30).
    local detOk, detModule = pcall(import, selfMod.location .. '/lua/CoopDeterministicSquads.lua')
    if detOk then CoopDeterministic = detModule end
    -- Base reclaim watcher: same isolation, feature is optional.
    local recOk, recModule = pcall(import, selfMod.location .. '/lua/CoopBaseReclaim.lua')
    if recOk then CoopBaseReclaim = recModule end
end
-- [DESYNC-FIX Z0] assert -> WARN + early chunk return: a failed assert aborted
-- the whole campaign-brain hook chunk (silent loss of the AI logic); WARN +
-- return keeps the session alive and makes the cause visible in the log.
if not CoopDiag then
    WARN('Coop AI diagnostics: active mod campaign_ai_overhaul not found')
    return
end
"""
edit('hook/lua/aibrains/campaign-ai.lua',
     [("-- New modules live under the active mod, not in the base game's hook namespace.\n", 1)],
     [(OLD_CAI, NEW_CAI, 1)])

# BaseManager.lua: helper at file scope, three method-body sites
edit('hook/lua/AI/OpAI/BaseManager.lua',
     [("local BaseManagerTemplate = BaseManager\nlocal Factions = import('/lua/factions.lua').Factions\n", 1)],
     [
         ("""            for _, mod in pairs(__active_mods or {}) do
                if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
                    pcall(function()
                        import(mod.location .. '/lua/CAIOResolve.lua').Apply()
                    end)
                    break
                end
            end
""",
          """            local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
            if selfMod then
                pcall(function()
                    import(selfMod.location .. '/lua/CAIOResolve.lua').Apply()
                end)
            end
""", 2),
         ("""            for _, mod in pairs(__active_mods or {}) do
                if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
                    local upgrades = import(mod.location .. '/lua/CoopStructureAutoUpgrade.lua')
                    self.CoopStructureAutoPolicy = upgrades
                    self.CoopStructureAutoUpgradeThread = self:ForkThread(upgrades.Worker)
                    break
                end
            end
""",
          """            local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
            if selfMod then
                local upgrades = import(selfMod.location .. '/lua/CoopStructureAutoUpgrade.lua')
                self.CoopStructureAutoPolicy = upgrades
                self.CoopStructureAutoUpgradeThread = self:ForkThread(upgrades.Worker)
            end
""", 1),
     ])

# -------------------------------------------------------------- lua/ modules
edit('lua/CoopAttackPressure.lua',
     [("local CAIOResolve\nlocal function ResolveModule()\n", 1)],
     [("""    for _, mod in pairs(__active_mods or {}) do
        if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
            local ok, module = pcall(import, mod.location .. '/lua/CAIOResolve.lua')
            if ok and type(module) == 'table' then CAIOResolve = module end
            break
        end
    end
""",
       """    local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
    if selfMod then
        local ok, module = pcall(import, selfMod.location .. '/lua/CAIOResolve.lua')
        if ok and type(module) == 'table' then CAIOResolve = module end
    end
""", 1)])

edit('lua/CoopBonusFactoryEngineers.lua',
     [("local CAIOResolve\nlocal function ResolveModule()\n", 1)],
     [("""    for _, mod in pairs(__active_mods or {}) do
        if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
            local ok, module = pcall(import, mod.location .. '/lua/CAIOResolve.lua')
            if ok and type(module) == 'table' then CAIOResolve = module end
            break
        end
    end
""",
       """    local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
    if selfMod then
        local ok, module = pcall(import, selfMod.location .. '/lua/CAIOResolve.lua')
        if ok and type(module) == 'table' then CAIOResolve = module end
    end
""", 1),
      ("""    for _, mod in pairs(__active_mods or {}) do
        if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
            local ok, module = pcall(import, mod.location .. '/lua/CoopStructureAutoUpgrade.lua')
            if ok and type(module) == 'table' then StructureUpgrades = module end
            break
        end
    end
""",
       """    local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
    if selfMod then
        local ok, module = pcall(import, selfMod.location .. '/lua/CoopStructureAutoUpgrade.lua')
        if ok and type(module) == 'table' then StructureUpgrades = module end
    end
""", 1)])

edit('lua/CoopStructureAutoUpgrade.lua',
     [("local Replacement\nlocal CAIOResolve\n", 1)],
     [("""for _, mod in pairs(__active_mods or {}) do
    if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
        Replacement = import(mod.location .. '/lua/CoopUnitReplacement.lua')
        pcall(function() CAIOResolve = import(mod.location .. '/lua/CAIOResolve.lua') end)
        break
    end
end
""",
       """local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
if selfMod then
    Replacement = import(selfMod.location .. '/lua/CoopUnitReplacement.lua')
    pcall(function() CAIOResolve = import(selfMod.location .. '/lua/CAIOResolve.lua') end)
end
""", 1)])

edit('lua/CoopDeterministicSquads.lua',
     [("local function FindModLocation()\n", 1)],
     [("""    for _, mod in pairs(__active_mods or {}) do
        if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then
            modLocation = mod.location
            break
        end
    end
""",
       """    local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
    if selfMod then
        modLocation = selfMod.location
    end
""", 1)])

print('Z0 CAO: all edits applied')
