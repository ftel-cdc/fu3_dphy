#!/usr/bin/env python3
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Author          : Ho Khanh Linh
# Email           : linhhk26@fpt.com
# Created Date    : 2026-11-28
# Description     : Copy and proof of the flow kit of verification/flow/: which files came from the kit of the
#                   reference IP, and that a copy changes names and comments only (LOCK.json).
#
# Evolution History:
# ------------------------------------------------------------------------------
# Date         Version    Author        Description
# 2026-11-28   0.1        Ho Khanh Linh Initial creation (PLAN_FLOW_KIT.md, step S1).
#
# This section is not intended for routine updates or minor design changes.
# A new version is strictly reserved for major architectural shifts
# that require software modifications across different chip generations.
#-------------------------------------------------------------------------------
"""Copy and proof of the flow kit (verification/flow/LOCK.json).

The shared tools of the in-house RTL flow were copied from the kit of a reference IP that runs the flow. Their
logic is that of the source; only names change, by the map of LOCK.json, and the comments are written again for
this repository. The source lives outside this repository: its folder and its short name are given by
FTEL_FLOW_KIT_SRC and FTEL_FLOW_KIT_NAME (environment, else verification/.env), and LOCK.json writes them as the
placeholders {kit}, {name} and {NAME}, so that no name of the reference IP enters this repository.

Kinds of file in LOCK.json:
  copy      the source with the name map applied gives the copy, docstrings and comments aside: for Python the
            ast.dump of both, docstrings removed, is equal; for a Makefile the lines that are not comments
  adapted   the code differs from the mapped source by recorded changes: the sha256 of the normalized diff and the
            reason of each change are kept; any other change fails the check
  new       written for this repository, no source

Checks, every run: the sha256 of every file of LOCK.json, and no file of the kit outside LOCK.json (import.json,
the record of the imports, is not a file of the kit). With the source (the two variables set): the source as
recorded (else a NOTE: the source moved since the copy, the proof is that of the record), then the proof of each
copy and adapted file.

Usage:
  lock.py                          check (exit 0 PASS, 1 FAIL)
  lock.py port SRC DST             write DST (a file of this folder) from {kit}/SRC with the name map applied
  lock.py diff DST                 the normalized diff of DST against its mapped source (for an adapted file)
  lock.py record                   write the sha256 values of LOCK.json again from the files (after a reviewed change)
  lock.py selftest                 planted cases on a scratch kit
"""
import argparse
import ast
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
VER = os.path.dirname(HERE)
LOCK = os.path.join(HERE, 'LOCK.json')
# import.json is the record that flow_import.py writes (verification/flow/import.json), not a file of the kit:
# flow_import.py --check (test L0-import) checks it, file by file
SKIP = {'LOCK.json', 'import.json', '__pycache__'}


def env(key):
    v = os.environ.get(key)
    if v:
        return v
    p = os.path.join(VER, '.env')
    if os.path.isfile(p):
        for line in open(p, encoding='utf-8'):
            m = re.match(rf'{key}=(.*)$', line.strip())
            if m and m.group(1):
                return os.path.expanduser(m.group(1))
    return None


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def fill(text, kit, name):
    return text.replace('{kit}', kit or '{kit}').replace('{NAME}', (name or '{NAME}').upper()) \
        .replace('{name}', name or '{name}')


def mapped(text, lock, name):
    for old, new in lock['map']:
        text = text.replace(fill(old, None, name), new)
    return text


class Strip(ast.NodeTransformer):
    """Docstrings removed from the module, every class and every function."""
    def _body(self, node):
        self.generic_visit(node)
        b = node.body
        if b and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], 'value', None), ast.Constant) \
                and isinstance(b[0].value.value, str):
            node.body = b[1:] or [ast.Pass()]
        return node
    visit_Module = visit_ClassDef = visit_FunctionDef = visit_AsyncFunctionDef = _body


def normal(text, path):
    """Code of a file with its docstrings and comments removed, one statement per line."""
    if path.endswith('.py'):
        return ast.unparse(Strip().visit(ast.parse(text))).splitlines()
    return [l.rstrip() for l in text.splitlines() if l.strip() and not l.lstrip().startswith('#')]


def code_diff(src_text, dst_text, path):
    d = difflib.unified_diff(normal(src_text, path), normal(dst_text, path), lineterm='', n=0)
    return [l for l in d if not l.startswith(('---', '+++'))]


def kit_files(folder):
    out = []
    for dp, dns, fns in os.walk(folder):
        dns[:] = [d for d in dns if d not in SKIP]
        for f in fns:
            rel = os.path.relpath(os.path.join(dp, f), folder)
            if rel not in SKIP and not rel.endswith('.pyc'):
                out.append(rel)
    return sorted(out)


