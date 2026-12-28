#!/usr/bin/env python3
"""Patch the exact preserved v31 archive, not the older checkout as a whole."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads/Campaign_AI_Overhaul-bonus-guard-loans-test.zip'
BASE_SHA = '14af49e0aba2d2b5a697762f6f0bcf938fe7f24447e1bcbe0b7b5d1af0c10a09'
OUTPUT = ROOT / 'downloads/Campaign_AI_Overhaul-structure-upgrades-test.zip'
PREFIX = 'Coop_AI_Mod/'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(data):
    if sha(data) != BASE_SHA:
        raise ValueError('Expected exact BONUSGUARD1.0 v31 baseline (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    after = dict(before)
    # Frozen release inputs, independent of evolving v33+ source.
    fixtures = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v32'
    after[PREFIX + 'lua/CoopStructureAutoUpgrade.lua'] = (fixtures / 'CoopStructureAutoUpgrade.lua').read_bytes()
    name = PREFIX + 'hook/lua/AI/OpAI/BaseManager.lua'
    old = before[name].decode()
    marker = '\t\tself:LoadDefaultBaseTransports()\n'
    assert old.count(marker) == 1
    after[name] = old.replace(marker, marker + (fixtures / 'BaseManagerBootstrap.lua').read_text(), 1).encode()
    name = PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'
    marker = '    {\n        default = 2,\n        label = "Idle factory auto-upgrade"'
    old = before[name].decode()
    assert old.count(marker) == 1 and 'CoopStructureAutoUpgrade' not in old
    after[name] = old.replace(marker, (fixtures / 'LobbyOption.lua').read_text() + marker, 1).encode()
    name = PREFIX + 'mod_info.lua'
    # Freeze published v32 metadata: the source now prepares the NEXT release.
    # Rebuilding historical v32 must not pick up a new name/version/description.
    metadata = before[name].decode().replace('BONUSGUARD1.0 TEST', 'STRUCTUREUPGRADE1.0 TEST')
    metadata = metadata.replace('version = 31', 'version = 32')
    a, b = metadata.index('description = '), metadata.index('\nauthor =')
    description = 'UNOFFICIAL STRUCTUREUPGRADE1.0 ARCHIVE TEST. Canonical runtime-blueprint upgrades of named BaseManager structures, including compatible mods; no PBM ID lists. Explicit mission upgrades excluded. BONUSGUARD1.0 and v30 objective bridges retained. Same UID: replace old copy.'
    after[name] = (metadata[:a] + 'description = "' + description + '"' + metadata[b:]).encode()
    name = PREFIX + 'Changelog.md'
    # Frozen section: the live changelog keeps growing in later releases.
    section = (ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v32/ChangelogSection.md').read_text()
    after[name] = before[name].decode().replace('Changelog\n', 'Changelog\n#STRUCTUREUPGRADE1.0 ARCHIVE TEST\n' + section + '\n', 1).encode()
    changed = [n for n in sorted(before) if before[n] != after[n]]
    added = sorted(set(after) - set(before))
    assert len(changed) == 4
    assert added == [PREFIX + 'lua/CoopStructureAutoUpgrade.lua']
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in sorted(after.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    manifest = dict(baseline='BONUSGUARD1.0 v31', baseline_sha256=sha(data),
                    output_sha256=sha(result), output_bytes=len(result),
                    changed_entries=sorted(changed + added), added_entries=added,
                    entries={n: dict(baseline=sha(before[n]) if n in before else None,
                                     output=sha(after[n])) for n in sorted(after)})
    return result, manifest


def main():
    result, manifest = build(BASELINE.read_bytes())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(result)
    (ROOT / 'campaign-ai-overhaul-audit/evidence/structure-upgrade-archive-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'{OUTPUT}: {len(result)} B SHA-256 {sha(result)}')
    print('Changed/added: ' + ', '.join(manifest['changed_entries']))


if __name__ == '__main__':
    main()
