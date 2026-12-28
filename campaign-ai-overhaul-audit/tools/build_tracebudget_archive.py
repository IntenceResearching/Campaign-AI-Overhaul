#!/usr/bin/env python3
"""Build TRACEBUDGET1.0 v48 from the published v47 archive.

v48 exists because of `game_28251846`, the first game on v47. The engineer batch
change worked: 15 orders, 5 of them Land (v46 had 21, all Air), sizes `-1:2` and
`-1:6` instead of `1:1`, and `adopted=44 batches=10` with nothing lost.

The diagnostic then failed. Army 5 hit the 320-line per-army cap at `t=387` while
the game ran to `t=773`, so four hundred seconds had no data - including the one
measurement the exercise exists for, whether those engineers ever build.
`construction_engineers` was last reported at `t=185`. On top of that, 195 of the
1100 lines were `base=MAIN state=absent` from five AI armies that never build a
base: they burned the same per-army budget the one real base needed.

Three changes, diagnostics only:
  1. budget per BASE, cap 320 -> 1200;
  2. a base with no BaseManager is reported at most twice, then skipped whole;
  3. every line carries its base name in the header instead of in the detail.

Gameplay is untouched: v47 behaviour, only the trace changes.

Inputs are frozen in `campaign-ai-overhaul-audit/fixtures/tracebudget1.0/`, so the archive
stays byte-reproducible after later releases edit the tree. Published v30-v47
archives are never modified.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v47.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v48.zip'
FROZEN = ROOT / 'campaign-ai-overhaul-audit' / 'fixtures' / 'tracebudget1.0'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit' / 'evidence' / 'tracebudget-archive-manifest.json'
BASE_SHA = 'ed00001a40395bcf71f7900586aeec5c25a23d184c0b527b338d1fd480dfe332'
PREFIX = 'Campaign_AI_Overhaul/'

# Only the trace, its changelog entry and the version stamp change.
TOUCHED = [
    'Changelog.md',
    'lua/CoopProductionTrace.lua',
    'mod_info.lua',
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    data = BASELINE.read_bytes()
    if sha(data) != BASE_SHA:
        raise SystemExit('Expected exact published v47 folder ZIP (SHA mismatch)')

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)

    after = dict(before)
    for rel in TOUCHED:
        after[PREFIX + rel] = (FROZEN / rel).read_bytes()

    # A release that ships a stale copy of the tree is the failure mode this gate
    # exists for.
    for rel in TOUCHED:
        live = (ROOT / 'Campaign_AI_Overhaul' / rel).read_bytes()
        assert after[PREFIX + rel] == live, 'frozen copy is stale: ' + rel

    changed = sorted(n for n in after if n not in before or after[n] != before[n])
    expected = {PREFIX + rel for rel in TOUCHED}
    assert set(changed) == expected, sorted(set(changed) ^ expected)

    # The identifier is matched by prefix everywhere, never by exact equality.
    for entry, payload in after.items():
        if entry.startswith(PREFIX) and entry.endswith('.lua'):
            assert b"uid == 'campaign_ai_overhaul_48'" not in payload, entry

    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry, content in sorted(after.items()):
            info = zipfile.ZipInfo(entry, (2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)
    manifest = dict(release='TRACEBUDGET1.0 v48', baseline='FACTORYBATCH1.0 v47',
                    baseline_sha256=sha(data), output_sha256=sha(result),
                    output_bytes=len(result), uid='campaign_ai_overhaul_48', version=48,
                    uid_match='prefix campaign_ai_overhaul',
                    changed_entries=changed,
                    entries={n: dict(baseline=sha(before[n]) if n in before else None,
                                     output=sha(after[n]))
                             for n in sorted(after)})
    print(f'wrote {OUT} bytes={len(result)} sha256={sha(result)}')
    print(f'changed={len(changed)} entries')
    return result, manifest


if __name__ == '__main__':
    _, manifest = build()
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')