def check(folder, lock, kit, name, quiet=False):
    bad, notes = [], []
    files = lock['files']
    for rel in kit_files(folder):
        if rel.split(os.sep)[0] in lock.get('trees', []):
            continue
        if rel not in files:
            bad.append(f'{rel}: not in LOCK.json')
    for rel, e in sorted(files.items()):
        p = os.path.join(folder, rel)
        if not os.path.isfile(p):
            bad.append(f'{rel}: missing')
            continue
        if sha(p) != e.get('sha256'):
            bad.append(f'{rel}: sha256 differs from LOCK.json (changed after the last record)')
        if e['kind'] == 'new' or not (kit and name):
            continue
        src = fill(e['source'], kit, name)
        if not os.path.isfile(src):
            bad.append(f'{rel}: source {e["source"]} not found')
            continue
        if sha(src) != e['source_sha256']:
            notes.append(f'{rel}: the source moved since the copy (sha256 {sha(src)[:12]}, recorded '
                         f'{e["source_sha256"][:12]}); the proof below is skipped, that of the record stands')
            continue
        d = code_diff(mapped(open(src, encoding='utf-8').read(), lock, name), open(p, encoding='utf-8').read(), rel)
        if e['kind'] == 'copy' and d:
            bad.append(f'{rel}: kind copy, but the code differs from the mapped source in {len(d)} diff line(s)')
        if e['kind'] == 'adapted':
            h = hashlib.sha256('\n'.join(d).encode()).hexdigest()
            if h != e.get('diff_sha256'):
                bad.append(f'{rel}: kind adapted, but the code diff is not the recorded one (sha256 {h[:12]})')
    if not quiet:
        for n in notes:
            print(f'NOTE {n}')
        for b in bad:
            print(f'FAIL {b}')
    return bad, notes


def record(folder, lock, kit, name):
    for rel, e in lock['files'].items():
        p = os.path.join(folder, rel)
        e['sha256'] = sha(p)
        if e['kind'] == 'new':
            continue
        if not (kit and name):
            sys.exit('lock: record needs FTEL_FLOW_KIT_SRC and FTEL_FLOW_KIT_NAME')
        src = fill(e['source'], kit, name)
        e['source_sha256'] = sha(src)
        if e['kind'] == 'adapted':
            d = code_diff(mapped(open(src, encoding='utf-8').read(), lock, name), open(p, encoding='utf-8').read(), rel)
            e['diff_sha256'] = hashlib.sha256('\n'.join(d).encode()).hexdigest()
            e['diff_lines'] = len(d)
            if not e.get('reasons'):
                sys.exit(f'lock: {rel} is adapted: give the reason of each change in "reasons"')
    if kit:
        r = subprocess.run(['git', '-C', kit, 'log', '-1', '--format=%H'], capture_output=True, text=True)
        if r.returncode == 0:
            lock['source_commit'] = r.stdout.strip()
    return lock


def write_lock(path, lock):
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(lock, fh, indent=2, ensure_ascii=False)
        fh.write('\n')


