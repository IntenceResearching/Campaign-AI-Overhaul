#!/usr/bin/env python3
"""Build experimental v33 from the EXACT preserved v32 ZIP, never zip checkout."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads/Campaign_AI_Overhaul-structure-upgrades-test.zip'
BASE_SHA = '64f50bf14dbaf5921d8716df0d94754e7eec88a763c4f48a0a26f9d0732aa15f'
OUTPUT = ROOT / 'downloads/Campaign_AI_Overhaul-v33-structure-admission-test.zip'
PREFIX = 'Coop_AI_Mod/'
# Frozen release inputs, independent of evolving v34+ source.
FIXTURES = ROOT / 'campaign-ai-overhaul-audit/tests/fixtures/releases/v33'
LOGIC = ['lua/CoopStructureAutoUpgrade.lua', 'hook/lua/AI/OpAI/BaseManager.lua',
         'hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(data):
    if sha(data) != BASE_SHA:
        raise ValueError('Expected exact STRUCTUREUPGRADE1.0 v32 ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    after = dict(before)
    for file in LOGIC:
        after[PREFIX + file] = (FIXTURES / Path(file).name).read_bytes()
    # Apart from policy integration, preserve the original manager/thread code.
    name = PREFIX + 'hook/lua/AI/OpAI/BaseManager.lua'
    expected = before[name].decode().replace(
        'self.CoopStructureAutoUpgradeThread = self:ForkThread(upgrades.Worker)',
        'self.CoopStructureAutoPolicy = upgrades\n                    self.CoopStructureAutoUpgradeThread = self:ForkThread(upgrades.Worker)')
    expected = expected.replace(
        'if unit.UnitName == structure.UnitName and unit.UnitId ~= structure.FinalUnit and not unit.SetToUpgrade then',
        'if unit.UnitName == structure.UnitName and unit.UnitId ~= structure.FinalUnit and not unit.SetToUpgrade\n'
        '                            and not (bManager.CoopStructureAutoPolicy and bManager.CoopStructureAutoPolicy.MissionSatisfied\n'
        '                                and bManager.CoopStructureAutoPolicy.MissionSatisfied(bManager, unit, structure.FinalUnit)) then')
    expected = expected.replace(
        'if unit and not unit.Dead and unit.UnitId ~= v.FinalUnit then',
        'if unit and not unit.Dead and unit.UnitId ~= v.FinalUnit\n'
        '                        and not (self.CoopStructureAutoPolicy and self.CoopStructureAutoPolicy.MissionSatisfied\n'
        '                            and self.CoopStructureAutoPolicy.MissionSatisfied(self, unit, v.FinalUnit)) then')
    assert after[name] == expected.encode(), 'Unreviewed BaseManager changes'
    name = PREFIX + 'hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua'
    old = before[name].decode()
    expected = old.replace(
        'if unit.UnitName == structure.UnitName and unit.UnitId ~= structure.FinalUnit and not unit.SetToUpgrade then',
        'if unit.UnitName == structure.UnitName and unit.UnitId ~= structure.FinalUnit and not unit.SetToUpgrade\n'
        '                            and not (bManager.CoopStructureAutoPolicy and bManager.CoopStructureAutoPolicy.MissionSatisfied\n'
        '                                and bManager.CoopStructureAutoPolicy.MissionSatisfied(bManager, unit, structure.FinalUnit)) then')
    assert expected != old and after[name] == expected.encode(), 'Unreviewed platoon-thread changes'
    name = PREFIX + 'lua/AI/LobbyOptions/LobbyOptions.lua'
    start = '    {\n        default = 2,\n        label = "Idle non-factory structure auto-upgrade"'
    end = '    {\n        default = 2,\n        label = "Idle factory auto-upgrade"'
    old = before[name].decode()
    source = (FIXTURES / 'LobbyOptions.lua').read_text()
    a, b = old.index(start), old.index(end, old.index(start))
    c, d = source.index(start), source.index(end, source.index(start))
    after[name] = (old[:a] + source[c:d] + old[b:]).encode()
    # mod_info stays the historical v33 metadata (frozen fixture): the live tree
    # describes the current vault-facing release, not this archived build.
    after[PREFIX + 'mod_info.lua'] = (FIXTURES / 'mod_info.lua').read_bytes()
    name = PREFIX + 'Changelog.md'
    section = (FIXTURES / 'ChangelogSection.md').read_text()
    after[name] = before[name].decode().replace('Changelog\n', 'Changelog\n#STRUCTUREUPGRADE1.1 ARCHIVE TEST (v33)\n' + section + '\n', 1).encode()
    changed = sorted(n for n in after if after[n] != before[n])
    assert set(changed) == {PREFIX + p for p in LOGIC + ['mod_info.lua', 'Changelog.md', 'lua/AI/LobbyOptions/LobbyOptions.lua']}
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in sorted(after.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    manifest = dict(baseline='STRUCTUREUPGRADE1.0 v32', baseline_sha256=sha(data),
                    output_sha256=sha(result), output_bytes=len(result), changed_entries=changed,
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n])) for n in sorted(after)})
    return result, manifest


def main():
    data, manifest = build(BASELINE.read_bytes())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(data)
    (ROOT / 'campaign-ai-overhaul-audit/evidence/structure-admission-archive-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'{OUTPUT}: {len(data)} B SHA-256 {sha(data)}')
    print('Changed entries: ' + ', '.join(manifest['changed_entries']))


if __name__ == '__main__':
    main()
