#!/usr/bin/env python3
"""Index relevant literal data assignments; does not parse nested Lua or dynamic values."""
import csv, re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
mod=ROOT/'Campaign_AI_Overhaul'
keys='BuilderName PlatoonTemplate PlatoonAIPlan PlatoonAIFunction PlatoonAddFunctions PlatoonBuildCallbacks PlatoonAddBehaviors PlatoonAddPlans BuildConditions AttackConditions InstanceCount Priority PlatoonType RequiresConstruction BuildTimeOut LocationType ChildrenType PlatoonData BuildStructures CategoriesBeingBuilt AttackChain LandingChain PatrolChain TransportReturn LockTimer NumBuilding BeingBuiltCategories AssistRange'.split()
pat=re.compile(r'\b('+'|'.join(keys)+r')\s*=')
out=ROOT/'campaign-ai-overhaul-audit/MOD-DATA-INDEX.csv'
base='https://github.com/IntenceResearching/PrivateStuff/blob/1fc26b0/'
with out.open('w',newline='',encoding='utf-8') as stream:
 w=csv.writer(stream);w.writerow(['file','line','field','source_line','url'])
 for path in sorted(mod.rglob('*.lua')):
  block=False
  for n,line in enumerate(path.read_text(errors='replace').splitlines(),1):
   s=line.strip()
   if block:
    if ']]' in s:block=False
    continue
   if s.startswith('--[['):
    if ']]' not in s[4:]:block=True
    continue
   if s.startswith('--'):continue
   for match in pat.finditer(line):
    rel=path.relative_to(ROOT).as_posix()
    w.writerow([rel,n,match.group(1),s,base+rel+'#L'+str(n)])
print(out)
