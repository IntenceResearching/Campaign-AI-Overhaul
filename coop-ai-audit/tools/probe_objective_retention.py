"""Isolate CAO-owned strong references from stock marker and target lists (Lua 5.1)."""
from pathlib import Path
from lupa.lua51 import LuaRuntime

src = Path(__file__).resolve().parents[2] / 'Campaign_AI_Overhaul/lua/CoopObjectiveTracking.lua'
vm = LuaRuntime(unpack_returned_tuples=True)
vm.globals().tracking = vm.execute(src.read_text())
print('stock-stub / adapter, before and after releasing objective:', vm.execute('''
function EntityCategoryContains(_,u) return true end
categories={STRUCTURE=1}
local function base(o) o.NextTargetTag=o.NextTargetTag+1 end
local function probe(adapt)
    local o={NextTargetTag=0, UnitMarkers={}, VizMarkers={}}
    local weak=setmetatable({}, {__mode='v'})
    for i=1,1000 do
        local u={}; weak[i]=u
        if adapt then tracking.AddUnitTarget(base,o,u,false,false,false) else base(o,u) end
        u.Dead=true
    end
    local function count()
        collectgarbage('collect'); collectgarbage('collect'); local n=0
        for _ in pairs(weak) do n=n+1 end; return n
    end
    local before=count(); o=nil; return before,count()
end
local a,b=probe(false); local c,d=probe(true); assert(a==0 and b==0 and c==1000 and d==0);return a,b,c,d
'''))
