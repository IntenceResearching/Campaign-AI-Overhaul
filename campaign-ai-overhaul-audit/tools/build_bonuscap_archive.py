#!/usr/bin/env python3
"""Build BONUSCAP1.0 v49 from the published v48 archive.

v49 exists because of `game_28251918`, which finally traced a whole game on v48
(t=0.2 to t=732.9). Three things came out of it:

  - the trace budget fix worked: 566 lines on the real base, 2 each on the five
    empty ones (was 195);
  - the batch order worked: 15 orders, 5 of them Land, sizes -1:2 and -1:6,
    adopted=64 batches=13, both factories loaded;
  - the bonus population had no ceiling. Ultrahard sets the per-factory limit to
    8 and the base registered 8 factories, so the module staffed 8*8 = 64 units
    by t=367 and then sat at 64 for the remaining 363 seconds.

The per-factory option limit was never a base ceiling. v49 adds
MAX_BONUS_PER_BASE = 24, counted over live helpers plus pending reservations and
enforced in CanBuild, BuildStarted and the AdoptPlatoon loop.

An earlier review of the same log claimed "the engineers do not build" from
construction_engineers=0. That was wrong: that counter is the base's list of
construction LEADERS, populated only when the base has a structure left to build
(`NeedAnyStructure`), and the factory queues in the same log were 18-20 deep. The
card is corrected in this release's notes rather than quietly dropped.

Inputs are frozen in `campaign-ai-overhaul-audit/fixtures/bonuscap1.0/`. Published v30-v48
archives are never modified.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v48.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v49.zip'
FROZEN = ROOT / 'campaign-ai-overhaul-audit' / 'fixtures' / 'bonuscap1.0'
MANIFEST = ROOT / 'campaign-ai-overhaul-audit' / 'evidence' / 'bonuscap-archive-manifest.json'
BASE_SHA = '89300d0c770e5eb1a3ba8858f101ff9ff807173f6e4ececd5d247ec3695d120c'
PREFIX = 'Campaign_AI_Overhaul/'

TOUCHED = [
    'Changelog.md',
    'lua/CoopBonusFactoryEngineers.lua',
    'mod_info.lua',
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    data = BASELINE.read_bytes()
    if sha(data) != BASE_SHA:
        raise SystemExit('Expected exact published v48 folder ZIP (SHA mismatch)')

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)

    after = dict(before)
    for rel in TOUCHED:
        after[PREFIX + rel] = (FROZEN / rel).read_bytes()

    for rel in TOUCHED:
        live = (ROOT / 'Campaign_AI_Overhaul' / rel).read_bytes()
        assert after[PREFIX + rel] == live, 'frozen copy is stale: ' + rel

    changed = sorted(n for n in after if n not in before or after[n] != before[n])
    expected = {PREFIX + rel for rel in TOUCHED}
    assert set(changed) == expected, sorted(set(changed) ^ expected)

    for entry, payload in after.items():
        if entry.startswith(PREFIX) and entry.endswith('.lua'):
            assert b"uid == 'campaign_ai_overhaul_49'" not in payload, entry

    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry, content in sorted(after.items()):
            info = zipfile.ZipInfo(entry, (2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)
    manifest = dict(release='BONUSCAP1.0 v49', baseline='TRACEBUDGET1.0 v48',
                    baseline_sha256=sha(data), output_sha256=sha(result),
                    output_bytes=len(result), uid='campaign_ai_overhaul_49', version=49,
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
