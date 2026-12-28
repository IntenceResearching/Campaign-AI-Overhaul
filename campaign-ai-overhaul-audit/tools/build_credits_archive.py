#!/usr/bin/env python3
"""Build experimental CREDITS1.0 v36 from the exact published v35 folder ZIP.

Never zip the entire source checkout: its unrelated baseline is older than the
release. No git operations/network access. The v35 artifact stays untouched.
The change is metadata only: the author shown in the lobby becomes MacJoystick
and the description opens with a fork notice naming the original mod; all
existing credits stay in the description. Game logic is byte-identical to v35.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads/Campaign_AI_Overhaul-v35.zip'
BASE_SHA = '94bdd36e99daf3019dd66dc2572f19b2cb8323efe79cd69f2636792f0a9fb175'
OUTPUT = ROOT / 'downloads/Campaign_AI_Overhaul-v36.zip'
PREFIX = 'Campaign_AI_Overhaul/'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(data):
    if sha(data) != BASE_SHA:
        raise ValueError('Expected exact UIDCHANGE1.0 v35 folder ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)
    after = dict(before)
    # Frozen v36 metadata fixtures: the live tree continues past v36.
    fixture = ROOT / 'campaign-ai-overhaul-audit' / 'tests' / 'fixtures' / 'releases' / 'v36'
    after[PREFIX + 'mod_info.lua'] = (fixture / 'mod_info.lua').read_bytes()
    name = PREFIX + 'Changelog.md'
    section = (fixture / 'ChangelogSection.md').read_text().rstrip('\n')
    after[name] = before[name].decode().replace(
        'Changelog\n', 'Changelog\n#CREDITS1.0 ARCHIVE TEST (v36)\n' + section + '\n', 1).encode()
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
    manifest = dict(baseline='UIDCHANGE1.0 v35', baseline_sha256=sha(data),
                    output_sha256=sha(result), output_bytes=len(result), changed_entries=changed,
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n])) for n in sorted(after)})
    return result, manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build the reviewed v36 credits metadata archive.')
    parser.add_argument('--output', default=str(OUTPUT))
    args = parser.parse_args()
    result, manifest = build(BASELINE.read_bytes())
    Path(args.output).write_bytes(result)
    print(json.dumps(manifest, indent=2, sort_keys=True))
