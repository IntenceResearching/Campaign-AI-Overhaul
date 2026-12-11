"""Reproduce bounded audit findings, not proof of execution in FAF."""
import subprocess
import unittest
from lupa import LuaRuntime, LuaError
from test_source_probes import MOD, ROOT


class DocumentedStaticFindings(unittest.TestCase):
    def test_engineer_blueprint_helper_faction_and_tech(self):
        text=(MOD/'AI/OpAI/BaseManager.lua').read_text()
        start=text.index('GetEngineerBlueprintID = function (self, techLevel)')
        end=text.index('\n\t--- Add to the sACU',start)
        src=text[start:end].rsplit('end,',1)[0]+'end'
        lua=LuaRuntime();lua.execute(src)
        lua.execute('s={AIBrain={GetFactionIndex=function() return 1 end}}')
        self.assertEqual(lua.eval('GetEngineerBlueprintID(s,3)'),'ue0105')
        lua.execute('s.AIBrain.GetFactionIndex=function() return 3 end')
        with self.assertRaises(LuaError): lua.eval('GetEngineerBlueprintID(s,1)')

    def test_builders_file_fails_standard_lua50_parser_when_available(self):
        binary=ROOT/'.cache/tools/lua-762c7370376dbd13cd8aeb4d8c8da0bb153269c3/lua'
        if not binary.exists(): self.skipTest('requires standard Lua 5.0 under .cache/tools')
        file=MOD/'AI/OpAI/BaseManagerEngineerBuilders.lua'
        r=subprocess.run([str(binary),'-e',"local f,e=loadfile(%r); if not f then error(e) end" % str(file)],capture_output=True,text=True)
        self.assertNotEqual(r.returncode,0)
        self.assertIn('PlatoonType',r.stderr)


if __name__=='__main__': unittest.main()
