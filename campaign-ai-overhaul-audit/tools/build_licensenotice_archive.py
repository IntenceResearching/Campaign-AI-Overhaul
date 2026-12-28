#!/usr/bin/env python3
"""Build LICENSENOTICE1.0 v42 from the published v41 archive.

v42 is a copyright-notice release and nothing else. `LICENSE` inside the mod
folder used to credit only Dhomie (as inherited from the original mod), even
though the fork's own changes are also MIT-licensed. The file now carries two
copyright lines - Dhomie (2023, original Coop AI Adjustments) and Editor+ (2026,
fork changes) - over the unchanged MIT body. That is one licence with two
holders, not a second licence.

The mod description states the same. `LICENSE` at the repository root is made
byte-identical to the shipped copy, which is checked here, so the GitHub banner
and the package cannot disagree again.

Inputs are frozen in the v41/v42 fixtures: the v42 build reads the shipped
`LICENSE` from the live tree only to compare it with the frozen copy and with the
root file, then writes the frozen bytes. No Lua file, game logic, UID or install
folder changes. Published v30-v41 archives are never modified.
"""
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v41.zip'
OUT = ROOT / 'downloads' / 'Campaign_AI_Overhaul-v42.zip'
SRC = ROOT / 'Campaign_AI_Overhaul'
FROZEN = ROOT / 'campaign-ai-overhaul-audit' / 'tests' / 'fixtures' / 'releases' / 'v42'
BASE_SHA = '91e3b6bdcd4a927c6d4cf1d01560033b8c5b334b71f847ad8ae55ec0af62c5bf'
PREFIX = 'Campaign_AI_Overhaul/'
SECTION = '#LICENSENOTICE1.0 (v42)'
DhomIE = 'Copyright (c) 2023 Dhomie (original Coop AI Adjustments)'
FORK = 'Copyright (c) 2026 Editor+ (fork changes)'


def sha(data):
    return hashlib.sha256(data).hexdigest()


# Fixes of the pinned FAF base the mod hooks against. `requires = {}` is only
# correct while the mod depends on nothing outside the game itself; these names
# are the ones `Coop_AI_Mod` imports from the stock Lua tree.
GAME_IMPORTS = ('/lua/scenariotriggers.lua', '/lua/scenarioframework.lua',
                '/lua/upgradetemplates.lua', '/lua/platoontemplates.lua',
                '/lua/factions.lua', '/lua/ai/aiutilities.lua',
                '/lua/ai/aibuildunits.lua', '/lua/ui/game/objectives2.lua',
                '/lua/ui/game/commandmode.lua')


def check_dependencies(meta_text, entries):
    """`requires = {}` is a claim, so it is checked instead of trusted.

    The mod must not depend on another mod: no `/mods/` import, no reference to
    a mod UID other than its own and the declared conflict, and no import of a
    stock file that the pinned FAF base does not have.
    """
    assert 'requires = {}' in meta_text, 'expected no mod dependency'
    assert 'requiresNames' not in meta_text
    own = re.search(r'uid = "([^"]+)"', meta_text).group(1)
    declared = set(re.findall(r'"([^"]+)"', meta_text.split('conflicts = ', 1)[1])) if \
        'conflicts = ' in meta_text else set()
    allowed = {own} | declared
    foreign = set()
    for name, payload in entries.items():
        if not name.endswith('.lua') or not name.startswith(PREFIX):
            continue
        # Some hooked stock files carry a Latin-1 copyright sign; only ASCII
        # patterns are scanned below, so a lenient decode is safe here.
        text = payload.decode('utf-8', 'replace')
        if '/mods/' in text:
            raise AssertionError(f'{name} imports from /mods/')
        for code in re.findall(r"uid == '([^']+)'", text):
            if code not in allowed:
                foreign.add(code)
        for path in re.findall(r"import\('(/lua/[^']+)'\)", text):
            if path not in GAME_IMPORTS:
                raise AssertionError(f'{name} imports unpinned stock file {path}')
    assert not foreign, sorted(foreign)


