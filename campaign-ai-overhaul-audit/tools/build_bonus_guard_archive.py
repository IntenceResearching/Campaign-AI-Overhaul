#!/usr/bin/env python3
"""Build BONUSGUARD1.0 v31 from the exact, preserved v30 ZIP; patch four files.

Never zip the entire source checkout: its unrelated baseline is older than the
release. No git operations/network access. Existing v30 artifact is untouched.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads/Campaign_AI_Overhaul-bonus-factory-engineers-test.zip'
BASE_SHA = '667696322d474ae017a5cfb2579acc30198b447841d86d97fb1a85c01e78222e'
OUTPUT = ROOT / 'downloads/Campaign_AI_Overhaul-bonus-guard-loans-test.zip'
PREFIX = 'Coop_AI_Mod/'
# Frozen release inputs, independent of evolving v34+ source.
FIXTURES = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v31'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(data):
    if sha(data) != BASE_SHA:
        raise ValueError('Expected exact OBJECTIVETRACKING1.1 v30 ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        before = {i.filename: archive.read(i) for i in archive.infolist() if not i.is_dir()}
    after = dict(before)
    name = 'lua/CoopBonusFactoryEngineers.lua'
    after[PREFIX + name] = (FIXTURES / 'CoopBonusFactoryEngineers.lua').read_bytes()
    name = 'lua/AI/LobbyOptions/LobbyOptions.lua'
    source = (FIXTURES / 'LobbyOptions.lua').read_text()
    marker = '    {\n        default = 2,\n        label = "Bonus factory engineers: temporary construction guard"'
    end_marker = '    {\n        default = 1,\n        label = "Experimental use available pool engineers first"'
    block = source[source.index(marker):source.index(end_marker, source.index(marker))]
    old = before[PREFIX + name].decode()
    assert old.count(end_marker) == 1 and 'CoopBonusConstructionGuard' not in old
    after[PREFIX + name] = old.replace(end_marker, block + end_marker, 1).encode()
    name = 'mod_info.lua'
    old = before[PREFIX + name].decode().replace('OBJECTIVETRACKING1.1', 'BONUSGUARD1.0').replace('version = 30', 'version = 31')
    a, b = old.index('description = '), old.index('\nauthor =')
    after[PREFIX + name] = (old[:a] + 'description = "UNOFFICIAL BONUSGUARD1.0 ARCHIVE TEST. Nearest X/Z guard-only construction loans preserve bonus factory membership. Bounded selection; no path checks. v30 objective tracking and attackpressure retained. Same UID: replace old copy."' + old[b:]).encode()
    name = 'Changelog.md'
    section = (FIXTURES / 'ChangelogSection.md').read_text()
    after[PREFIX + name] = before[PREFIX + name].decode().replace('Changelog\n', 'Changelog\n#BONUSGUARD1.0 ARCHIVE TEST\n' + section + '\n', 1).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, content in sorted(after.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content)
    result = buffer.getvalue()
    changed = [n for n in sorted(after) if before.get(n) != after[n]]
    assert set(changed) == {PREFIX + n for n in ['Changelog.md', 'mod_info.lua',
        'lua/CoopBonusFactoryEngineers.lua', 'lua/AI/LobbyOptions/LobbyOptions.lua']}
    manifest = dict(baseline='OBJECTIVETRACKING1.1 v30', baseline_sha256=sha(data),
                    output_sha256=sha(result), output_bytes=len(result), changed_entries=changed,
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n])) for n in sorted(after)})
    return result, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=BASELINE)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    result, manifest = build(args.baseline.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(result)
    (ROOT / 'campaign-ai-overhaul-audit/evidence/bonus-guard-archive-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'{args.output}: {len(result)} B SHA-256 {sha(result)}')
    print('Changed entries: ' + ', '.join(manifest['changed_entries']))


if __name__ == '__main__':
    main()
