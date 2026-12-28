#!/usr/bin/env python3
"""Build FACTORYBATCH1.0 v47 from the published v43 archive.

v47 exists because of `game_28251332`: 21 bonus-engineer orders between t=104 and
t=367, every one of them from the air factory at T3_Air, while the land factory
sat behind a queue of 7.9 and never received an order. Eight registered factories
were being staffed by a single builder issuing a single unit per 10-second PBM
pass. The quota was not the problem - it was full at 20/20 the whole time.

The change is one order per eligible factory, using the stock PBM "one per
factory" mode (`min = -1` in the platoon template; `PBMBuildNumFactories`
resolves the size at order time). A batch of N arrives as N units in one platoon,
so `AdoptPlatoon` now adopts each unit individually instead of disbanding
anything that is not exactly one unit.

v44 (air trace), v45 (production trace) and v46 (production trace LocationType
fix) were diagnostic-only test builds that were never meant for the vault, so
this release carries them forward: the v47 archive is v43 plus all four changes.

Inputs are frozen in `campaign-ai-overhaul-audit/fixtures/factorybatch1.0/`, so the archive
stays byte-reproducible after later releases edit the tree. The published
v30-v43 archives are never modified.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v43.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v47.zip'
FROZEN = ROOT / 'campaign-ai-overhaul-audit' / 'fixtures' / 'factorybatch1.0'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit' / 'evidence' / 'factorybatch-archive-manifest.json'
BASE_SHA = 'ebd5c5888d96069eeb1cd939b208631ef66bc77a273ef6e558a46b0bdecb51d9'
PREFIX = 'Campaign_AI_Overhaul/'

# Files that change relative to the published v43 archive.
TOUCHED = [
    'Changelog.md',
    'hook/lua/AI/OpAI/BaseManager.lua',
    'hook/lua/aibrains/campaign-ai.lua',
    'lua/AI/LobbyOptions/LobbyOptions.lua',
    'lua/CoopBonusFactoryEngineers.lua',
    'mod_info.lua',
]
# New modules introduced by v44/v45 and carried in v47.
ADDED = [
    'lua/CoopAirUnitTrace.lua',
    'lua/CoopProductionTrace.lua',
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    data = BASELINE.read_bytes()
    if sha(data) != BASE_SHA:
        raise SystemExit('Expected exact published v43 folder ZIP (SHA mismatch)')

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)

    after = dict(before)
    for rel in TOUCHED:
        after[PREFIX + rel] = (FROZEN / rel).read_bytes()
    for rel in ADDED:
        assert PREFIX + rel not in before, rel
        after[PREFIX + rel] = (FROZEN / rel).read_bytes()

    # Shipping a stale tree is the failure mode this gate exists for: every frozen
    # file must match the live tree it was cut from, except mod_info.lua, which the
    # release may rewrite (it does not here - v47 ships its own uid/version).
    for rel in TOUCHED + ADDED:
        live = (ROOT / 'Campaign_AI_Overhaul' / rel).read_bytes()
        assert after[PREFIX + rel] == live, 'frozen copy is stale: ' + rel

    changed = sorted(n for n in after if n not in before or after[n] != before[n])
    expected = {PREFIX + rel for rel in TOUCHED + ADDED}
    assert set(changed) == expected, sorted(set(changed) ^ expected)

    # The new identifier must never be compared by exact equality in code: the
    # prefix match is what lets a release only edit mod_info.lua.
    for entry, payload in after.items():
        if entry.startswith(PREFIX) and entry.endswith('.lua'):
            assert b"uid == 'campaign_ai_overhaul_47'" not in payload, entry

    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry, content in sorted(after.items()):
            info = zipfile.ZipInfo(entry, (2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)
    manifest = dict(release='FACTORYBATCH1.0 v47', baseline='UIDPERRELEASE1.0 v43',
                    baseline_sha256=sha(data), output_sha256=sha(result),
                    output_bytes=len(result), uid='campaign_ai_overhaul_47', version=47,
                    uid_match='prefix campaign_ai_overhaul',
                    changed_entries=changed,
                    entries={n: dict(baseline=sha(before[n]) if n in before else None,
                                     output=sha(after[n]))
                             for n in sorted(after)})
    print(f'wrote {OUT} bytes={len(result)} sha256={sha(result)}')
    print(f'changed={len(changed)} entries, added={len(ADDED)}')
    return result, manifest


if __name__ == '__main__':
    _, manifest = build()
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')
