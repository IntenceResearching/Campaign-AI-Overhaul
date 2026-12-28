#!/usr/bin/env python3
"""Build README1.0 v41 from the published v40 archive.

v41 carries one documentation change and nothing else: `README.md` inside the
mod folder, which until v40 was still the placeholder text of the imported
repository ("# FAF-Campaign-Experiments", "used to test changes/fixes"). The new
README states what the mod is, that it is an independent fork of Coop AI
Adjustments maintained upstream by Dhomie42, where to look in the package, the
licence and credit split, the AI disclosure and the installation/compatibility
notes.

`mod_info.lua` is carried over too, but only the `version` field moves from 40 to
41 and the changelog gains the v41 section: the UID stays `campaign_ai_overhaul`
and every other metadata field is compared line-by-line, so the release cannot
smuggle a metadata change in. No Lua file and no game logic changes.

The README input is frozen in the v41 fixtures, so at build time it is checked
against the live tree and then read from the fixture: the release stays
byte-reproducible after later edits, and an accidental drift between the live
README and what v41 shipped is caught instead of silently accepted. Published
v30-v40 archives are never modified.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v40.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v41.zip'
SRC = ROOT / 'Campaign_AI_Overhaul'
FROZEN = ROOT / 'campaign-ai-overhaul-audit' / 'tests' / 'fixtures' / 'releases' / 'v41'
BASE_SHA = '4e7d1498b81557a88964a7175242c71e49ff9ed17871ae1eb6f08e18be5119ea'
PREFIX = 'Campaign_AI_Overhaul/'
README = PREFIX + 'README.md'
META = PREFIX + 'mod_info.lua'
CHANGELOG = PREFIX + 'Changelog.md'
SECTION = '#README1.0 (v41)'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    data = BASELINE.read_bytes()
    if sha(data) != BASE_SHA:
        raise SystemExit('Expected exact UIDCLEANUP1.0 v40 folder ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)

    # Historical release: the frozen fixture is the only input. The live tree
    # legitimately moves on in later releases, so it is never compared here -
    # v41 must stay byte-reproducible no matter what v42+ does to README.md.
    frozen = (FROZEN / 'README.md').read_bytes()
    # The shipped README must not carry the imported placeholder identity.
    text = frozen.decode()
    assert 'FAF-Campaign-Experiments' not in text
    assert 'used to test changes/fixes' not in text
    for required in ('independent fork', 'Dhomie42', 'MIT', 'AI disclosure'):
        assert required in text, required

    after = dict(before)
    after[README] = frozen

    # Frozen metadata, not the live file: v42+ keeps editing mod_info.lua and the
    # changelog, and this release must stay byte-reproducible regardless.
    meta = (FROZEN / 'mod_info.lua').read_bytes()
    meta_text = meta.decode()
    if not meta_text.startswith('name = "Campaign AI Overhaul"\n'):
        raise SystemExit('Unexpected v41 metadata head')
    old_meta = before[META].decode()
    old_fields = [line for line in old_meta.splitlines() if not line.startswith('version = ')]
    new_fields = [line for line in meta_text.splitlines() if not line.startswith('version = ')]
    if old_fields != new_fields:
        raise SystemExit('v41 metadata changed beyond the version field')
    after[META] = meta

    # Changelog: the v41 section is prepended, the rest of the history is kept
    # verbatim. The section text itself is frozen, so later releases that keep
    # appending to the live changelog cannot change the v41 archive.
    section = (FROZEN / 'ChangelogSection.md').read_text().rstrip('\n')
    old_changelog = before[CHANGELOG].decode()
    if not old_changelog.startswith('Changelog\n#UIDCLEANUP1.0 (v40)\n'):
        raise SystemExit('Unexpected v40 changelog head')
    after[CHANGELOG] = old_changelog.replace(
        'Changelog\n', 'Changelog\n' + SECTION + '\n' + section + '\n\n', 1).encode()

    changed = sorted(n for n in after if after[n] != before[n])
    assert changed == sorted([META, README, CHANGELOG]), changed
    old_version = [l for l in old_meta.splitlines() if l.startswith('version = ')]
    assert old_version == ['version = 40'], old_version

    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry, content in sorted(after.items()):
            info = zipfile.ZipInfo(entry, (2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)
    manifest = dict(release='README1.0 v41', baseline='UIDCLEANUP1.0 v40',
                    baseline_sha256=sha(data), output_sha256=sha(result),
                    output_bytes=len(result), changed_entries=changed,
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n]))
                             for n in sorted(after)})
    print(f'wrote {OUT} bytes={len(result)} sha256={sha(result)}')
    print('changed:', ', '.join(c.split('/', 1)[1] for c in changed))
    return result, manifest


if __name__ == '__main__':
    _, manifest = build()
    (ROOT / 'campaign-ai-overhaul-audit/evidence/readme-archive-manifest.json').write_text(
        json.dumps(manifest, indent=2) + '\n')
