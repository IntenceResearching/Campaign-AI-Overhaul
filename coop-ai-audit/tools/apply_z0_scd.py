#!/usr/bin/env python3
"""Apply Z0 (deterministic self-mod resolve) across the SCD tree.

The helper text is byte-identical to the CAO one (PROMPT Z0 verbatim).
SCD sites: hook/lua/SimCallbacks.lua (sim), desync-probe/hook/lua/
SimCallbacks.lua (probe sim, prefix desync_probe), and four UI hooks
(UserSync, worldview, gamemain, misckeyactions). Loop head/tail are
replaced; the pcall-verified import bodies stay untouched.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCD = ROOT / 'external' / 'SCD'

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
    p = SCD / path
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
        assert found == count, f'{path}: pattern {old[:70]!r} found {found} times, want {count}'
        src = src.replace(old, new, count)
    p.write_text(src, encoding='utf-8')
    print(f'ok: {path}')


LOOP_HEAD = """    for _, activeMod in pairs(__active_mods or {}) do
        local uid = string.lower(activeMod.uid or "")
        -- FA runs Lua 5.0: no # length operator (use string.len).
        if uid:sub(1, string.len(DomainModUidPrefix)) == DomainModUidPrefix then
            modLocation = activeMod.location
            break
        end
    end
"""
RESOLVE_LOC = """    local selfMod = ResolveSelfMod(DomainModUidPrefix, "Supreme Commander Domain")
    local modLocation = selfMod and selfMod.location or false
"""

# ---- sim hook -------------------------------------------------------------
edit('hook/lua/SimCallbacks.lua',
     [('do\n    -- Vault updates require a new uid per release (VAULT.md), so the mod is\n', 1)],
     [(LOOP_HEAD, RESOLVE_LOC, 1)])

# ---- probe hook -----------------------------------------------------------
PROBE_LOOP = """    for _, activeMod in pairs(__active_mods or {}) do
        local uid = string.lower(activeMod.uid or "")
        -- FA runs Lua 5.0: no # length operator (use string.len).
        if uid:sub(1, string.len(ProbeUidPrefix)) == ProbeUidPrefix then
            modLocation = activeMod.location
            break
        end
    end
"""
PROBE_RESOLVE = """    local selfMod = ResolveSelfMod(ProbeUidPrefix, "desync-probe")
    local modLocation = selfMod and selfMod.location or false
"""
edit('desync-probe/hook/lua/SimCallbacks.lua',
     [('do\n    -- Vault requires a new uid per release, so the mod finds itself by prefix.\n', 1)],
     [(PROBE_LOOP, PROBE_RESOLVE, 1)])

# ---- UI hooks: lookup-function loops (head/tail swap, body untouched) -----
UI_HEAD = """        for _, activeMod in pairs(__active_mods or {}) do
            local uid = string.lower(activeMod.uid or "")
            -- FA runs Lua 5.0: no # length operator (use string.len).
            if uid:sub(1, string.len(DomainModUidPrefix)) == DomainModUidPrefix then
                local ok, result = pcall(
                    import,
                    activeMod.location .. "/lua/ui/game/domain_visual_prototype.lua"
                )
                if not ok then
"""
UI_HEAD_NEW = """        local selfMod = ResolveSelfMod(DomainModUidPrefix, "Supreme Commander Domain")
        if selfMod then
            local ok, result = pcall(
                import,
                selfMod.location .. "/lua/ui/game/domain_visual_prototype.lua"
            )
            if not ok then
"""

edit('hook/lua/UserSync.lua',
     [('    local DomainModUidPrefix = "supreme_commander_domain"\n', 1)],
     [(UI_HEAD, UI_HEAD_NEW, 1),
      ("""                prototype = result
                break
            end
        end
""",
       """            prototype = result
        end
""", 1)])

edit('hook/lua/ui/controls/worldview.lua',
     [('    local DomainModUidPrefix = "supreme_commander_domain"\n', 1)],
     [(UI_HEAD, UI_HEAD_NEW, 1),
      ("""                domainUi = result
                break
            end
        end
""",
       """            domainUi = result
        end
""", 1)])

edit('hook/lua/ui/game/gamemain.lua',
     [('    local DomainModUidPrefix = "supreme_commander_domain"\n', 1)],
     [(UI_HEAD, UI_HEAD_NEW, 1),
      ("""                domainUi = result
                break
            end
        end
""",
       """            domainUi = result
        end
""", 1)])

MISC_HEAD = """    for _, activeMod in pairs(__active_mods or {}) do
        local uid = string.lower(activeMod.uid or "")
        -- FA runs Lua 5.0: no # length operator (use string.len).
        if uid:sub(1, string.len(DomainModUidPrefix)) == DomainModUidPrefix then
            local ok, result = pcall(
                import,
                activeMod.location .. "/lua/ui/game/domain_visual_prototype.lua"
            )
            if not ok then
"""
MISC_HEAD_NEW = """    local selfMod = ResolveSelfMod(DomainModUidPrefix, "Supreme Commander Domain")
    if selfMod then
        local ok, result = pcall(
            import,
            selfMod.location .. "/lua/ui/game/domain_visual_prototype.lua"
        )
        if not ok then
"""
edit('hook/lua/keymap/misckeyactions.lua',
     [('local FailedLookups = {}\n', 1)],
     [(MISC_HEAD, MISC_HEAD_NEW, 1),
      ("""            return result
        end
    end
""",
       """        return result
    end
""", 1)])

print('Z0 SCD: all edits applied')
