#!/usr/bin/env python3
"""Textual audit index; not Lua parsing or runtime reachability analysis."""
from pathlib import Path
import argparse, re, subprocess, difflib
from collections import defaultdict

ROOT=Path(__file__).resolve().parents[2]
MOD=ROOT/'Campaign_AI_Overhaul'
BASE='https://github.com/IntenceResearching/PrivateStuff/blob/'
FA='https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/'
COMMIT='1fc26b0'

def link(p,n):
    return f'[{n}]({BASE}{COMMIT}/{p.as_posix()}#L{n})'

def scan(text):
    funcs=[]; calls=defaultdict(list); keys=defaultdict(list); opts=defaultdict(list); fields=defaultdict(list)
    block=False
    for n,line in enumerate(text.splitlines(),1):
        t=line.strip()
        if block:
            if ']]' in t:block=False
            continue
        if t.startswith('--[['):
            if ']]' not in t[4:]:block=True
            continue
        if t.startswith('--'):continue
        m=re.match(r'\s*(?:local\s+)?function\s+([\w\.:]+)\s*\(',line) or re.match(r'\s*([\w\.]+)\s*=\s*function\s*\(',line)
        if m:funcs.append((m.group(1),n))
        for x in set(re.findall(r'\b(Issue[A-Za-z0-9_]+)\s*\(',line)):
            calls[x].append(n)
        for x in set(re.findall(r':(MoveToLocation|AggressiveMoveToLocation|Patrol|AttackTarget|Stop|PlatoonDisband|DisbandPlatoon|AssignUnitsToPlatoon|CombinePlatoons|SetAIPlan|ForkAIThread|Kill|Destroy|SetVeterancy|SetPaused|AddDestroyCallback|AddUnitCallback|CreateUnitDestroyedTrigger)\s*\(',line)):
            calls[':'+x].append(n)
        for x in set(re.findall(r"\[['\"]([^'\"]+)['\"]\]\s*=",line)):
            keys[x].append(n)
        for x in set(re.findall(r'\bScenarioInfo\.Options\.([A-Za-z_][A-Za-z0-9_]*)',line)):
            opts[x].append(n)
        for x in set(re.findall(r'\b(?:self|bManager|manager|aiBrain|brain|platoon|unit)\.([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)',line)):
            fields[x].append(n)
    return funcs,calls,keys,opts,fields

def chunks(items,p):
    out=[]
    for name,ns in sorted(items.items(),key=lambda a:a[0].lower()):
        out.append('`'+name.replace('`','')+'`: '+', '.join(link(p,n) for n in ns))
    return '; '.join(out) if out else '—'

def main():
    a=argparse.ArgumentParser();a.add_argument('--faf',type=Path,required=True);args=a.parse_args()
    lookup={p.relative_to(args.faf).as_posix().lower():p for p in args.faf.rglob('*.lua')}
    files=sorted(p for p in MOD.rglob('*') if p.is_file() and (p.suffix=='.lua'))
    out=['# ASSIST1.2 — машинный индекс исходников', '',
         f'Фиксированный снимок мода `{COMMIT}`, база FAF `f643861f1a37c4f7d72d66582d7cd495c442a515`. Список привязан к строкам снимка, а не к движущемуся HEAD.',
         'Индекс строится регулярными выражениями: это указатель **текстовых вхождений**, не полный Lua AST, не proof-of-reachability и не доказательство исполнения в игре. Игнорируются полнострочные комментарии и простые блочные комментарии; сложные случаи и динамические вызовы могут быть пропущены. Ключи таблиц могут быть данными, а не экспортами. Точные параметры/ветви — в исходном файле.',
         'FAF-колонка показывает одноимённый файл в закреплённом FAF без учёта overlay co-op и других модов. Счётчики diff отражают **текст**, а не количество семантически изменённых строк. Встроенная исходная версия v21 и изменения до исходного коммита сессии не отделяются автоматически.', '',
         '| Файл | Строк | FAF | Текст +/- относительно FAF | Функций | Командных API | Именованных ключей |','|---|---:|---|---:|---:|---:|---:|']
    records=[]
    for p in files:
        rel=p.relative_to(ROOT); text=p.read_text(errors='replace'); lines=text.splitlines();scanres=scan(text); funcs,calls,keys,opts,fields=scanres
        if 'hook' in p.parts:
            sub=p.relative_to(MOD/'hook').as_posix(); other=lookup.get(sub.lower())
        else:other=None
        if other:
            upstream=other.relative_to(args.faf).as_posix(); src=other.read_text(errors='replace').splitlines()
            changes=list(difflib.ndiff(src,lines)); added=sum(x.startswith('+ ') for x in changes);deleted=sum(x.startswith('- ') for x in changes)
            fref=f'[FAF]({FA}{upstream})'; delta=f'+{added}/−{deleted}'
        else:fref='не найден одноимённый файл';delta='—'
        reltxt=rel.as_posix();out.append(f'| [{reltxt}]({BASE}{COMMIT}/{reltxt}) | {len(lines)} | {fref} | {delta} | {len(funcs)} | {sum(map(len,calls.values()))} | {sum(map(len,keys.values()))} |')
        records.append((p,rel,scanres))
    out += ['', '## Подробный указатель', '']
    for p,rel,(funcs,calls,keys,opts,fields) in records:
        out += ['### '+rel.as_posix(), '']
        out += ['**Функции / методы:** '+('; '.join('`'+name+'` '+link(rel,n) for name,n in funcs) if funcs else 'нет распознанных объявлений'), '']
        out += ['**Приказы и операции над отрядами / объектами (текстовые вызовы):** '+chunks(calls,rel), '']
        out += ['**Чтения ScenarioInfo.Options:** '+chunks(opts,rel), '']
        out += ['**Прямые присваивания полям self/brain/platoon/unit:** '+chunks(fields,rel), '']
        out += ['**Именованные ключи таблиц [`…`]:** '+chunks(keys,rel), '']
    out += ['## Внешний runtime и оговорки','', 'Нативные функции `Issue*`, методы `moho`, scheduler, pathfinding, собственно `GetGuards`, владение unit/platoon и реальные разрешения hook определяются движком/активными модами. Список вызовов — не описание внутренней реализации. Не включены динамически вычисляемые имена и все неименованные элементы таблиц. См. `MOD-TECHNICAL-REFERENCE.md`.', '']
    path=ROOT/'campaign-ai-overhaul-audit/MOD-API-INDEX.md';path.write_text('\n'.join(out));print('wrote',path,'files',len(files),'bytes',path.stat().st_size)
if __name__=='__main__':main()