def selftest():
    """A scratch kit with a reference name of its own: copy, adapted and new files, then planted faults."""
    ok = True

    def expect(what, cond):
        nonlocal ok
        print(f'  {"ok  " if cond else "FAIL"} {what}')
        ok &= bool(cond)

    with tempfile.TemporaryDirectory() as t:
        kit, folder = os.path.join(t, 'ref'), os.path.join(t, 'flow')
        os.makedirs(os.path.join(kit, 'sim', 'flow'))
        os.makedirs(folder)
        tool = ('#!/usr/bin/env python3\n"""Tool of m_ftel_zzq."""\nimport os\n# a comment\n'
                'def f(x):\n    """Doc."""\n    return x == 1 and os.environ.get("ZZQ_PATH") == "ftel_zzq"\n')
        open(os.path.join(kit, 'sim', 'flow', 'tool.py'), 'w').write(tool)
        open(os.path.join(kit, 'sim', 'flow', 'other.py'), 'w').write(tool)
        open(os.path.join(kit, 'sim', 'flow', 'rules.mk'), 'w').write('# head\nA := $(ZZQ_PATH)/sim/flow\nall:\n\techo $(A)\n')
        lock = {'map': [['m_ftel_{name}', 'm_ftel_dphy_rx'], ['ftel_{name}', 'ftel_dphy_rx'],
                        ['{NAME}_PATH', 'DPHY_RX_ROOT'], ['sim/flow', 'verification/flow']],
                'files': {'tool.py': {'source': '{kit}/sim/flow/tool.py', 'kind': 'copy'},
                          'other.py': {'source': '{kit}/sim/flow/other.py', 'kind': 'adapted',
                                       'reasons': ['returns 2 for the planted case']},
                          'rules.mk': {'source': '{kit}/sim/flow/rules.mk', 'kind': 'copy'},
                          'NOTE.md': {'kind': 'new'}}}
        for rel in ('tool.py', 'other.py', 'rules.mk'):
            port(kit, 'zzq', lock, f'sim/flow/{rel}', os.path.join(folder, rel))
        with open(os.path.join(folder, 'tool.py')) as fh:
            body = fh.read()
        expect('port applies the name map', 'm_ftel_dphy_rx' in body and 'DPHY_RX_ROOT' in body and 'zzq' not in body)
        open(os.path.join(folder, 'tool.py'), 'w').write(body.replace('"""Tool of', '"""Rewritten doc of')
                                                          .replace('# a comment', '# another comment'))
        o = os.path.join(folder, 'other.py')
        adapted = open(o).read().replace('return x == 1', 'return 2 if x == 2 else x == 1')
        expect('the planted adaptation is in place', 'return 2 if x == 2' in adapted)
        open(o, 'w').write(adapted)
        open(os.path.join(folder, 'NOTE.md'), 'w').write('new\n')
        record(folder, lock, kit, 'zzq')
        bad, _ = check(folder, lock, kit, 'zzq', quiet=True)
        expect('a clean kit passes (docstring and comment rewritten in a copy, one recorded change)', not bad)
        bad, _ = check(folder, lock, None, None, quiet=True)
        expect('without the source the check covers the copies alone and passes', not bad)

        def planted(what, edit, rel, want):
            p = os.path.join(folder, rel)
            keep = open(p).read()
            open(p, 'w').write(edit(keep))
            lk = json.loads(json.dumps(lock))
            lk['files'][rel]['sha256'] = sha(p)          # sha256 recorded again: only the proof can catch it
            bad, _ = check(folder, lk, kit, 'zzq', quiet=True)
            expect(what, any(want in b for b in bad))
            open(p, 'w').write(keep)

        planted('a logic change in a copy is caught (== to !=)', lambda s: s.replace('x == 1', 'x != 1'),
                'tool.py', 'kind copy')
        planted('a changed string in a copy is caught', lambda s: s.replace('"ftel_dphy_rx"', '"ftel_x"'),
                'tool.py', 'kind copy')
        planted('a Makefile recipe change in a copy is caught', lambda s: s.replace('echo', 'true'),
                'rules.mk', 'kind copy')
        planted('a second change in an adapted file is caught', lambda s: s.replace('x == 1', 'x >= 1'),
                'other.py', 'kind adapted')
        p = os.path.join(folder, 'tool.py')
        keep = open(p).read()
        open(p, 'w').write(keep + '\n# trailing comment\n')
        bad, _ = check(folder, lock, kit, 'zzq', quiet=True)
        expect('an edit after the record is caught by the sha256', any('sha256 differs' in b for b in bad))
        open(p, 'w').write(keep)
        open(os.path.join(folder, 'stray.py'), 'w').write('x = 1\n')
        bad, _ = check(folder, lock, kit, 'zzq', quiet=True)
        expect('a file outside LOCK.json is caught', any('not in LOCK.json' in b for b in bad))
        os.remove(os.path.join(folder, 'stray.py'))
        src = os.path.join(kit, 'sim', 'flow', 'tool.py')
        open(src, 'a').write('\n')
        bad, notes = check(folder, lock, kit, 'zzq', quiet=True)
        expect('a source that moved gives a NOTE, not a FAIL', not bad and any('moved' in n for n in notes))
    print(f'SELFTEST: {"PASS" if ok else "FAIL"}')
    return ok


def port(kit, name, lock, src_rel, dst):
    src = os.path.join(kit, src_rel)
    text = open(src, encoding='utf-8').read()
    with open(dst, 'w', encoding='utf-8') as fh:
        fh.write(mapped(text, lock, name))
    shutil.copymode(src, dst)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('mode', nargs='?', choices=['port', 'diff', 'record', 'selftest'])
    ap.add_argument('args', nargs='*')
    a = ap.parse_args()
    if a.mode == 'selftest':
        sys.exit(0 if selftest() else 1)
    lock = json.load(open(LOCK, encoding='utf-8'))
    kit, name = env('FTEL_FLOW_KIT_SRC'), env('FTEL_FLOW_KIT_NAME')
    if a.mode == 'port':
        src, dst = a.args
        if not (kit and name):
            sys.exit('lock: port needs FTEL_FLOW_KIT_SRC and FTEL_FLOW_KIT_NAME')
        if os.path.exists(os.path.join(HERE, dst)):
            sys.exit(f'lock: {dst} exists; remove it first to copy it again')
        port(kit, name, lock, src, os.path.join(HERE, dst))
        print(f'lock: wrote {dst} from {{kit}}/{src}')
        return
    if a.mode == 'diff':
        e = lock['files'][a.args[0]]
        src = open(fill(e['source'], kit, name), encoding='utf-8').read()
        print('\n'.join(code_diff(mapped(src, lock, name), open(os.path.join(HERE, a.args[0]), encoding='utf-8').read(),
                                  a.args[0])))
        return
    if a.mode == 'record':
        write_lock(LOCK, record(HERE, lock, kit, name))
        print(f'lock: recorded {len(lock["files"])} files')
        return
    bad, notes = check(HERE, lock, kit, name)
    n = len(lock['files'])
    proof = 'with the source' if kit and name else 'copies only (no source given)'
    print(f'lock: {n} files, {len(bad)} failure(s), {len(notes)} note(s), {proof}: {"PASS" if not bad else "FAIL"}')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