def build():
    data = BASELINE.read_bytes()
    if sha(data) != BASE_SHA:
        raise SystemExit('Expected exact README1.0 v41 folder ZIP (SHA mismatch)')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        before = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert before and all(n.startswith(PREFIX) for n in before)

    # Historical release: the frozen fixture is the only input, so v42 stays
    # byte-reproducible after later releases edit the tree.
    frozen_license = (FROZEN / 'LICENSE').read_bytes()
    # Timeless invariant, not a release check: the repository banner file and the
    # file that ships in the package must never say different copyright holders
    # again (that was the pre-v42 bug).
    live_license = (SRC / 'LICENSE').read_bytes()
    if (ROOT / 'LICENSE').read_bytes() != live_license:
        raise SystemExit('Repository LICENSE differs from Coop_AI_Mod/LICENSE')

    text = frozen_license.decode()
    lines = text.splitlines()
    assert lines[0] == 'MIT License'
    # Both holders, original first, in the position the MIT body expects.
    assert DhomIE in lines and FORK in lines, lines[:6]
    assert lines.index(DhomIE) < lines.index(FORK)
    assert DhomIE in text and FORK in text
    # Still one licence: a single body, no second grant.
    assert text.count('Permission is hereby granted') == 1
    assert text.count('MIT License') >= 1
    assert 'dual' not in text.lower() and 'or the MIT' not in text
    # The pre-v42 notice must be gone, not duplicated.
    assert 'Copyright (c) 2023 Dhomie\n' not in text

    # Historical release: the metadata is read from the v42 fixture, not from the
    # live tree, so v43+ editing mod_info.lua cannot change this archive.
    live_meta = (FROZEN / 'mod_info.lua').read_text()
    assert 'version = 42' in live_meta
    assert 'Copyright (c) 2026 Editor+' in live_meta
    old_meta = before[PREFIX + 'mod_info.lua'].decode()
    old_fields = [line for line in old_meta.splitlines() if not line.startswith('version = ')]
    new_fields = [line for line in live_meta.splitlines() if not line.startswith('version = ')]
    changed_fields = [a for a, b in zip(old_fields, new_fields) if a != b]
    assert len(old_fields) == len(new_fields)
    # Only the description moves; uid, name, conflicts, author stay put.
    assert all(line.startswith('description = ') for line in changed_fields), changed_fields
    assert [l for l in old_meta.splitlines() if l.startswith('version = ')] == ['version = 41']

    check_dependencies(live_meta, before)

    after = dict(before)
    after[PREFIX + 'LICENSE'] = frozen_license
    after[PREFIX + 'mod_info.lua'] = live_meta.encode()

    section = (FROZEN / 'ChangelogSection.md').read_text().rstrip('\n')
    live_changelog = (SRC / 'Changelog.md').read_text()
    if live_changelog.split(SECTION + '\n', 1)[1].split('\n\n#', 1)[0].rstrip('\n') != section:
        raise SystemExit('Live changelog v42 section differs from the frozen fixture')
    changelog_name = PREFIX + 'Changelog.md'
    old_changelog = before[changelog_name].decode()
    if not old_changelog.startswith('Changelog\n#README1.0 (v41)\n'):
        raise SystemExit('Unexpected v41 changelog head')
    after[changelog_name] = old_changelog.replace(
        'Changelog\n', 'Changelog\n' + SECTION + '\n' + section + '\n\n', 1).encode()

    changed = sorted(n for n in after if after[n] != before[n])
    assert changed == sorted([PREFIX + 'LICENSE', PREFIX + 'mod_info.lua', changelog_name]), changed

    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry, content in sorted(after.items()):
            info = zipfile.ZipInfo(entry, (2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    result = output.getvalue()
    OUT.write_bytes(result)
    manifest = dict(release='LICENSENOTICE1.0 v42', baseline='README1.0 v41',
                    baseline_sha256=sha(data), output_sha256=sha(result),
                    output_bytes=len(result), changed_entries=changed,
                    license_sha256=sha(frozen_license),
                    license_holders=[DhomIE, FORK],
                    entries={n: dict(baseline=sha(before[n]), output=sha(after[n]))
                             for n in sorted(after)})
    print(f'wrote {OUT} bytes={len(result)} sha256={sha(result)}')
    print('changed:', ', '.join(c.split('/', 1)[1] for c in changed))
    return result, manifest


if __name__ == '__main__':
    _, manifest = build()
    (ROOT / 'campaign-ai-overhaul-audit/evidence/licensenotice-archive-manifest.json').write_text(
        json.dumps(manifest, indent=2) + '\n')
