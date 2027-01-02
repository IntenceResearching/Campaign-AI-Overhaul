"""Measure reachability, not native heap bytes, in isolated Lua 5.1 (pip install lupa)."""
from pathlib import Path
from lupa.lua51 import LuaRuntime

src = Path(__file__).resolve().parents[2] / 'Campaign_AI_Overhaul'
for mode in (1, 2, 3):
    vm = LuaRuntime(unpack_returned_tuples=True)
    vm.execute((src/'lua/CoopAirUnitTrace.lua').read_text())
    vm.globals().mode = mode
    vm.execute('''ScenarioInfo={Options={CAIOLogLevel=3,CAIOTraceMode=mode}}
        now=0; GetGameTimeSeconds=function() return now end; LOG=function() end
        weak=setmetatable({}, {__mode='v'}); brain={GetArmyIndex=function() return 3 end,
            GetPlatoonUniquelyNamed=function() return nil end}
        OnOrder(brain,'air','Air',{},'MAIN',nil)
        function batch(start)
            for i=start,start+999 do
                local u={Army=3,EntityId=i,Dead=false}; weak[i]=u
                OnFormed(brain,'land',{GetPlatoonUnits=function() return {u} end}); u.Dead=true
            end
            now=now+10; Beat(brain); collectgarbage('collect'); collectgarbage('collect')
            local surviving=0; for _ in pairs(weak) do surviving=surviving+1 end
            return surviving,State().tracked
        end''')
    for start in (1,1001,2001):
        print('mode', mode, 'created',start+999,'surviving/tracked',vm.globals().batch(start))

# Actual hook methods; no FAF-only generic iteration needed to hit the bad global.
vm = LuaRuntime(unpack_returned_tuples=True)
vm.execute('Sync={}')
vm.execute((src/'hook/lua/SimPingGroup.lua').read_text())
print('ping remove failures / remaining callbacks:', vm.execute('''local g=AddPingGroup('x',nil,'move',''); local fails=0
    for i=1,100 do local cb=function() return i end; g:AddCallback(cb); if not pcall(g.RemoveCallback,g,cb) then fails=fails+1 end end
    collectgarbage('collect'); return fails,table.getn(g._callbacks)'''))
