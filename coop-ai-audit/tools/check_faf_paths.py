"""Check literal Lua module references against a FAF tree (one git path per line).

Usage: gh api 'repos/FAForever/fa/git/trees/f643861?recursive=1' --jq '.tree[].path' |
       python coop-ai-audit/tools/check_faf_paths.py
Not a Lua parser: dynamic expressions, symbols and engine-provided assets need separate checks.
"""
import re
import sys
from pathlib import Path

mod = Path(__file__).resolve().parents[2] / 'Campaign_AI_Overhaul'
faf = {p.strip().lower() for p in sys.stdin}
if 'lua/sim/scenarioutilities.lua' not in faf:
    sys.exit('Missing FAF tree or unexpected input')
local = {p.relative_to(mod).as_posix().lower() for p in mod.rglob('*.lua')}
unknown = []
verified = set()
for file in sorted(mod.rglob('*.lua')):
    for line_no, line in enumerate(file.read_text(encoding='latin1').splitlines(), 1):
        code = line.partition('--')[0]
        for match in re.finditer(r'''['"]/(lua/[^'"\n]+\.lua)['"]''', code, re.I):
            path = match[1].lower()
            relative = code[:match.start()].rstrip().endswith('..')
            if relative and path in local or not relative and path in faf:
                verified.add((relative, path))
            elif not relative and path == 'lua/templatenames.lua' and file.name == 'BaseManagerEngineerBuilders.lua':
                # Same import in FAF's corresponding hook target; absent from FAF Git, not proof of runtime absence.
                continue
            else:
                unknown.append(f'{file.relative_to(mod)}:{line_no}: {path}')
print(f'{len(verified)} distinct literal path/namespace pairs verified; {len(unknown)} unresolved')
if unknown:
    sys.exit('\n'.join(unknown))
