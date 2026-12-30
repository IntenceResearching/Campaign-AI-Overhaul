#!/usr/bin/env python3
"""Timeline analysis: the Revenge lobby option across published releases.

For every published archive (downloads/Campaign_AI_Overhaul-vNN.zip) and
for releases without a published archive (v44-v46, v51-v52, taken from
the mod_info.lua version-bump commits in git history), this tool:

* locates the shipped lobby-options file(s) and counts the
  `CoopAttackPressureRevenge` definitions in the source text;
* executes the file in a bare Lua VM (stub import/LOG) and measures the
  ACTUAL shipped AIOpts list: total entries, duplicate keys
  (type-prefixed identity), how many Revenge entries, and the first
  Revenge entry's shape (default / values count / value text fields);
* records which registration mechanism the file used (session markers,
  stock-list insertion, string-key dedup, any-key identity, audit
  lines) and whether the UI render-gate hooks exist in the package.

Output: a markdown table + per-release notes on stdout.
"""
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DL = ROOT / 'downloads'

REVENGE = 'CoopAttackPressureRevenge'

MARKERS = [
    ('session-marker', 'CampaignAIOverhaulOptsImported'),
    ('stock-insert', 'table.insert(stockOpts'),
    ('dedupeStockOpts', 'dedupeStockOpts'),
    ('anyKeyIdentity', 'optionIdentity'),
    ('audit-lines', "LOG('[CAIO_LOBBY]"),
]

LUA_HELPERS = '''
function import(path) return {} end
ScenarioInfo = {}
__caioLogs = {}
function LOG(msg) table.insert(__caioLogs, tostring(msg)) end
function __run(src)
    local f, err = load(src)
    if not f then return false, tostring(err) end
    local ok, res = pcall(f)
    if not ok then return false, tostring(res) end
    return true, res
end
function __summary(t)
    local s = {total = 0, dups = 0, revenge = 0, keyless = 0}
    local seen, dupKeys = {}, {}
    local firstRevenge = nil
    for _, o in ipairs(t or {}) do
        s.total = s.total + 1
        if type(o) == 'table' then
            local id = nil
            if o.key ~= nil then
                id = type(o.key) .. ':' .. tostring(o.key)
            else
                s.keyless = s.keyless + 1
            end
            if id then
                if seen[id] then
                    s.dups = s.dups + 1
                    dupKeys[id] = (dupKeys[id] or 0) + 1
                else
                    seen[id] = true
                end
            end
            if o.key == 'REVENGE_KEY' then
                s.revenge = s.revenge + 1
                if not firstRevenge then
                    local nv, hasText, hasValText = 0, false, false
                    if type(o.values) == 'table' then
                        for _, v in ipairs(o.values) do
                            nv = nv + 1
                            if type(v) == 'table' and v.text ~= nil then hasText = true end
                        end
                    end
                    if o.value_text ~= nil then hasValText = true end
                    firstRevenge = {
                        default = tostring(o.default),
                        nvals = nv,
                        hasText = hasText,
                        hasValText = hasValText,
                        label = tostring(o.label or ''),
                        keyless = (o.key == nil),
                    }
                end
            end
        end
    end
    local dupList = {}
    for k, n in pairs(dupKeys) do
        dupList[#dupList + 1] = k .. 'x' .. n
    end
    table.sort(dupList)
    return s, firstRevenge, table.concat(dupList, ',')
end
'''


