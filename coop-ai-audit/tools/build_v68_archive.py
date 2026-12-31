#!/usr/bin/env python3
"""Build Campaign_AI_Overhaul v68 from the live mod folder.

v68 is v67 content plus one fix in `lua/CoopRandom.lua`: the module
now exports Int/OfArray/Report/Debug as module-environment globals
instead of a purely local return table that engine import() cannot
see (E-2). The invisible export made every AI brain's
PlatoonBuildManagerThread die on its first OfArray call ("access to
nonexistent global variable OfArray", logs 28349583/28349901) - AI
bases produced no units. SafeTick also falls back to _G for
GetGameTick (rawget bypasses __index), and OfArray counts via ipairs
instead of table.getn (E-47). No caller changes.

Packages the whole live `Campaign_AI_Overhaul/` folder byte-for-byte:
sorted entries, fixed timestamp, deflated, 0o100644. The manifest
records per-entry SHA-256 against the published v67 baseline so the
delta stays auditable (entries differ from v67 only in Changelog.md,
mod_info.lua and CoopRandom.lua). Published archives are never
modified.
"""
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'Campaign_AI_Overhaul'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v68.zip'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v67.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v68-archive-manifest.json'
PREFIX = 'Campaign_AI_Overhaul/'
VERSION = 68
UID = 'campaign_ai_overhaul_68'
ZIP_DATE = (2026, 12, 31, 0, 0, 0)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    mod_info = (SRC / 'mod_info.lua').read_text(encoding='utf-8')
    assert re.search(r'version\s*=\s*68\b', mod_info), 'mod_info version is not 68'
    assert f'uid = "{UID}"' in mod_info, 'mod_info uid is not the v68 uid'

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
        release='RELEASE1.15 v68', baseline='RELEASE1.14 v67',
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
