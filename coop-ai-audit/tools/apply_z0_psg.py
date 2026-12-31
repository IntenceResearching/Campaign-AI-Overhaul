#!/usr/bin/env python3
"""Apply Z0 (deterministic self-mod resolve) across the PSG tree.

Sites (mods/current, v82): hook/lua/SimCallbacks.lua (sim),
hook/lua/UserSync.lua and hook/lua/ui/game/gamemain.lua (UI). The helper
text is byte-identical to the SCD/CAO one (PROMPT Z0 verbatim).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PSG = ROOT / 'external' / 'PSG' / 'mods' / 'current' / 'PlatoonSquadGenerator'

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
    p = PSG / path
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


LOOP = """    local location=false
    for _,mod in pairs(__active_mods or {}) do
        if type(mod.uid)=='string' and string.find(mod.uid,'^platoon_squad_generator_%d+$') then location=mod.location; break end
    end
"""
RESOLVE = """    local selfMod=ResolveSelfMod('platoon_squad_generator','[PSG_SELFMOD]')
    local location=selfMod and selfMod.location or false
"""

edit('hook/lua/SimCallbacks.lua',
     [('do\n    local location=false\n', 1)],
     [(LOOP, RESOLVE, 1)])

edit('hook/lua/UserSync.lua',
     [('do\n    local location=false\n', 1)],
     [(LOOP, RESOLVE, 1)])

edit('hook/lua/ui/game/gamemain.lua',
     [('do\n    local previous=CreateUI\n', 1)],
     [("""        for _,mod in pairs(__active_mods or {}) do
            if type(mod.uid)=='string' and string.find(mod.uid,'^platoon_squad_generator_%d+$') then
                local ok,err=pcall(function() import(mod.location .. '/lua/ui.lua').Create(mod) end)
                if not ok then WARN('[PSG_PLAYTEST] ui_failed: ' .. tostring(err)) end
                break
            end
        end
""",
       """        local selfMod=ResolveSelfMod('platoon_squad_generator','[PSG_SELFMOD]')
        if selfMod then
            local ok,err=pcall(function() import(selfMod.location .. '/lua/ui.lua').Create(selfMod) end)
            if not ok then WARN('[PSG_PLAYTEST] ui_failed: ' .. tostring(err)) end
        end
""", 1)])

print('Z0 PSG: all edits applied')
