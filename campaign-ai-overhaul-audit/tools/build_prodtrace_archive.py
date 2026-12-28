"""Build the PRODTRACE1.1 test build from a frozen snapshot.

Kept separate from the AIRTRACE1.0 builder for the same reason the releases are:
a published/delivered build must stay byte-reproducible after the tree moves on.
Inputs are the frozen snapshot in campaign-ai-overhaul-audit/fixtures/prodtrace1.0/.

The install folder is `Campaign_AI_Overhaul`, matching the published releases since
v33 and the user's actual mods/ directory. It is NOT `Coop_AI_Mod`: that is the
original mod this one conflicts with, and the historic `Campaign_AI_Overhaul-*-test.zip`
builds were that original, not this fork.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / 'campaign-ai-overhaul-audit/fixtures/prodtrace1.0/Campaign_AI_Overhaul'
OUT = ROOT / 'downloads/Campaign_AI_Overhaul-prodtrace1.1-test.zip'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit/evidence/prodtrace-archive-manifest.json'
PREFIX = 'Campaign_AI_Overhaul/'
SKIP = {'.git', '__pycache__'}


def build(snapshot=None):
    src = snapshot or SNAPSHOT
    if not src.is_dir():
        raise SystemExit('PRODTRACE1.1 snapshot is missing: %s' % src)
    entries = {}
    for path in sorted(src.rglob('*')):
        if path.is_dir() or any(part in SKIP for part in path.parts):
            continue
        entries[PREFIX + path.relative_to(src).as_posix()] = path.read_bytes()

    meta = entries[PREFIX + 'mod_info.lua'].decode()
    meta = meta.replace('name = "Campaign AI Overhaul"',
                        'name = "Campaign AI Overhaul [PRODTRACE1.1 TEST]"', 1)
    old_desc = [line for line in meta.splitlines() if line.startswith('description')][0]
    new_desc = ('description = "PRODTRACE1.1 TEST BUILD (campaign_ai_overhaul_46). Adds a '
                'production trace that logs at Compact, not only Full: engineer quota and '
                'counters, every engineer builder with its handle slots and build conditions, '
                'primary factories and guards, bonus-assistant loans, and each engineer order '
                'with its real batch size. Diagnostics only, off by default; gameplay is v43 '
                'unchanged. New UID, so remove the old install folder first."')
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
    data, entries = build()
    manifest = dict(release='PRODTRACE1.1 test build', base='v43 tree',
                    output_sha256=hashlib.sha256(data).hexdigest(), output_bytes=len(data),
                    entries={n: hashlib.sha256(p).hexdigest() for n, p in sorted(entries.items())})
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'wrote {OUT} bytes={len(data)} sha256={manifest["output_sha256"]}')
