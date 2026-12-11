"""Pinned FAF CaptureAI no-target branch; isolated Lua, not engine runtime."""
import unittest
from lupa import LuaRuntime
from test_source_probes import ROOT, adapt_loops


class CaptureReturnProbe(unittest.TestCase):
    def test_no_target_with_transport_return_moves_engineers_and_reforks(self):
        path=ROOT/'.cache/fa/lua/platoon.lua'
        if not path.exists():
            self.skipTest('requires exact FAF f643861 source at .cache/fa')
        text=path.read_text()
        start=text.index('    CaptureAI = function(self)')
        end=text.index('    ReclaimStructuresAI = function(self)',start)
        src=text[start:end].rsplit('end,',1)[0]+'end'
        lua=LuaRuntime()
        lua.execute('''
            tableInsert=table.insert; categories={ENGINEER=1}
            EntityCategoryContains=function(c,u) return true end
            local u={Dead=false,GetPosition=function() return {40,0,40} end}
            brain={GetArmyIndex=function() return 3 end,PlatoonExists=function() return true end}
            AIAttackUtils={AIFindUnitRadiusThreat=function() return nil end}
            ScenarioUtils={MarkerToPosition=function(name) return {40,0,40} end,
                InRect=function() return true end}
            SPAI={LandAssaultWithTransports=function() end}
            moved=false; reforked=false; stopped=false
            p={PlatoonData={Categories={'ALLUNITS'},TransportReturn='base'},
                GetPlatoonUnits=function() return {u} end,Stop=function() stopped=true end,
                GetBrain=function() return brain end,GetPlatoonPosition=function() return {0,0,0} end,
                MoveToLocation=function(self,pos,aggressive) moved=(pos[1]==40 and aggressive==false) end,
                ForkThread=function(self,fn) reforked=(fn==SPAI.LandAssaultWithTransports) end}
            WaitTicks=function() error('unexpected wait') end
            WaitSeconds=function() error('unexpected wait') end
        ''')
        lua.execute(adapt_loops(src))
        lua.execute('CaptureAI(p)')
        self.assertTrue(lua.eval('stopped and moved and reforked'))

    def test_target_search_uses_fixed_radius_and_nearest_live_unit(self):
        path=ROOT/'.cache/fa/lua/AI/aiattackutilities.lua'
        if not path.exists():
            self.skipTest('requires exact FAF f643861 source at .cache/fa')
        text=path.read_text(); start=text.index('function AIFindUnitRadiusThreat(')
        end=text.index('GetSurfaceThreatAtPosition = function(',start)
        lua=LuaRuntime()
        lua.execute("""
            categories={ALLUNITS=1}
            ParseEntityCategory=function(v) return 1 end
            EntityCategoryContains=function(c,u) return true end
            VDist2=function(x,z,a,b) return math.sqrt((x-a)^2+(z-b)^2) end
            near={Dead=false,GetPosition=function() return {99,0,0} end}
            edge={Dead=false,GetPosition=function() return {100,0,0} end}
            dead={Dead=true,GetPosition=function() return {1,0,0} end}
            queried=nil
            brain={GetUnitsAroundPoint=function(self,cat,pos,radius,alliance)
                queried={pos=pos,radius=radius,alliance=alliance}; return {edge,dead,near} end}
        """)
        lua.execute(adapt_loops(text[start:end]))
        lua.execute("""found=AIFindUnitRadiusThreat(brain,'Enemy',{'ALLUNITS'},{0,0,0},100)""")
        self.assertTrue(lua.eval("found==near and queried.radius==100 and queried.alliance=='Enemy'"))
        lua.execute('near.Dead=true; found=AIFindUnitRadiusThreat(brain,"Enemy",{"ALLUNITS"},{0,0,0},100)')
        self.assertTrue(lua.eval('found==nil'))

    def test_target_without_blip_does_not_enter_no_target_return(self):
        path=ROOT/'.cache/fa/lua/platoon.lua'
        if not path.exists():
            self.skipTest('requires exact FAF f643861 source at .cache/fa')
        text=path.read_text(); start=text.index('    CaptureAI = function(self)')
        end=text.index('    ReclaimStructuresAI = function(self)',start)
        src=text[start:end].rsplit('end,',1)[0]+'end'
        lua=LuaRuntime()
        lua.execute("""
            tableInsert=table.insert; categories={ENGINEER=1}
            EntityCategoryContains=function() return true end
            unit={Dead=false}
            target={Dead=false,GetBlip=function() return nil end}
            finished=false; moved=false; stopped=false
            brain={GetArmyIndex=function() return 3 end,PlatoonExists=function() return not finished end}
            AIAttackUtils={AIFindUnitRadiusThreat=function() return target end}
            WaitSeconds=function() finished=true end
            p={PlatoonData={Categories={'ALLUNITS'},TransportReturn='base'},
                GetPlatoonUnits=function() return {unit} end,Stop=function() stopped=true end,
                GetBrain=function() return brain end,GetPlatoonPosition=function() return {0,0,0} end,
                MoveToLocation=function() moved=true end}
        """)
        lua.execute(adapt_loops(src));lua.execute('CaptureAI(p)')
        self.assertTrue(lua.eval('stopped'))
        self.assertFalse(lua.eval('moved'))

    def test_faf_command_enums(self):
        path=ROOT/'.cache/fa/lua/sim/commands/shared.lua'
        if not path.exists():
            self.skipTest('requires exact FAF f643861 source at .cache/fa')
        text=path.read_text()
        self.assertRegex(text, r'\[2\]\s*=\s*\{\s*Type = "Move"')
        self.assertRegex(text, r'\[4\]\s*=\s*\{\s*Type = "FormMove"')


if __name__ == '__main__':
    unittest.main(verbosity=2)
