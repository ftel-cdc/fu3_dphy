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
# Created Date    : 2026-11-27
# Description     : Superseded names (module prefix m_fpt_, define FPT_SIGNOFF) in the files of 22fdx/rx:
#                   check (test L0-names of testlist.yaml), rename, selftest.
#
# Evolution History:
# ------------------------------------------------------------------------------
# Date         Version    Author        Description
# 2026-11-27   0.1        Ho Khanh Linh Initial creation (PLAN_RENAME_FTEL.md).
#
# This section is not intended for routine updates or minor design changes.
# A new version is strictly reserved for major architectural shifts
# that require software modifications across different chip generations.
#-------------------------------------------------------------------------------
"""Superseded names in the files of 22fdx/rx: the module prefix m_fpt_ and the define FPT_SIGNOFF.

Since 2026-11-27 the names are m_ftel_ and FTEL_SIGNOFF (PLAN_RENAME_FTEL.md). An old name may stay only
on a line of the allowlist (name_scan_allow.yaml): history rows, the plan of the rename of 2026-11-04,
lines that name both the old and the new name, and the cells of the fu2 library, whose names did not change.

Allowlist entry: file (glob, relative to 22fdx/rx), why (required), and optionally
  line     regular expression a line must match (default: every line);
  section  regular expression of a Markdown heading: the entry covers the lines from that heading to the next
           heading of the same or a higher level;
  until    with section: the covered lines instead end before the next line that matches this expression, so
           that section may name any first line (a paragraph such as a decision record);
  keep     regular expression of the old-name tokens that stay on such a line (default: all of them).
A token is an old name with the identifier characters after it, for example m_fpt_lib_cg.

Files: tracked and untracked files under 22fdx/rx that git does not ignore; binary files are skipped; a
symbolic link is read as its target path. A path that holds an old name is a hit too.

  name_scan.py                     check: every old name outside the allowlist, exit 0 clean, 1 hit
  name_scan.py --rename --dry-run  what --rename would change and keep, nothing written
  name_scan.py --rename            rewrite the lines, then move the paths (git mv for tracked files)
  name_scan.py selftest            planted cases in a scratch git repository
"""
import argparse
import fnmatch
import os
import re
import shutil
import subprocess
import sys
import tempfile

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
RX = os.path.dirname(HERE)
ALLOW = os.path.join(HERE, 'name_scan_allow.yaml')
PAIRS = (('m_fpt_', 'm_ftel_'), ('FPT_SIGNOFF', 'FTEL_SIGNOFF'))
TOKEN = re.compile(r'm_fpt_[A-Za-z0-9_]*\*?|FPT_SIGNOFF')
HEADING = re.compile(r'^(#{1,6}) ')


def new_name(tok):
    for old, new in PAIRS:
        if tok.startswith(old) or old in tok:
            return tok.replace(old, new, 1)
    return tok


def load_allow(path):
    doc = yaml.safe_load(open(path, encoding='utf-8')) or []
    out = []
    for n, e in enumerate(doc, 1):
        if not isinstance(e, dict) or not e.get('file') or not e.get('why'):
            sys.exit(f'{path}: entry {n}: needs file and why')
        bad = set(e) - {'file', 'why', 'line', 'section', 'until', 'keep'}
        if bad:
            sys.exit(f'{path}: entry {n}: unknown keys {sorted(bad)}')
        try:
            out.append({'n': n, 'file': e['file'], 'why': e['why'],
                        'line': re.compile(e.get('line', '')),
                        'section': re.compile(e['section']) if e.get('section') else None,
                        'until': re.compile(e['until']) if e.get('until') else None,
                        'keep': re.compile(e['keep']) if e.get('keep') else None,
                        'used': 0})
        except re.error as x:
            sys.exit(f'{path}: entry {n}: bad regular expression: {x}')
    return out


def files_of(root):
    out = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '-z', '--', '.'], cwd=root,
                         capture_output=True, check=True).stdout
    return sorted(set(f for f in out.decode().split('\0') if f))


