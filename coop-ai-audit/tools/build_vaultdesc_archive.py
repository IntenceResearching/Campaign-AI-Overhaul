#!/usr/bin/env python3
"""Build VAULTDESC1.0 + STRUCTUREFACTORYSKIP1.1 v39 from the published v38 archive.

v39 carries two reviewed changes on top of the exact published v38 folder ZIP:

1. STRUCTUREFACTORYSKIP1.1 - the non-factory auto-upgrade pass no longer latches
   when factories are upgrading (game_28250996). Only this one module changes.
2. VAULTDESC1.0 - the mod description is rewritten to the FAF vault rules: what
   the mod is first, the MIT license of the fork, an explicit AI-assistance
   disclosure, full attribution and the compatibility warning last, with no
   version or test marker.

Published v30-v38 archives are never modified. Historic builders keep their own
frozen v37 inputs, so v37 and v38 stay byte-reproducible.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v38.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v39.zip'
SRC = ROOT / 'Coop_AI_Mod'
EXPECTED_BASE_SHA = 'f95abd408d3210e145fa42d80b512e9e45511c9a98e310f1287714a06af2205c'
PREFIX = 'Campaign_AI_Overhaul/'
# Game logic that changed in v39 (everything else stays byte-identical to v38).
LOGIC = ['lua/CoopStructureAutoUpgrade.lua']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    data = BASELINE.read_bytes()
    if sha(data) != EXPECTED_BASE_SHA:
        raise SystemExit('Expected exact CONFLICTWARN1.0 v38 folder ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)
    after = dict(before)
    for rel in LOGIC:
        after[PREFIX + rel] = (SRC / rel).read_bytes()
    after[PREFIX + 'mod_info.lua'] = (SRC / 'mod_info.lua').read_bytes()
    name = PREFIX + 'Changelog.md'
    source = (SRC / 'Changelog.md').read_text()
    section = source.split('#VAULTDESC1.0 (v39)\n', 1)[1].rstrip('\n')
    section = section.split('\n\n#', 1)[0] + '\n\n#STRUCTUREFACTORYSKIP1.1 (v39)' \
        + source.split('#STRUCTUREFACTORYSKIP1.1 (v39)', 1)[1].split('\n\n#', 1)[0].rstrip('\n')
    after[name] = before[name].decode().replace(
        'Changelog\n', 'Changelog\n#VAULTDESC1.0 (v39)\n' + section + '\n', 1).encode()
    changed = sorted(n for n in after if after[n] != before[n])
    assert set(changed) == {PREFIX + rel for rel in LOGIC + ['mod_info.lua', 'Changelog.md']}
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in sorted(after.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)
    manifest = dict(release='VAULTDESC1.0 + STRUCTUREFACTORYSKIP1.1 v39',
                    baseline='CONFLICTWARN1.0 v38', baseline_sha256=sha(data),
                    output_sha256=sha(result), output_bytes=len(result),
                    changed_entries=sorted(changed),
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n]))
                             for n in sorted(after)})
    print(f'wrote {OUT} bytes={len(result)} sha256={sha(result)}')
    print('changed:', ', '.join(sorted(c.split('/', 1)[1] for c in changed)))
    return result, manifest


if __name__ == '__main__':
    _, manifest = build()
    (ROOT / 'coop-ai-audit/evidence/vaultdesc-archive-manifest.json').write_text(
        json.dumps(manifest, indent=2) + '\n')
