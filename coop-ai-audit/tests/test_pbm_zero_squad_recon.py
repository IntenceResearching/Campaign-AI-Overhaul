"""Reproduce the zero-squad cleanup in the actual PBM hook; no FAF engine."""
import unittest
from lupa import LuaRuntime
from test_source_probes import MOD, ROOT, adapt_loops

class ZeroSquadRecon(unittest.TestCase):
    def build(self, use_faf_cleanup=False):
        text=(MOD/'aibrains/campaign-ai.lua').read_text()
        start=text.index('PBMBuildNumFactories = function (')
        end=text.index('    PBMPlatoonDestroyed = function(',start)
        source=text[start:end].rsplit('end,',1)[0]+'end'
        source=adapt_loops(source)
        # Ordinary Lua errors on nil indexing; FAF LuaPlus nil access is not
        # modelled here. Keep the cleanup's forward iteration unchanged but guard
        # missing entries so the probe can inspect the skipped zero row.
        source=source.replace('if retTemplate[i][3] == 0 then', 'if retTemplate[i] and retTemplate[i][3] == 0 then')
        if use_faf_cleanup:
            a=source.index('        -- Remove any IDs with 0 as a build quantity.')
            b=source.index('        return retTemplate',a)
            source=source[:a]+'''        for i = TableGetn(retTemplate), 3, -1 do
            if retTemplate[i][3] == 0 then TableRemove(retTemplate,i) end
        end

'''+source[b:]
        l=LuaRuntime();l.execute('''
            TableGetn=function(t) return #t end; TableInsert=table.insert; TableRemove=table.remove
            table.deepcopy=function(obj)
                if type(obj)~='table' then return obj end
                local r={}; for k,v in pairs(obj) do r[k]=table.deepcopy(v) end; return r
            end
            categories={TECH3=3,TECH2=2,FACTORY=1}
            EntityCategoryContains=function(cat,v) return cat==3 end
            AIBuildUnits={UnitBuildCheck=function(bp) return bp.tech end}
            brain={GetUnitBlueprint=function(self,id) return {tech=id=='xsa0304' and 3 or (id=='xsa0203' and 2 or 1)} end}
            local guards={}; for i=1,7 do guards[i]={} end
            fac={{GetGuards=function() return guards end}}
            tpl={'T3Platoon2','',{'xsa0304',-1,1,'Attack','AttackFormation'},
                 {'xsa0203',-1,1,'Attack','AttackFormation'},
                 {'xsa0103',-1,1,'Attack','AttackFormation'}}
        ''');l.execute(source);l.execute("out=PBMBuildNumFactories(brain,tpl,{},'Air',fac)")
        return l

    def test_current_hook_retains_second_adjacent_zero_squad(self):
        l=self.build();self.assertEqual(l.eval('#out'),4)
        self.assertEqual(l.eval('out[3][1]'), 'xsa0304');self.assertEqual(l.eval('out[3][3]'),8)
        self.assertEqual(l.eval('out[4][1]'), 'xsa0103');self.assertEqual(l.eval('out[4][3]'),0)
        # PBMFormPlatoons later changes negative minimum to 1 for CanFormPlatoon.
        self.assertEqual(l.eval('out[4][2]'),-1)

    def test_reverse_cleanup_removes_both_zero_squads(self):
        l=self.build(use_faf_cleanup=True);self.assertEqual(l.eval('#out'),3)
        self.assertEqual(l.eval('out[3][1]'),'xsa0304');self.assertEqual(l.eval('out[3][3]'),8)
        faf=ROOT/'.cache/fa/lua/aibrains/campaign-ai.lua'
        if faf.exists(): self.assertIn('for i = size, 3, -1 do',faf.read_text())

if __name__=='__main__': unittest.main()
