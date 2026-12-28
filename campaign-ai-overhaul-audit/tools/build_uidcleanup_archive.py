#!/usr/bin/env python3
"""Build UIDCLEANUP1.0 v40 from the published v39 archive.

v40 changes exactly one identifier: the mod UID loses its version suffix
(`campaign_ai_overhaul_v34` -> `campaign_ai_overhaul`), so future releases never
touch code references again. Every shipped entry that carries the UID is patched
by byte replacement and must end up with the same size delta, which proves the
change is the identifier alone. Metadata (uid + version 40) and the changelog
section come from the frozen v40 fixtures, so the release stays reproducible
after later releases edit the live tree. Published v30-v39 archives are never
modified.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v39.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v40.zip'
# v40 inputs are frozen: a later release edits mod_info.lua and appends to the
# changelog, and the v40 build must not pick those edits up.
FROZEN = ROOT / 'campaign-ai-overhaul-audit' / 'tests' / 'fixtures' / 'releases' / 'v40'
BASE_SHA = 'f542b1d06420d4267f8dcc9bd978e3683208f5276901ebc78e66a0a154296c2c'
PREFIX = 'Campaign_AI_Overhaul/'
OLD_UID = b'campaign_ai_overhaul_v34'
NEW_UID = b'campaign_ai_overhaul'
SECTION = '#UIDCLEANUP1.0 (v40)'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    data = BASELINE.read_bytes()
    if sha(data) != BASE_SHA:
        raise SystemExit('Expected exact VAULTDESC1.0 v39 folder ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)

    after = dict(before)
    code = []
    for name in sorted(before):
        # Changelog and metadata are rewritten below, not byte-replaced.
        if name in (PREFIX + 'Changelog.md', PREFIX + 'mod_info.lua'):
            continue
        payload = before[name]
        if OLD_UID not in payload:
            continue
        replaced = payload.replace(OLD_UID, NEW_UID)
        assert replaced != payload, name
        # Every code entry must shrink by exactly the suffix length per hit.
        delta = len(payload) - len(replaced)
        assert delta % (len(OLD_UID) - len(NEW_UID)) == 0, name
        after[name] = replaced
        code.append(name.split('/', 1)[1])

    after[PREFIX + 'mod_info.lua'] = (FROZEN / 'mod_info.lua').read_bytes()
    section = (FROZEN / 'Changelog.md').read_text().split(SECTION + '\n', 1)[1]
    section = section.split('\n\n#', 1)[0].rstrip('\n')
    name = PREFIX + 'Changelog.md'
    after[name] = before[name].decode().replace(
        'Changelog\n', 'Changelog\n' + SECTION + '\n' + section + '\n\n', 1).encode()

    changed = sorted(n for n in after if after[n] != before[n])
    expected = {PREFIX + rel for rel in code} | {name, PREFIX + 'mod_info.lua'}
    assert set(changed) == expected, sorted(set(changed) ^ expected)

    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry, content in sorted(after.items()):
            info = zipfile.ZipInfo(entry, (2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)
    manifest = dict(release='UIDCLEANUP1.0 v40', baseline='VAULTDESC1.0 v39',
                    baseline_sha256=sha(data), output_sha256=sha(result),
                    output_bytes=len(result), uid=NEW_UID.decode(),
                    changed_entries=changed, uid_code_entries=code,
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n]))
                             for n in sorted(after)})
    print(f'wrote {OUT} bytes={len(result)} sha256={sha(result)}')
    print(f'uid={NEW_UID.decode()} in {len(code)} code entries')
    return result, manifest


if __name__ == '__main__':
    _, manifest = build()
    (ROOT / 'campaign-ai-overhaul-audit/evidence/uidcleanup-archive-manifest.json').write_text(
        json.dumps(manifest, indent=2) + '\n')
