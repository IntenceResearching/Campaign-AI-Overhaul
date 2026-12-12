"""Zero-squad cleanup in the actual PBM hook; no FAF engine.

History: this file used to assert the BUG - that forward iteration leaves the
second of two adjacent zero squads behind. game 28243021 showed the consequence
(can_form=false loops in the bomber reaction) and v50 fixes it to match upstream
FAF, so the file now asserts the fixed behaviour. The old assertion is kept as
test_forward_cleanup_would_leak_the_second_row so the regression is still
documented rather than forgotten.
"""
import unittest
from lupa import LuaRuntime
from test_source_probes import MOD, ROOT, adapt_loops

class ZeroSquadRecon(unittest.TestCase):
    def build(self, use_faf_cleanup=False, use_forward_cleanup=False):
        text=(MOD/'aibrains/campaign-ai.lua').read_text()
        start=text.index('PBMBuildNumFactories = function (')
        end=text.index('    PBMPlatoonDestroyed = function(',start)
        source=text[start:end].rsplit('end,',1)[0]+'end'
        source=adapt_loops(source)
        # Ordinary Lua errors on nil indexing; FAF LuaPlus nil access is not
        # modelled here. Keep the cleanup's forward iteration unchanged but guard
        # missing entries so the probe can inspect the skipped zero row.
        source=source.replace('if retTemplate[i][3] == 0 then', 'if retTemplate[i] and retTemplate[i][3] == 0 then')
        if use_forward_cleanup:
            a=source.index('        -- Remove any IDs with 0 as a build quantity.')
            b=source.index('        return retTemplate',a)
            source=source[:a]+'''        for i = 1, TableGetn(retTemplate) do
            if i >= 3 and retTemplate[i] then
                if retTemplate[i][3] == 0 then TableRemove(retTemplate, i) end
            end
        end

'''+source[b:]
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

    def test_hook_removes_both_adjacent_zero_squads(self):
        # Two zero rows sit next to each other: xsa0203 (T2 leftover) and xsa0103.
        # Only the real one survives, and no row is left with max=0.
        l=self.build()
        self.assertEqual(l.eval('#out'),3)
        self.assertEqual(l.eval('out[3][1]'), 'xsa0304')
        self.assertEqual(l.eval('out[3][3]'),8)
        for i in range(1, l.eval('#out')+1):
            self.assertNotEqual(l.eval(f'out[{i}][3]'), 0, f'row {i} survived with max=0')

    def test_forward_cleanup_would_leak_the_second_row(self):
        # Documents the old behaviour without shipping it: this is what the fork
        # did before v50 and what produced min=1/max=0 after PBMFormPlatoons.
        l=self.build(use_forward_cleanup=True)
        self.assertEqual(l.eval('#out'),4)
        self.assertEqual(l.eval('out[4][1]'),'xsa0103')
        self.assertEqual(l.eval('out[4][3]'),0)
        self.assertEqual(l.eval('out[4][2]'),-1)

    def test_reverse_cleanup_removes_both_zero_squads(self):
        l=self.build(use_faf_cleanup=True);self.assertEqual(l.eval('#out'),3)
        self.assertEqual(l.eval('out[3][1]'),'xsa0304');self.assertEqual(l.eval('out[3][3]'),8)
        faf=ROOT/'.cache/fa/lua/aibrains/campaign-ai.lua'
        if faf.exists(): self.assertIn('for i = size, 3, -1 do',faf.read_text())

if __name__=='__main__': unittest.main()
