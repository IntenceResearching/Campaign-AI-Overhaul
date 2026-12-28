#!/usr/bin/env python3
"""Build experimental UIDCHANGE1.0 v35 from the exact published v34 folder ZIP.

Never zip the entire source checkout: its unrelated baseline is older than the
release (the archive chain carries the released attackpressure integration that
the source tree lacks). No git operations/network access. The v34 artifact stays
untouched. The change is exactly the mod UID: every shipped entry that carries
the inherited uid switches to the independent one by byte replacement, so no
released behavior changes. mod_info comes from source (new UID + version 35)
and Changelog documents the split.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads/Campaign_AI_Overhaul-v34.zip'
BASE_SHA = '822921ea33b498770d592c1e463102387e74dd86f90d5c7c87fe90f94981bc3b'
OUTPUT = ROOT / 'downloads/Campaign_AI_Overhaul-v35.zip'
PREFIX = 'Campaign_AI_Overhaul/'
# Frozen release inputs, independent of evolving v36+ source.
FIXTURES = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v35'
OLD_UID = b'coop_ai_mod_v21'
NEW_UID = b'campaign_ai_overhaul_v34'
# All released entries that carry the UID: ten source-tracked modules plus six
# released attackpressure hooks that exist only in the archive chain.
UID_CODE = ['hook/lua/AI/AttackManager.lua', 'hook/lua/AI/OpAI/AirAttacks_EditorFunctions.lua',
            'hook/lua/AI/OpAI/BaseManager.lua', 'hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua',
            'hook/lua/AI/OpAI/BasicLandAttack_EditorFunctions.lua', 'hook/lua/AI/OpAI/GenerateNaval.lua',
            'hook/lua/AI/OpAI/LandAssault_EditorFunctions.lua', 'hook/lua/AI/OpAI/NavalAttacks_EditorFunctions.lua',
            'hook/lua/AI/OpAI/lightairattack_EditorFunctions.lua', 'hook/lua/SimObjectives.lua',
            'hook/lua/aibrains/campaign-ai.lua', 'hook/lua/editor/BaseManagerBuildConditions.lua',
            'hook/lua/sim/units/FactoryUnit.lua', 'hook/lua/sim/units/StructureUnit.lua',
            'lua/CoopBonusFactoryEngineers.lua', 'lua/CoopStructureAutoUpgrade.lua']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(data):
    if sha(data) != BASE_SHA:
        raise ValueError('Expected exact FACTORYUPGRADE1.0 v34 folder ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)
    after = dict(before)
    for file in UID_CODE:
        name = PREFIX + file
        after[name] = before[name].replace(OLD_UID, NEW_UID)
        assert after[name] != before[name], name
    after[PREFIX + 'mod_info.lua'] = (FIXTURES / 'mod_info.lua').read_bytes()
    name = PREFIX + 'Changelog.md'
    section = (FIXTURES / 'ChangelogSection.md').read_text()
    after[name] = before[name].decode().replace(
        'Changelog\n', 'Changelog\n#UIDCHANGE1.0 ARCHIVE TEST (v35)\n' + section + '\n', 1).encode()
    changed = sorted(n for n in after if after[n] != before[n])
    assert set(changed) == {PREFIX + p for p in UID_CODE + ['mod_info.lua', 'Changelog.md']}
    for name, content in after.items():
        if name.endswith('Changelog.md'):
            continue
        assert OLD_UID not in content, name
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in sorted(after.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    manifest = dict(baseline='FACTORYUPGRADE1.0 v34', baseline_sha256=sha(data),
                    output_sha256=sha(result), output_bytes=len(result), changed_entries=changed,
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n])) for n in sorted(after)})
    return result, manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build the reviewed v35 independent-UID archive.')
    parser.add_argument('--output', default=str(OUTPUT))
    args = parser.parse_args()
    result, manifest = build(BASELINE.read_bytes())
    Path(args.output).write_bytes(result)
    print(json.dumps(manifest, indent=2, sort_keys=True))
