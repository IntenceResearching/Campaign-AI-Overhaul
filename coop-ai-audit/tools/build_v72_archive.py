#!/usr/bin/env python3
"""Build Campaign_AI_Overhaul v72 from the live mod folder.

v72 is the clean reconstruction base: the whole attack pressure /
revenge mechanic is cut out of the v71 tree.

- `lua/CoopAttackPressure.lua` deleted; the two lobby options
  (`CoopAttackPressure` scope, `CoopAttackPressureRevenge` count)
  removed from LobbyOptions (16 options remain) together with the
  Revenge-specific cleaner diagnostic snapshot.
- `CAIOResolve` presets lose the two pressure fields, `Apply()` no
  longer writes them and `Boost()` is gone.
- The AttackManager hook returns to the stock dispatch path (no
  PrepareBatch/BatchFormed/observer Start/revenge fork); the OpAI
  child-count hooks and GenerateNaval keep their stock conditions
  (their pressure delegation and now-dead self-mod resolvers removed).
- CoopDeterministicSquads no longer consults the pressure scope and
  no longer registers observers for its platoons.
- Dead prototypes `CoopRevengePolicy.lua` / `CoopRevengeBuilder.lua`
  moved out of the shipped tree to `coop-ai-audit/prototypes/`
  (not packaged).

The generic lobby repairs (v66 registration dedupe, v67 dialog-time
cleaner, v68 CoopRandom fix, v69 Lua 5.0 parse fix, v70 label pass)
ship unchanged. The mechanic will be reconstructed from this base as
one mechanism; see coop-ai-audit/PRESSURE-REVENGE-REVERSE-SCAN.md.

Packages the whole live `Campaign_AI_Overhaul/` folder byte-for-byte:
sorted entries, fixed timestamp, deflated, 0o100644. The manifest
records per-entry SHA-256 against the published v71 baseline so the
delta stays auditable. Published archives are never modified.
"""
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'Campaign_AI_Overhaul'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v72.zip'
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v71.zip'
MANIFEST = ROOT / 'coop-ai-audit' / 'evidence' / 'v72-archive-manifest.json'
PREFIX = 'Campaign_AI_Overhaul/'
VERSION = 72
UID = 'campaign_ai_overhaul_72'
ZIP_DATE = (2026, 12, 31, 0, 0, 0)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    mod_info = (SRC / 'mod_info.lua').read_text(encoding='utf-8')
    assert re.search(r'version\s*=\s*72\b', mod_info), 'mod_info version is not 72'
    assert f'uid = "{UID}"' in mod_info, 'mod_info uid is not the v72 uid'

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
        release='RELEASE1.19 v72', baseline='RELEASE1.18 v71',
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
