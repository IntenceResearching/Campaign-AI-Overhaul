#!/usr/bin/env python3
"""Rename ONLY the top-level folder of the exact published v33 test ZIP."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads/Campaign_AI_Overhaul-v33-structure-admission-test.zip'
BASE_SHA = 'e738db4124e22c8d0510c430372f3edd1e7995a66dd83855290015d31e742641'
OUTPUT = ROOT / 'downloads/Campaign_AI_Overhaul-v33.zip'
OLD = 'Coop_AI_Mod/'
NEW = 'Campaign_AI_Overhaul/'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(data):
    if sha(data) != BASE_SHA:
        raise ValueError('Expected exact published v33 archive (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {}
        for info in z.infolist():
            assert info.filename.startswith(OLD)
            assert '..' not in info.filename.split('/')
            if not info.is_dir():
                assert info.filename not in before
                before[info.filename] = z.read(info)
    after = {NEW + name[len(OLD):]: content for name, content in before.items()}
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in sorted(after.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    manifest = dict(baseline_sha256=sha(data), output_sha256=sha(result), output_bytes=len(result),
                    old_root=OLD, new_root=NEW, changed_file_contents=0,
                    entries={name: sha(content) for name, content in sorted(after.items())})
    return result, manifest


def main():
    result, manifest = build(BASELINE.read_bytes())
    OUTPUT.write_bytes(result)
    (ROOT / 'campaign-ai-overhaul-audit/evidence/campaign-folder-archive-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'{OUTPUT}: {len(result)} B SHA-256 {sha(result)}')
    print('Root folder: Campaign_AI_Overhaul; all file contents unchanged.')


if __name__ == '__main__':
    main()
