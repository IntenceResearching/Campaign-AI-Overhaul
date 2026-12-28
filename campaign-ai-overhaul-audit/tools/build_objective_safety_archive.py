#!/usr/bin/env python3
"""Patch the exact 5657294 release, without importing older source dispatch/menu.

The current branch predates attackpressure and its diagnostic-menu refactor.
Keep that release's unrelated files byte-identical, and assert the common bonus
integration files match source. No network access or branch changes are made.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASE_COMMIT = '5657294d4d991de8c3b552c9d6dd59c03f9e95c9'
BASE_PATH = 'downloads/Campaign_AI_Overhaul-bonus-factory-engineers-test.zip'
# Filled from the reviewed historical release, NOT from caller input.
BASE_SHA256 = 'cdf468ff6996ea92bee0938c26e56f68518930d8f041e734cd6e1a2abbd835f1'
PREFIX = 'Coop_AI_Mod/'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def option_block(text):
    start = text.rfind('    {', 0, text.index('label = "Experimental bonus factory engineers'))
    end = text.index('    {\n        default = 1,\n        label = "Experimental use available pool engineers first"', start)
    return text[start:end]


def build(data):
    if 'version = 30' not in (ROOT / PREFIX / 'mod_info.lua').read_text():
        raise ValueError('Historical v30 builder requires v30 source. For v31 use build_bonus_guard_archive.py; do not overwrite the v30 baseline.')
    if sha(data) != BASE_SHA256:
        raise ValueError('Expected the exact 5657294 archive (SHA-256 mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        before = {i.filename: archive.read(i) for i in archive.infolist() if not i.is_dir()}
    after = dict(before)
    # These source files were imported ONLY from the bonus-engineer integration.
    for name in ['hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua',
                 'hook/lua/editor/BaseManagerBuildConditions.lua']:
        assert before[PREFIX + name] == (ROOT / PREFIX / name).read_bytes(), name
    for name in ['hook/lua/AI/OpAI/BaseManager.lua', 'lua/CoopBonusFactoryEngineers.lua',
                 'hook/lua/sim/Unit.lua', 'hook/lua/SimObjectives.lua', 'lua/CoopObjectiveTracking.lua',
                 'lua/CoopUnitReplacement.lua', 'hook/lua/sim/units/FactoryUnit.lua',
                 'hook/lua/sim/units/StructureUnit.lua']:
        after[PREFIX + name] = (ROOT / PREFIX / name).read_bytes()
    name = 'lua/AI/LobbyOptions/LobbyOptions.lua'
    old = before[PREFIX + name].decode()
    new = (ROOT / PREFIX / name).read_text()
    after[PREFIX + name] = old.replace(option_block(old), option_block(new)).encode()
    name = 'mod_info.lua'
    old = before[PREFIX + name].decode().replace('[ATTACKPRESSURE1.3 TEST]', '[OBJECTIVETRACKING1.1 TEST]')
    old = old.replace('version = 27', 'version = 30')
    start, end = old.index('description = '), old.index('\nauthor =')
    after[PREFIX + name] = (old[:start] + 'description = "UNOFFICIAL OBJECTIVETRACKING1.1 ARCHIVE TEST. Common replacement registry with stock objective adapter; completed upgrade-state context supports missing order arguments. Auto-upgrade enabled in lobby. Custom mission tracking is not universally supported. Based on 5657294; attackpressure/diagnostics unchanged. Same UID: replace old copy."' + old[end:]).encode()
    name = 'Changelog.md'
    section = (ROOT / PREFIX / name).read_text().split('#OBJECTIVETRACKING1.1 TEST\n', 1)[1].split('\n#', 1)[0]
    # Avoid claiming that this archived variant has the older source baseline.
    section = '\n'.join(line for line in section.splitlines() if 'Imported only' not in line)
    old = before[PREFIX + name].decode()
    after[PREFIX + name] = old.replace('Changelog\n', 'Changelog\n#OBJECTIVETRACKING1.1 ARCHIVE TEST\n' + section + '\n\n', 1).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, content in sorted(after.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content)
    result = buffer.getvalue()
    manifest = dict(baseline_commit=BASE_COMMIT, baseline_path=BASE_PATH,
                    baseline_sha256=sha(data), output_sha256=sha(result),
                    changed_entries=[n for n in sorted(after) if after[n] != before.get(n)],
                    entries={n: dict(baseline=sha(before[n]) if n in before else None, output=sha(after[n])) for n in sorted(after)})
    return result, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, help='Exact original ZIP; otherwise read historical git blob')
    parser.add_argument('--output', type=Path, default=ROOT / BASE_PATH)
    args = parser.parse_args()
    data = args.baseline.read_bytes() if args.baseline else subprocess.check_output(
        ['git', 'show', f'{BASE_COMMIT}:{BASE_PATH}'], cwd=ROOT)
    result, manifest = build(data)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(result)
    path = ROOT / 'campaign-ai-overhaul-audit/evidence/mission-objective-archive-manifest.json'
    path.write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'{args.output}: {len(result)} bytes; sha256={sha(result)}')
    print('Changed entries:', ', '.join(manifest['changed_entries']))


if __name__ == '__main__':
    main()
