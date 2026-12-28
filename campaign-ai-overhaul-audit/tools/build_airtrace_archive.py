"""Build the AIRTRACE1.0 test build from the frozen 1.0 snapshot.

Same naming rule as the historic `Campaign_AI_Overhaul-*-test.zip` builds: the folder stays
`Coop_AI_Mod` and the TEST marker plus what the build adds live in `name` and
`description`, so it can be dropped next to an installed release without a second
UID. Folders fix a typo and rezip; git records trees.
"""
import hashlib, io, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'downloads/Campaign_AI_Overhaul-airtrace1.0-test.zip'
# AIRTRACE1.0 is a frozen snapshot: the directory is the input that produced this
# build, not the current tree, so a later edit cannot silently change what was
# tested in-game.
SNAPSHOT = ROOT / 'campaign-ai-overhaul-audit/fixtures/airtrace1.0/Campaign_AI_Overhaul'
SRC = SNAPSHOT
PREFIX = 'Campaign_AI_Overhaul/'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit/evidence/airtrace-archive-manifest.json'
SKIP = {'.git', '__pycache__'}


def build():
    if not SRC.is_dir():
        raise SystemExit('AIRTRACE1.0 snapshot is missing: %s' % SRC)
    entries = {}
    for path in sorted(SRC.rglob('*')):
        if path.is_dir() or any(part in SKIP for part in path.parts):
            continue
        entries[PREFIX + path.relative_to(SRC).as_posix()] = path.read_bytes()

    meta = entries[PREFIX + 'mod_info.lua'].decode()
    meta = meta.replace('name = "Campaign AI Overhaul"',
                        'name = "Campaign AI Overhaul [AIRTRACE1.0 TEST]"', 1)
    old_desc = [line for line in meta.splitlines() if line.startswith('description')][0]
    new_desc = ('description = "AIRTRACE1.0 TEST BUILD of v43 (campaign_ai_overhaul_44). Adds '
                'an opt-in per-aircraft trace for the idle-bomber question: order template, '
                'ArmyPool at order time, platoon membership, idle state, queue, position, '
                'sampled every 10 s. Diagnostics only, off by default; gameplay is v43 unchanged. '
                'New UID, so remove the old install folder first."')
    meta = meta.replace(old_desc, new_desc, 1)
    entries[PREFIX + 'mod_info.lua'] = meta.encode()

    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, payload in sorted(entries.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, payload)
    data = out.getvalue()
    OUT.write_bytes(data)
    return data, entries


if __name__ == '__main__':
    import json
    data, entries = build()
    manifest = dict(release='AIRTRACE1.0 test build', base='v43 tree',
                    output_sha256=hashlib.sha256(data).hexdigest(), output_bytes=len(data),
                    entries={n: hashlib.sha256(p).hexdigest() for n, p in sorted(entries.items())})
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'wrote {OUT} bytes={len(data)} sha256={manifest["output_sha256"]}')
