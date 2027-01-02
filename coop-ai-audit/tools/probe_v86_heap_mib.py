"""Incremental Lua 5.1 ledger cost, not native FAF entity/resource size. pip install lupa."""
from pathlib import Path
from lupa.lua51 import LuaRuntime
ROOT = Path(__file__).resolve().parents[2] / 'Campaign_AI_Overhaul/lua'
for case in ('objective', 'repeat_target', 'shared_targets', 'mobile', 'air_full', 'air_new', 'air_disabled', 'air_repeat'):
    vm=LuaRuntime(unpack_returned_tuples=True)
    vm.globals().track=vm.execute((ROOT/'CoopObjectiveTracking.lua').read_text())
    vm.execute((ROOT/'CoopAirUnitTrace.lua').read_text());vm.globals().case=case
    vm.execute('''function heap() collectgarbage('collect');collectgarbage('collect');return collectgarbage('count')/1024 end
    units={}; for i=1,3000 do units[i]={EntityId=i,Army=3} end
    categories={STRUCTURE=1};function EntityCategoryContains() return case~='mobile' end
    ScenarioInfo={Options={CAIOTraceMode=case=='air_disabled' and 1 or 3,CAIOLogLevel=3}}; LOG=function() end; GetGameTimeSeconds=function() return 0 end
    objs={}; function obj() return {NextTargetTag=0,UnitMarkers={},VizMarkers={}} end; objs[1]=obj()
    function base(o) o.NextTargetTag=o.NextTargetTag+1 end
    brain={GetArmyIndex=function() return 3 end}; local u; group={GetPlatoonUnits=function() return {u} end}
    function batch(k)
      if case=='shared_targets' and k>1 then objs[k]=obj() end
      for i=1,1000 do u=units[i]; if case=='air_new' then u=units[i+(k-1)*1000] end; if case=='repeat_target' or case=='air_repeat' then u=units[1] end
        if string.sub(case,1,3)=='air' then OnFormed(brain,'builder',group) else track.AddUnitTarget(base,objs[k] or objs[1],u,false,false,false) end
      end
    end''')
    h=vm.eval('heap()'); delta=[]
    for k in (1,2,3):vm.globals().batch(k);delta.append(round(vm.eval('heap()')-h,4))
    print(case,delta)
