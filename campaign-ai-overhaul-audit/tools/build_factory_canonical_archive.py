#!/usr/bin/env python3
"""Build experimental FACTORYUPGRADE1.0 v34 from the exact published v33 folder ZIP.

Never zip the entire source checkout: its unrelated baseline is older than the
release. No git operations/network access. Existing v33 artifacts stay untouched.
Changed entries are exactly the factory canonical upgrade fallback, the failsafe
warning unit blueprint instrumentation, mod_info and Changelog.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads/Campaign_AI_Overhaul-v33.zip'
BASE_SHA = 'e317d327b31485468a490b3a9b76aa54ce8816b2a6ba4f591e70c862b364c1aa'
OUTPUT = ROOT / 'downloads/Campaign_AI_Overhaul-v34.zip'
PREFIX = 'Campaign_AI_Overhaul/'
# Frozen release inputs, independent of evolving v35+ source.
FIXTURES = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v34'
LOGIC = ['lua/CoopBonusFactoryEngineers.lua', 'hook/lua/AI/OpAI/BaseManager.lua']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(data):
    if sha(data) != BASE_SHA:
        raise ValueError('Expected exact STRUCTUREUPGRADE1.1 v33 folder ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)
    after = dict(before)
    for file in LOGIC + ['mod_info.lua']:
        after[PREFIX + file] = (FIXTURES / Path(file).name).read_bytes()
    name = PREFIX + 'Changelog.md'
    section = (FIXTURES / 'ChangelogSection.md').read_text()
    after[name] = before[name].decode().replace(
        'Changelog\n', 'Changelog\n#FACTORYUPGRADE1.0 ARCHIVE TEST (v34)\n' + section + '\n', 1).encode()
    changed = sorted(n for n in after if after[n] != before[n])
    assert set(changed) == {PREFIX + p for p in LOGIC + ['mod_info.lua', 'Changelog.md']}
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in sorted(after.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    manifest = dict(baseline='STRUCTUREUPGRADE1.1 v33 folder', baseline_sha256=sha(data),
                    output_sha256=sha(result), output_bytes=len(result), changed_entries=changed,
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n])) for n in sorted(after)})
    return result, manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build the reviewed v34 factory canonical upgrade archive.')
    parser.add_argument('--output', default=str(OUTPUT))
    args = parser.parse_args()
    result, manifest = build(BASELINE.read_bytes())
    Path(args.output).write_bytes(result)
    print(json.dumps(manifest, indent=2, sort_keys=True))