def lua_summarize(src):
    """Execute one LobbyOptions source; return (list, summary dict, error)."""
    from lupa import LuaRuntime
    lua = LuaRuntime()
    lua.execute(LUA_HELPERS.replace('REVENGE_KEY', REVENGE))
    run = lua.eval('function(src) return __run(src) end')
    ok, res = run(src)
    if not ok:
        return None, None, res
    g = lua.globals().AIOpts
    if g is not None:
        table = g
    elif res is not None and str(lua.eval('type')(res)) == 'table':
        table = res
    else:
        table = None
    if table is None:
        return None, None, 'no AIOpts global and no table returned'
    summary = lua.eval('function(t) return __summary(t) end')(table)
    s, first, dups = summary
    out = dict(total=int(s['total']), dups=int(s['dups']), revenge=int(s['revenge']),
               keyless=int(s['keyless']), dupKeys=str(dups))
    if first is not None and str(lua.eval('type')(first)) == 'table':
        out['firstRevenge'] = dict(
            default=str(first['default']), nvals=int(first['nvals']),
            hasText=bool(first['hasText']), hasValText=bool(first['hasValText']),
            label=str(first['label']))
    return out, out.get('firstRevenge'), None


def source_facts(src):
    facts = {}
    facts['revenge_defs'] = len(re.findall(r"key\s*=\s*'" + REVENGE + r"'", src))
    facts['lines'] = src.count('\n') + 1
    tags = [name for name, needle in MARKERS if needle in src]
    facts['markers'] = ','.join(tags) or '-'
    return facts


def zip_report(path):
    """Analyze one published archive."""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        info = z.read('Campaign_AI_Overhaul/mod_info.lua').decode()
        version = re.search(r'version\s*=\s*(\d+)', info).group(1)
        uid = re.search(r'uid\s*=\s*"([^"]+)"', info).group(1)
        opt_files = [n for n in names
                     if 'lobbyoptions' in n.lower() and n.endswith('.lua')
                     and not n.startswith('Campaign_AI_Overhaul/hook/')]
        revenge_refs = [n for n in names if n.endswith('.lua')
                        and REVENGE.encode() in z.read(n)]
        ui_hooks = [n for n in names if n in (
            'Campaign_AI_Overhaul/hook/lua/ui/dialogs/mapselect.lua',
            'Campaign_AI_Overhaul/hook/lua/ui/lobby/lobby.lua')]
        changelog = z.read('Campaign_AI_Overhaul/Changelog.md').decode()
        heading = changelog.split('\n')[1] if '\n' in changelog else '?'

    row = dict(archive=path.name, version=int(version), uid=uid,
               opt_files=opt_files, ui_hooks=ui_hooks,
               revenge_refs=len(revenge_refs), changelog_head=heading)
    if opt_files:
        with zipfile.ZipFile(path) as z:
            src = z.read(opt_files[0]).decode('utf-8', 'replace')
        row.update(source_facts(src))
        summary, first, err = lua_summarize(src)
        row['lua_error'] = err
        if summary:
            row['total'], row['dups'], row['revenge'] = (
                summary['total'], summary['dups'], summary['revenge'])
            row['keyless'], row['dupKeys'] = summary['keyless'], summary['dupKeys']
        if first:
            row['firstRevenge'] = first
    return row


