#!/usr/bin/env python3
"""Build PBMCLEANUP1.0 v50 from the published v49 archive.

v50 fixes one line of logic that had silently diverged from upstream FAF.
`PBMBuildNumFactories` prunes template squads whose build quantity resolved to
zero, and the fork iterated forward while deleting. Two adjacent zero squads
leave the second behind, it keeps its negative minimum, `PBMFormPlatoons` flips
that to 1, and the row becomes min=1/max=0 - unformable forever.

game 28243021 recorded exactly that loop on the T3 bomber reaction. Upstream
f643861 walks backwards. Now so does this fork.

Inputs are frozen in `campaign-ai-overhaul-audit/fixtures/pbmcleanup1.0/`. Published v30-v49
archives are never modified.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v49.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v50.zip'
FROZEN = ROOT / 'campaign-ai-overhaul-audit' / 'fixtures' / 'pbmcleanup1.0'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit' / 'evidence' / 'pbmcleanup-archive-manifest.json'
BASE_SHA = 'bb7f4461af2fc8c71de03a97b0a108a93d2f1dad3a50f2950b570d5300b16d03'
PREFIX = 'Campaign_AI_Overhaul/'

TOUCHED = [
    'Changelog.md',
    'hook/lua/aibrains/campaign-ai.lua',
    'mod_info.lua',
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    data = BASELINE.read_bytes()
    if sha(data) != BASE_SHA:
        raise SystemExit('Expected exact published v49 folder ZIP (SHA mismatch)')

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)

    after = dict(before)
    for rel in TOUCHED:
        after[PREFIX + rel] = (FROZEN / rel).read_bytes()

    for rel in TOUCHED:
        live = (ROOT / 'Campaign_AI_Overhaul' / rel).read_bytes()
        assert after[PREFIX + rel] == live, 'frozen copy is stale: ' + rel

    changed = sorted(n for n in after if n not in before or after[n] != before[n])
    expected = {PREFIX + rel for rel in TOUCHED}
    assert set(changed) == expected, sorted(set(changed) ^ expected)

    for entry, payload in after.items():
        if entry.startswith(PREFIX) and entry.endswith('.lua'):
            assert b"uid == 'campaign_ai_overhaul_50'" not in payload, entry

    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry, content in sorted(after.items()):
            info = zipfile.ZipInfo(entry, (2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)
    manifest = dict(release='PBMCLEANUP1.0 v50', baseline='BONUSCAP1.0 v49',
                    baseline_sha256=sha(data), output_sha256=sha(result),
                    output_bytes=len(result), uid='campaign_ai_overhaul_50', version=50,
                    uid_match='prefix campaign_ai_overhaul',
                    changed_entries=changed,
                    entries={n: dict(baseline=sha(before[n]) if n in before else None,
                                     output=sha(after[n]))
                             for n in sorted(after)})
    print(f'wrote {OUT} bytes={len(result)} sha256={sha(result)}')
    print(f'changed={len(changed)} entries')
    return result, manifest


if __name__ == '__main__':
    _, manifest = build()
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')
