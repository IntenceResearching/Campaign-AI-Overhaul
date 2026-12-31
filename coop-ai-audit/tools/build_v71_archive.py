#!/usr/bin/env python3
"""Build Campaign_AI_Overhaul v71 from the live mod folder.

v71 is v70 content plus the revenge preset unification in
`lua/CAIOResolve.lua` and `lua/CoopAttackPressure.lua`: the preset
revenge count had two sources of truth - a `Boost` preset field parked
by Apply() in a dead side-channel (ScenarioInfo.CoopAttackPressureBoost,
read by a Boost() with no shipped callers) and a duplicate
REVENGE_PRESET_LIMIT table inside the live reader. Now the preset
field is CoopAttackPressureRevenge, Apply() overwrites the lobby
option like every other preset field, Boost() is the single reader,
and RevengeLimitForPreset() delegates to it. Behavior preserved
exactly (Easy 0 / Medium 1 / Hard 2 / Ultrahard 3; Custom = lobby
option clamped 0-10).

Packages the whole live `Campaign_AI_Overhaul/` folder byte-for-byte:
sorted entries, fixed timestamp, deflated, 0o100644. The manifest
records per-entry SHA-256 against the published v70 baseline so the
delta stays auditable (entries differ from v70 only in Changelog.md,
mod_info.lua, CAIOResolve.lua and CoopAttackPressure.lua). Published
archives are never modified.
"""
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'Campaign_AI_Overhaul'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v71.zip'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v70.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v71-archive-manifest.json'
PREFIX = 'Campaign_AI_Overhaul/'
VERSION = 71
UID = 'campaign_ai_overhaul_71'
ZIP_DATE = (2026, 12, 31, 0, 0, 0)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    mod_info = (SRC / 'mod_info.lua').read_text(encoding='utf-8')
    assert re.search(r'version\s*=\s*71\b', mod_info), 'mod_info version is not 71'
    assert f'uid = "{UID}"' in mod_info, 'mod_info uid is not the v71 uid'

    files = sorted(p for p in SRC.rglob('*') if p.is_file())
    assert files, 'mod folder is empty'
    after = {}
    for path in files:
        rel = path.relative_to(SRC).as_posix()
        assert '..' not in Path(rel).parts
        after[PREFIX + rel] = path.read_bytes()

    before = {}
    if BASELINE.exists():
        with zipfile.ZipFile(BASELINE) as z:
            before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}

    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry, content in sorted(after.items()):
            info = zipfile.ZipInfo(entry, ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)

    changed = sorted(n for n in after if n not in before or sha(after[n]) != sha(before[n]))
    removed = sorted(set(before) - set(after))
    manifest = dict(
        release='RELEASE1.18 v71', baseline='RELEASE1.17 v70',
        baseline_sha256=sha(BASELINE.read_bytes()) if BASELINE.exists() else None,
        output_sha256=sha(result), output_bytes=len(result),
        uid=UID, version=VERSION, uid_match='prefix campaign_ai_overhaul',
        entry_count=len(after), changed_entries=changed, removed_entries=removed,
        entries={n: dict(baseline=sha(before[n]) if n in before else None,
                         output=sha(after[n]))
                 for n in sorted(after)})
    print(f'wrote {OUT} bytes={len(result)} sha256={sha(result)}')
    print(f'entries={len(after)} changed_vs_baseline={len(changed)} removed_vs_baseline={len(removed)}')
    return result, manifest


if __name__ == '__main__':
    _, manifest = build()
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