def git_versions():
    """Map version -> (commit, date) from mod_info.lua bump commits."""
    out = subprocess.run(
        ['git', 'log', '--all', '--reverse', '--format=%H|%ad', '--date=short',
         '--', 'Campaign_AI_Overhaul/mod_info.lua'],
        cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    result = {}
    for line in out:
        if not line.strip():
            continue
        sha, date = line.split('|', 1)
        patch = subprocess.run(
            ['git', 'show', sha + ' --', 'Campaign_AI_Overhaul/mod_info.lua'],
            cwd=ROOT, capture_output=True, text=True)
        if patch.returncode != 0:
            patch_text = subprocess.run(
                ['git', 'show', sha, '--', 'Campaign_AI_Overhaul/mod_info.lua'],
                cwd=ROOT, capture_output=True, text=True).stdout
        else:
            patch_text = patch.stdout
        for m in re.finditer(r'^\+version\s*=\s*(\d+)', patch_text, re.M):
            v = int(m.group(1))
            if v not in result:
                result[v] = (sha[:10], date)
    return result


def git_release_sources(version, commit):
    """Extract the shipped options file + refs for a release without archive."""
    files = subprocess.run(
        ['git', 'ls-tree', '-r', '--name-only', commit],
        cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    opt_files = [f for f in files
                 if 'lobbyoptions' in f.lower() and f.endswith('.lua')
                 and not f.startswith('Campaign_AI_Overhaul/hook/')]
    revenge_refs = [f for f in files if f.endswith('.lua') and subprocess.run(
        ['git', 'grep', '-l', REVENGE, commit, '--', '*.lua'],
        cwd=ROOT, capture_output=True, text=True)]
    # cheaper: one grep call
    grep = subprocess.run(['git', 'grep', '-l', REVENGE, commit, '--', '*.lua'],
                          cwd=ROOT, capture_output=True, text=True)
    revenge_refs = [line.split(':', 1)[1] for line in grep.stdout.splitlines()
                    if ':' in line]
    ui_hooks = [f for f in files if f in (
        'Campaign_AI_Overhaul/hook/lua/ui/dialogs/mapselect.lua',
        'Campaign_AI_Overhaul/hook/lua/ui/lobby/lobby.lua')]
    row = dict(archive=f'(git {commit[:10]})', version=version,
               opt_files=opt_files, ui_hooks=ui_hooks, revenge_refs=len(revenge_refs))
    if opt_files:
        src = subprocess.run(['git', 'show', f'{commit}:{opt_files[0]}'],
                             cwd=ROOT, capture_output=True, text=True).stdout
        row.update(source_facts(src))
        summary, first, err = lua_summarize(src)
        row['lua_error'] = err
        if summary:
            row['total'], row['dups'], row['revenge'] = (
                summary['total'], summary['dups'], summary['revenge'])
            row['keyless'], row['dupKeys'] = summary['keyless'], summary['dupKeys']
        if first:
            row['firstRevenge'] = first
    return row


def main():
    archives = sorted(DL.glob('Campaign_AI_Overhaul-v[0-9]*.zip'))
    archives = [a for a in archives if re.match(r'Campaign_AI_Overhaul-v\d+\.zip$', a.name)]
    rows = [zip_report(a) for a in archives]
    covered = {r['version'] for r in rows}
    dates = git_versions()
    missing = sorted(v for v in dates if v not in covered)
    for v in missing:
        commit, _ = dates[v]
        rows.append(git_release_sources(v, commit))
    rows.sort(key=lambda r: r['version'])

    print('# Revenge option timeline across published releases\n')
    print('| rel | options file | Revenge defs (source) | shipped list: entries | Revenge entries | dup keys | keyless | markers | UI hooks | Revenge refs (all lua) |')
    print('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    for r in rows:
        first = r.get('firstRevenge')
        shape = ''
        if first:
            shape = (f" default={first['default']} values={first['nvals']}"
                     f" text={'y' if first['hasText'] else 'n'}/vt={'y' if first['hasValText'] else 'n'}")
        hooks = 'yes' if r['ui_hooks'] else '-'
        print(f"| v{r['version']} | {len(r['opt_files'])} | {r.get('revenge_defs', '?')} | "
              f"{r.get('total', '-')}{' ERR:' + r['lua_error'][:40] if r.get('lua_error') else ''} | "
              f"{r.get('revenge', '-')}{shape} | {r.get('dupKeys') or '-'} | "
              f"{r.get('keyless', '-')} | {r.get('markers', '?')} | {hooks} | {r.get('revenge_refs', '?')} |")

    print('\n## Release dates (mod_info version bumps in git)\n')
    for v in sorted(dates):
        sha, date = dates[v]
        print(f'- v{v}: first commit with version={v}: {sha} ({date})')

    print('\n## Notes\n')
    for r in rows:
        first = r.get('firstRevenge')
        if first:
            print(f"- v{r['version']}: first Revenge entry label={first['label'][:60]!r}")
        if r.get('lua_error'):
            print(f"- v{r['version']}: Lua execution failed: {r['lua_error'][:120]}")


if __name__ == '__main__':
    main()
