"""Passive factory accounting: independent of PSG and of diagnostic UI."""
from pathlib import Path
import pytest


def test_order_window_and_exact_unit_pair():
    lua = pytest.importorskip('lupa.lua51').LuaRuntime()
    lua.execute((Path(__file__).resolve().parents[2] / 'Campaign_AI_Overhaul/lua/Sergeant.lua').read_text())
    lua.execute('''
        categories={ALLUNITS={}, FACTORY={}}; function EntityCategoryContains(cat,u) return false end
        lines={}; function LOG(s) table.insert(lines,s) end
        function GetGameTick() return 10 end
        brain={GetArmyIndex=function() return 3 end}
        b={BuilderName='CoopDeterministic_Land_test_3'}
        f={EntityId=9, GetArmy=function() return 3 end,
           AddOnStartBuildCallback=function(self,cb) assert(not self.start); self.start=cb end,
           AddOnUnitBuiltCallback=function(self,cb,cat) assert(cat==categories.ALLUNITS and not self.done); self.done=cb end}
        function unit(id) return {EntityId=id, GetArmy=f.GetArmy,
            GetBlueprint=function() return {BlueprintId='tank'} end} end
        u=unit(1); other=unit(2); template={'t','p',{'tank',1,8}}
        SetReplacement({Register=function(factory,owner,cb) factory.replace=cb end})
        Dispatch(brain,b,'MAIN',template,{f}); f:done(other); f:start(u); f:start(u)
        f:done(other); f:done(u); f:done(u); assert(#lines==3 and u.SergeantCandidate==1)
        Dispatch(brain,b,'MAIN',template,{f}); f:start(other)
        Dispatch(brain,{BuilderName='mission'},'MAIN',template,{f}); f:done(other)
        assert(not other.SergeantCandidate)
        f:start(other); f:done(other)
        assert(string.find(lines[#lines],'order_owner=other') and string.find(lines[#lines],'production_owner=unknown_to_us'))
        other=unit(3)
        Formed(brain,b,{GetPlatoonUnits=function() return {u,other} end})
        assert(string.find(lines[#lines-1],'candidate_order=1') and string.find(lines[#lines],'unattributed'))
        Gate(brain,'MAIN','Land','busy'); local n=#lines
        Gate(brain,'MAIN','Land','busy'); assert(#lines==n)
        Gate(brain,'MAIN','Land',nil); Gate(brain,'MAIN','Land','busy'); assert(#lines==n+1)
        new={EntityId=10,GetArmy=f.GetArmy,AddOnStartBuildCallback=f.AddOnStartBuildCallback,
             AddOnUnitBuiltCallback=f.AddOnUnitBuiltCallback}
        f.replace(f,new); assert(new.start and new.done and not new.SergeantWatch.order)
        Dispatch(brain,b,'B',template,{new}); new:start(other); new:done(other)
        assert(string.find(lines[#lines],'factory=10') and string.find(lines[#lines],'location=B'))
    ''')
