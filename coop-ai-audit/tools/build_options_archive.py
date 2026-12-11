#!/usr/bin/env python3
"""Build Campaign_AI_Overhaul v37 (OPTIONS1.0) from the published v36 archive.

v37 rebuilds the lobby options (CAIO:LOG / CAIO:DEBUG / CAIO:OPT families plus
CAIO Difficulty), adds the CAIOResolve difficulty layer, gates the log output
and updates the behavior defaults. Game logic outside the listed files stays
byte-identical to v36. The published v36 archive is the authority for the
attack pressure integration files and GenerateNaval; the source tree is the
authority for everything in PATCH_PATHS. Archives v30-v36 are never modified.
"""
import hashlib
import io
import sys
import zipfile
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v36.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v37.zip'
SRC = ROOT / 'Coop_AI_Mod'
EXPECTED_BASE_SHA = '707a813bf6213185ade147aa6b002ea76bc69bf9e7c0da90217dfe68a9b69b1f'
MOD_ROOT = 'Campaign_AI_Overhaul'

PATCH_PATHS = [
    'lua/AI/LobbyOptions/LobbyOptions.lua',
    'lua/CAIOResolve.lua',
    'lua/CoopAIDiagnostics.lua',
    'lua/CoopAssistDiagnostics.lua',
    'lua/CoopAttackLifecycle.lua',
    'lua/CoopEngineerCensus.lua',
    'lua/CoopEngineerStaffPolicy.lua',
    'lua/CoopBonusFactoryEngineers.lua',
    'lua/CoopStructureAutoUpgrade.lua',
    'lua/CoopUnitReplacement.lua',
    'lua/CoopObjectiveTracking.lua',
    'lua/CoopAttackPressure.lua',
    'hook/lua/AI/OpAI/BaseManager.lua',
    'mod_info.lua',
    'Changelog.md',
]


def build():
    data = BASELINE.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != EXPECTED_BASE_SHA:
        raise SystemExit(f'baseline v36 sha mismatch: {actual}')
    patches = {}
    for rel in PATCH_PATHS:
        # Inputs that later releases keep changing are frozen: the live tree
        # continues past v37 (v38 rewrote the metadata, v39 changed the structure
        # auto-upgrade module), so the v37 build must stay byte-reproducible.
        frozen = ROOT / 'coop-ai-audit' / 'tests' / 'fixtures' / 'releases' / 'v37'
        if rel in ('mod_info.lua', 'Changelog.md', 'lua/CoopStructureAutoUpgrade.lua'):
            patches[rel] = (frozen / Path(rel).name).read_bytes()
            continue
        src = SRC / rel
        if not src.exists():
            raise SystemExit(f'missing source file: {rel}')
        patches[rel] = src.read_bytes()

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        entries = []
        replaced = set()
        for info in zf.infolist():
            payload = zf.read(info.filename)
            rel = '/'.join(__import__('pathlib').PurePosixPath(info.filename).parts[1:])
            if rel in patches:
                payload = patches[rel]
                replaced.add(rel)
            entries.append((info, payload))

    missing = set(patches) - replaced
    if missing:
        # brand-new entries (e.g. lua/CAIOResolve.lua) are appended below
        new_entries = sorted(missing)
    else:
        new_entries = []

    changed = sorted(replaced)
    for rel in new_entries:
        info = zipfile.ZipInfo(f'{MOD_ROOT}/{rel}', date_time=(2026, 12, 9, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        entries.append((info, patches[rel]))
        changed.append(rel)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as out:
        for info, payload in entries:
            out.writestr(info, payload)
    OUT.write_bytes(buf.getvalue())
    sha = hashlib.sha256(buf.getvalue()).hexdigest()
    print(f'wrote {OUT} bytes={len(buf.getvalue())} sha256={sha}')
    print('changed:', ', '.join(changed))
    return sha, changed


if __name__ == '__main__':
    build()
