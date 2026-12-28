#!/usr/bin/env python3
"""Build UIDPERRELEASE1.0 v43 from the published v42 archive.

v43 exists because the vault refused the v42 upload: "A mod with UID
`campaign_ai_overhaul` already exists." The engine requires a new `uid` per
version, so the constant UID introduced in v40 made every upload after v40
impossible. v43 changes the identifier to `campaign_ai_overhaul_43` and `version`
to 43.

The identifier is not simply moved back into the code, though - that was the
thing UIDCLEANUP1.0 wanted to avoid. All 20 self-lookups now match on a prefix
instead of an exact UID, so the next release only edits `mod_info.lua`:

    if tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul' then

A prefix match is also what the client itself does when several versions of one
mod are installed: the active copy is found whatever its suffix is. Game logic is
untouched - only the comparison changes.

Inputs are frozen in the v43 fixtures, so the archive stays byte-reproducible
after later releases edit the tree. Published v30-v42 archives are never
modified.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v42.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v43.zip'
SRC = ROOT / 'Campaign_AI_Overhaul'
FROZEN = ROOT / 'campaign-ai-overhaul-audit' / 'tests' / 'fixtures' / 'releases' / 'v43'
BASE_SHA = '4be13304701425c9ed6240bff647800159c16f1d468f8bdf452554fa7de7b3f6'
PREFIX = 'Campaign_AI_Overhaul/'
SECTION = '#UIDPERRELEASE1.0 (v43)'
OLD_UID = b'campaign_ai_overhaul'
NEW_UID = b'campaign_ai_overhaul_43'
OLD_MATCH = b"mod.uid == 'campaign_ai_overhaul'"
NEW_MATCH = b"tostring(mod.uid):sub(1, 20) == 'campaign_ai_overhaul'"
# new identifier is exactly 3 bytes shorter -> the prefix pattern must be 3 longer


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    data = BASELINE.read_bytes()
    if sha(data) != BASE_SHA:
        raise SystemExit('Expected exact LICENSENOTICE1.0 v42 folder ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)

    after = dict(before)
    code = []
    for name in sorted(before):
        if name in (PREFIX + 'Changelog.md', PREFIX + 'mod_info.lua'):
            continue
        payload = before[name]
        if OLD_MATCH not in payload:
            continue
        replaced = payload.replace(OLD_MATCH, NEW_MATCH)
        after[name] = replaced
        code.append(name.split('/', 1)[1])
    assert len(code) == 17, code
    assert sum(before[PREFIX + rel].count(OLD_MATCH) for rel in code) == 20

    after[PREFIX + 'mod_info.lua'] = (FROZEN / 'mod_info.lua').read_bytes()
    # The shipped README states the update rule; v43 changes it, so it ships here.
    after[PREFIX + 'README.md'] = (FROZEN / 'README.md').read_bytes()
    section = (FROZEN / 'ChangelogSection.md').read_text().rstrip('\n')
    name = PREFIX + 'Changelog.md'
    after[name] = before[name].decode().replace(
        'Changelog\n', 'Changelog\n' + SECTION + '\n' + section + '\n\n', 1).encode()

    changed = sorted(n for n in after if after[n] != before[n])
    expected = {PREFIX + rel for rel in code} | {
        name, PREFIX + 'mod_info.lua', PREFIX + 'README.md'}
    assert set(changed) == expected, sorted(set(changed) ^ expected)

    # The new identifier must not survive as an exact match anywhere: the whole
    # point is that a release never needs a code edit again.
    for entry, payload in after.items():
        if entry.startswith(PREFIX) and entry.endswith('.lua'):
            assert b"uid == 'campaign_ai_overhaul_43'" not in payload, entry

    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry, content in sorted(after.items()):
            info = zipfile.ZipInfo(entry, (2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)
    manifest = dict(release='UIDPERRELEASE1.0 v43', baseline='LICENSENOTICE1.0 v42',
                    baseline_sha256=sha(data), output_sha256=sha(result),
                    output_bytes=len(result), uid=NEW_UID.decode(),
                    uid_match='prefix campaign_ai_overhaul',
                    changed_entries=changed, uid_code_entries=code,
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n]))
                             for n in sorted(after)})
    print(f'wrote {OUT} bytes={len(result)} sha256={sha(result)}')
    print(f'uid={NEW_UID.decode()}, prefix match in {len(code)} code entries')
    return result, manifest


if __name__ == '__main__':
    _, manifest = build()
    (ROOT / 'campaign-ai-overhaul-audit/evidence/uidperrelease-archive-manifest.json').write_text(
        json.dumps(manifest, indent=2) + '\n')