def read_lines(p):
    """Lines of a text file, or None for a binary file; a symbolic link gives its target as one line."""
    if os.path.islink(p):
        return [os.readlink(p)]
    if not os.path.isfile(p):
        return None
    data = open(p, 'rb').read()
    if b'\0' in data[:8192]:
        return None
    return data.decode('utf-8', errors='surrogateescape').split('\n')


def section_mask(lines, rx, until=None):
    """True for the lines under a heading that matches rx, up to the next heading of the same or higher level;
    with until, from a line that matches rx up to the next line that matches until."""
    if until is not None:
        mask, inside = [], False
        for ln in lines:
            if inside and until.search(ln):
                inside = False
            if not inside and rx.search(ln):
                inside = True
            mask.append(inside)
        return mask
    mask, level = [], None
    for ln in lines:
        m = HEADING.match(ln)
        if m:
            if level is not None and len(m.group(1)) <= level:
                level = None
            if level is None and rx.search(ln):
                level = len(m.group(1))
        mask.append(level is not None)
    return mask


def classify(rel, lines, allow):
    """Per line: list of (token, entry or None); entry None means the token must change."""
    entries = [e for e in allow if fnmatch.fnmatch(rel, e['file'])]
    masks = {e['n']: section_mask(lines, e['section'], e['until']) for e in entries if e['section']}
    out = []
    for i, ln in enumerate(lines):
        toks = TOKEN.findall(ln)
        if not toks:
            out.append([])
            continue
        res = []
        for t in toks:
            hit = None
            for e in entries:
                if e['section'] and not masks[e['n']][i]:
                    continue
                if not e['line'].search(ln):
                    continue
                if e['keep'] and not e['keep'].fullmatch(t):
                    continue
                hit = e
                break
            res.append((t, hit))
        out.append(res)
    return out


def scan(root, allow):
    """Hits outside the allowlist, kept tokens, and the planned new text of every file that changes."""
    hits, kept, plan, moves = [], [], {}, []
    for rel in files_of(root):
        if TOKEN.search(rel):
            moves.append(rel)
        p = os.path.join(root, rel)
        lines = read_lines(p)
        if lines is None:
            continue
        cls = classify(rel, lines, allow)
        new_lines, changed = [], False
        for i, (ln, res) in enumerate(zip(lines, cls), 1):
            if not res:
                new_lines.append(ln)
                continue
            out = ln
            for t, e in res:
                if e is None:
                    hits.append((rel, i, t))
                else:
                    e['used'] += 1
                    kept.append((rel, i, t, e))
            todo = {t for t, e in res if e is None}
            if todo:
                # replace each token that must change, longest first, without touching the kept ones
                def sub(m):
                    return new_name(m.group(0)) if m.group(0) in todo else m.group(0)
                out = TOKEN.sub(sub, ln)
                changed = True
            new_lines.append(out)
        if changed:
            plan[rel] = new_lines
    return hits, kept, plan, moves


def new_path(rel):
    return TOKEN.sub(lambda m: new_name(m.group(0)), rel)


def tracked(root, rel):
    return subprocess.run(['git', 'ls-files', '--error-unmatch', '--', rel], cwd=root,
                          capture_output=True).returncode == 0


