#!/usr/bin/env python3
"""Build CONFLICTWARN1.0 v38 from the published v37 archive.

v38 is metadata only: the mod description carries a compatibility warning about
running Campaign AI Overhaul together with the original Coop AI Adjustments by
Dhomie42 (untested, may error or block game start), the original uid is declared
in the `conflicts` field, and the changelog records the warning. Game logic is
byte-identical to v37. Published v30-v37 archives are never modified.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v37.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v38.zip'
SRC = ROOT / 'Campaign_AI_Overhaul'
# Frozen release inputs: the live tree continues past v38 (v39 fixed the module
# and rewrote the description), so the published v38 artifact stays reproducible.
FIXTURES = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v38'
EXPECTED_BASE_SHA = '75e0bd194eaedb39f2ee420650ed17058a953c7b1bc4e1c4bc47be7866dda582'
PREFIX = 'Campaign_AI_Overhaul/'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    data = BASELINE.read_bytes()
    if sha(data) != EXPECTED_BASE_SHA:
        raise SystemExit('Expected exact OPTIONS1.0 v37 folder ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)
    after = dict(before)
    after[PREFIX + 'mod_info.lua'] = (FIXTURES / 'mod_info.lua').read_bytes()
    name = PREFIX + 'Changelog.md'
    section = (FIXTURES / 'ChangelogSection.md').read_text().rstrip('\n')
    after[name] = before[name].decode().replace(
        'Changelog\n', 'Changelog\n#CONFLICTWARN1.0 TEST (v38)\n' + section + '\n', 1).encode()
    changed = sorted(n for n in after if after[n] != before[n])
    assert set(changed) == {PREFIX + 'mod_info.lua', PREFIX + 'Changelog.md'}
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in sorted(after.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)
    manifest = dict(release='CONFLICTWARN1.0 v38', baseline='OPTIONS1.0 v37',
                    baseline_sha256=sha(data), output_sha256=sha(result),
                    output_bytes=len(result), changed_entries=sorted(changed),
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n]))
                             for n in sorted(after)})
    print(f'wrote {OUT} bytes={len(result)} sha256={sha(result)}')
    print('changed:', ', '.join(sorted(c.split("/", 1)[1] for c in changed)))
    return result, manifest


if __name__ == '__main__':
    _, manifest = build()
    (ROOT / 'campaign-ai-overhaul-audit/evidence/conflictwarn-archive-manifest.json').write_text(
        json.dumps(manifest, indent=2) + '\n')
