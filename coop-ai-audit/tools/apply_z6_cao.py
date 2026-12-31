#!/usr/bin/env python3
"""Apply Z6 (CoopRandom as the single engine-RNG entry point) across CAO.

Zones (base package; Z6a/Z6b scouting stays for a separate in-game commit):
  Z6c/d  hook/lua/AI/OpAI/aiarchetype-balanced.lua :34/:56/:59
  Z6e    hook/lua/editor/MiscBuildConditions.lua   :34
  Z6f    hook/lua/aibrains/campaign-ai.lua         alias :5, call :585
  Z6g    hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua  alias :78, call :780
  Z6h    hook/lua/ScenarioPlatoonAI.lua            alias :20 (no call sites)

The two files without a Z0 self-mod resolve (aiarchetype-balanced,
MiscBuildConditions) get the verbatim ResolveSelfMod helper plus a
location-based import, because mod lua files are reachable only through
the resolved mod location (the reason Z0 exists at all).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAO = ROOT / 'Campaign_AI_Overhaul'

HELPER = Path(__file__).with_name('apply_z0_cao.py').read_text(encoding='utf-8')
HELPER = HELPER[HELPER.index("HELPER = '''") + len("HELPER = '''"):HELPER.index("'''\n\n\n")]
HELPER = HELPER.replace('-- [DESYNC-FIX Z0]', '-- [DESYNC-FIX Z6]', 1)
assert 'ResolveSelfMod' in HELPER and HELPER.count('local function ResolveSelfMod') == 1

SELFMOD_BLOCK = HELPER + """
local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
local CoopRandom = selfMod and import(selfMod.location .. '/lua/CoopRandom.lua') or false

"""


def edit(rel, inserts, replaces):
    p = CAO / rel
    src = p.read_bytes()
    if b'CoopRandom.Int(' in src or b'CoopRandom.OfArray(' in src:
        print(f'skip (already applied): {rel}')
        return
    block = SELFMOD_BLOCK.encode('utf-8')
    changed = False
    for anchor, count in inserts:
        anchor_b = anchor.encode('utf-8')
        found = src.count(anchor_b)
        assert found == count, f'{rel}: anchor {anchor[:60]!r} found {found}, want {count}'
        src = src.replace(anchor_b, block + anchor_b, count)
        changed = True
    for old, new, count in replaces:
        old_b, new_b = old.encode('utf-8'), new.encode('utf-8')
        found = src.count(old_b)
        if found == 0:
            # Already in the final state: a removal whose old text is gone,
            # or a replacement whose new text is present (verbatim, possibly
            # extended by in-place marker comments elsewhere). Nothing to do.
            if not new_b or new_b in src:
                print(f'  already applied: {rel}: {old[:50]!r}')
                continue
            raise AssertionError(
                f'{rel}: pattern {old[:70]!r} found 0 and its result is absent')
        assert found == count, f'{rel}: pattern {old[:70]!r} found {found}, want {count}'
        src = src.replace(old_b, new_b, count)
        changed = True
    if changed:
        p.write_bytes(src)
        print(f'ok: {rel}')
    else:
        print(f'skip (already applied, no change): {rel}')


# --- Z6c/Z6d: aiarchetype-balanced -------------------------------------------
edit('hook/lua/AI/OpAI/aiarchetype-balanced.lua',
     [("local AIBuildUnits = import('/lua/ai/aibuildunits.lua')\n", 1)],
     [('        return Random(1, 100)\n', '        return CoopRandom.Int(1, 100)\n', 1),
      ('        return Random(50, 52)\n', '        return CoopRandom.Int(50, 52)\n', 1),
      ('        return Random(50, 60)\n', '        return CoopRandom.Int(50, 60)\n', 1)])

# --- Z6e: MiscBuildConditions -------------------------------------------------
edit('hook/lua/editor/MiscBuildConditions.lua',
     [("local AIUtils = import(\"/lua/ai/aiutilities.lua\")\n", 1)],
     [('    local num = Random(minNumber, maxNumber)\n',
       '    local num = CoopRandom.Int(minNumber, maxNumber)\n', 1)])

# --- Z6f: campaign-ai ----------------------------------------------------------
edit('hook/lua/aibrains/campaign-ai.lua',
     [],
     [('local TableRandom = table.random\n', '', 1),
      ('local CoopBaseReclaim\n',
       'local CoopBaseReclaim\nlocal CoopRandom\n', 1),
      ("    CoopProd = import(selfMod.location .. '/lua/CoopProductionTrace.lua')\n",
       "    CoopProd = import(selfMod.location .. '/lua/CoopProductionTrace.lua')\n"
       "    CoopRandom = import(selfMod.location .. '/lua/CoopRandom.lua')\n", 1),
      ('local BuilderData = TableRandom(PossibleBuilders)\n',
       'local BuilderData = CoopRandom.OfArray(PossibleBuilders)\n', 1)])

# --- Z6g: BaseManagerPlatoonThreads --------------------------------------------
edit('hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua',
     [],
     [('local TableRandom = table.random\n', '', 1),
      ('local CoopBonusFactoryEngineers\n', 'local CoopBonusFactoryEngineers\nlocal CoopRandom\n', 1),
      ("    CoopBonusFactoryEngineers = import(selfMod.location .. '/lua/CoopBonusFactoryEngineers.lua')\n",
       "    CoopBonusFactoryEngineers = import(selfMod.location .. '/lua/CoopBonusFactoryEngineers.lua')\n"
       "    CoopRandom = import(selfMod.location .. '/lua/CoopRandom.lua')\n", 1),
      ('\t\tunitName = TableRandom(selectedBuild.name)\n',
       '\t\tunitName = CoopRandom.OfArray(selectedBuild.name)\n', 1)])

# --- Z6h: ScenarioPlatoonAI ------------------------------------------------------
edit('hook/lua/ScenarioPlatoonAI.lua',
     [],
     [('local TableRandom = table.random\n', '', 1)])

print('Z6 CAO: all edits applied')