def rename(root, allow, dry):
    hits, kept, plan, moves = scan(root, allow)
    for rel, lines in sorted(plan.items()):
        old = read_lines(os.path.join(root, rel))
        for i, (a, b) in enumerate(zip(old, lines), 1):
            if a != b:
                print(f'CHANGE {rel}:{i}: {a.strip()[:150]}')
                print(f'    -> {b.strip()[:150]}')
    for rel, i, t, e in kept:
        print(f'KEEP   {rel}:{i}: {t} (allow {e["n"]}: {e["why"]})')
    for rel in moves:
        print(f'MOVE   {rel} -> {new_path(rel)}')
    nlines = sum(1 for rel, ls in plan.items()
                 for a, b in zip(read_lines(os.path.join(root, rel)), ls) if a != b)
    print(f'name_scan: rename {"(dry run) " if dry else ""}{len(hits)} token(s) on {nlines} line(s) of '
          f'{len(plan)} file(s), {len(kept)} kept, {len(moves)} path(s) to move')
    if dry:
        return 0
    for rel, lines in plan.items():
        p = os.path.join(root, rel)
        if os.path.islink(p):
            os.remove(p)
            os.symlink(lines[0], p)
        else:
            with open(p, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write('\n'.join(lines))
    for rel in moves:
        dst = new_path(rel)
        os.makedirs(os.path.dirname(os.path.join(root, dst)) or root, exist_ok=True)
        if tracked(root, rel):
            subprocess.run(['git', 'mv', '--', rel, dst], cwd=root, check=True)
        else:
            os.rename(os.path.join(root, rel), os.path.join(root, dst))
    return 0


def check(root, allow):
    hits, kept, plan, moves = scan(root, allow)
    for rel, i, t in hits:
        print(f'{rel}:{i}: {t}')
    for rel in moves:
        print(f'{rel}: old name in the path')
    for e in allow:
        if not e['used']:
            print(f'name_scan: note: allow entry {e["n"]} ({e["file"]}) matches nothing')
    bad = len(hits) + len(moves)
    print(f'name_scan: {len(files_of(root))} files, {bad} hit(s), {len(kept)} kept by the allowlist: '
          f'{"FAIL" if bad else "PASS"}')
    return 1 if bad else 0


# ----------------------------------------------------------------------------- selftest
def selftest():
    ok = True

    def expect(cond, what):
        nonlocal ok
        print(f'{"PASS" if cond else "FAIL"}  {what}')
        ok &= bool(cond)

    tmp = tempfile.mkdtemp(prefix='name_scan_')
    try:
        def put(rel, text):
            p = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'w').write(text)
        put('a/m_fpt_x_wrap.sv', 'module m_fpt_x_wrap;\n  m_fpt_x u_x ();\n`ifdef FPT_SIGNOFF\n  m_fpt_lib_cg u_cg ();\n'
                                 '`endif\nendmodule\n')
        put('a/doc.md', '# Doc\n\n| v0.2 | 2026-11-04 | prefix m_fpt_ |\n\nThe wrapper is m_fpt_x_wrap.\n'
                        'Renamed m_ftel_ to m_fpt_ on purpose.\nLib fu2 cell m_fpt_lib_sync, ours m_fpt_x_sync.\n\n'
                        '## Record\n\nm_fpt_x stays here.\n\n## Next\n\nm_fpt_x changes here.\n\n'
                        '**D-1 Prefix m_fpt_** (old).\n- the wrapper m_fpt_x_wrap\n\n**D-2 Other** m_fpt_x\n')
        put('allow.yaml', '- file: "*.md"\n  line: "^\\\\| *v?[0-9]+\\\\.[0-9]+ "\n  why: revision row\n'
                          '- file: "*"\n  line: "m_ftel_.*m_fpt_"\n  why: both names\n'
                          '- file: a/doc.md\n  line: "fu2"\n  keep: "m_fpt_lib_.*"\n  why: fu2 cell\n'
                          '- file: a/doc.md\n  section: "^## Record"\n  why: a record\n'
                          '- file: a/doc.md\n  section: "^\\\\*\\\\*D-1 "\n  until: "^\\\\*\\\\*D-"\n  why: a decision\n'
                          '- file: allow.yaml\n  why: the allowlist\n'
                          '- file: a/gone.md\n  why: stale on purpose\n')
        os.symlink('m_fpt_x_wrap.sv', os.path.join(tmp, 'a/link.sv'))
        subprocess.run(['git', 'init', '-q', tmp], check=True)
        subprocess.run(['git', 'add', '-A'], cwd=tmp, check=True)
        subprocess.run(['git', '-c', 'user.name=selftest', '-c', 'user.email=selftest@localhost', 'commit', '-q',
                        '-m', 'selftest'], cwd=tmp, check=True)
        allow = lambda: load_allow(os.path.join(tmp, 'allow.yaml'))
        hits, kept, plan, moves = scan(tmp, allow())
        toks = sorted(t for _, _, t in hits)
        # code 4 (module, instance, define, fu3 cell), doc 4 (wrapper, our sync, section Next, D-2), link target 1
        expect(toks == sorted(['m_fpt_x_wrap', 'm_fpt_x', 'FPT_SIGNOFF', 'm_fpt_lib_cg',
                               'm_fpt_x_wrap', 'm_fpt_x_sync', 'm_fpt_x', 'm_fpt_x', 'm_fpt_x_wrap']),
               f'check finds the 9 planted old names outside the allowlist ({len(hits)})')
        why = sorted(e['why'] for r, _, _, e in kept if r == 'a/doc.md')
        expect(why == sorted(['revision row', 'both names', 'fu2 cell', 'a record', 'a decision', 'a decision']),
               'history row, line with both names, fu2 token, section and decision paragraph kept')
        expect(all(r != 'allow.yaml' for r, _, _ in hits), 'the allowlist does not flag itself')
        expect(sorted(moves) == ['a/m_fpt_x_wrap.sv'], 'a path with an old name is a hit')
        expect(check(tmp, allow()) == 1, 'check exits 1 on a hit')
        rename(tmp, allow(), dry=True)
        expect(os.path.exists(os.path.join(tmp, 'a/m_fpt_x_wrap.sv')), 'dry run writes nothing')
        rename(tmp, allow(), dry=False)
        doc = open(os.path.join(tmp, 'a/doc.md')).read()
        sv = open(os.path.join(tmp, 'a/m_ftel_x_wrap.sv')).read()
        expect('m_ftel_x u_x' in sv and '`ifdef FTEL_SIGNOFF' in sv and 'm_ftel_lib_cg' in sv,
               'module, define and fu3 cell renamed in the code')
        expect('| v0.2 | 2026-11-04 | prefix m_fpt_ |' in doc and 'Renamed m_ftel_ to m_fpt_ on purpose.' in doc,
               'history row and line with both names unchanged')
        expect('Lib fu2 cell m_fpt_lib_sync, ours m_ftel_x_sync.' in doc,
               'on a mixed line only the kept token stays')
        expect('m_fpt_x stays here.' in doc and 'm_ftel_x changes here.' in doc,
               'the section rule ends at the next heading')
        expect('**D-1 Prefix m_fpt_** (old).\n- the wrapper m_fpt_x_wrap' in doc and '**D-2 Other** m_ftel_x' in doc,
               'section with until ends before the next decision')
        expect(os.readlink(os.path.join(tmp, 'a/link.sv')) == 'm_ftel_x_wrap.sv', 'symbolic link retargeted')
        st = subprocess.run(['git', 'status', '--porcelain'], cwd=tmp, capture_output=True, text=True).stdout
        expect(re.search(r'^R. a/m_fpt_x_wrap\.sv -> a/m_ftel_x_wrap\.sv$', st, re.M), 'tracked file moved with git mv')
        expect(check(tmp, allow()) == 0, 'check passes after the rename')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'SELFTEST: {"PASS" if ok else "FAIL"}')
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('mode', nargs='?', choices=['selftest'])
    ap.add_argument('--rename', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--root', default=RX)
    ap.add_argument('--allow', default=ALLOW)
    a = ap.parse_args()
    if a.mode == 'selftest':
        return selftest()
    allow = load_allow(a.allow)
    if a.rename:
        return rename(a.root, allow, a.dry_run)
    return check(a.root, allow)


if __name__ == '__main__':
    sys.exit(main())
