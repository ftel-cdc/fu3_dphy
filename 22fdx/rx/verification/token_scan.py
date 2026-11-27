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
# Description     : Scan the files of 22fdx/rx for private tokens (test L0-tokens of testlist.yaml).
#
# Evolution History:
# ------------------------------------------------------------------------------
# Date         Version    Author        Description
# 2026-11-27   0.1        Ho Khanh Linh Initial creation.
#
# This section is not intended for routine updates or minor design changes.
# A new version is strictly reserved for major architectural shifts
# that require software modifications across different chip generations.
#-------------------------------------------------------------------------------
"""Scan the files of 22fdx/rx for private tokens before a commit or a hand-over.

Tokens:
  - one regular expression per line (case-insensitive, '#' starts a comment) in the file named by --tokens or
    $FTEL_PRIVATE_TOKENS, kept outside the repository;
  - every value of the .env files under 22fdx/rx that names something (at least 6 characters, one letter or
    more): the library and the flow live there and must never reach a tracked file. Values are matched literally.
Files: tracked and untracked files under 22fdx/rx that git does not ignore; binary files are skipped.

Prints file:line and the number of the token, never the token itself, so that the log can be shared.
Exit: 0 clean, 1 a hit, 3 no token list given (regress.py reports N/A).
  token_scan.py [--tokens FILE] [--root DIR]
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RX = os.path.dirname(HERE)


def env_values(root):
    """Literal tokens from the .env files under root (paths given in full, never their basenames)."""
    vals = set()
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in ('.git', 'work', '__pycache__')]
        if '.env' not in files:
            continue
        for line in open(os.path.join(d, '.env'), encoding='utf-8', errors='replace'):
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            v = line.split('=', 1)[1].strip().strip('"').strip("'")
            v = os.path.expanduser(v)
            if len(v) >= 6 and re.search(r'[A-Za-z]', v):
                vals.add(v)
    return sorted(vals)


def load_tokens(path, root):
    pats = []
    for n, line in enumerate(open(path, encoding='utf-8'), 1):
        line = line.rstrip('\n')
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        try:
            pats.append((f'list:{n}', re.compile(line.strip(), re.I)))
        except re.error as e:
            sys.exit(f'{path}:{n}: bad regular expression: {e}')
    for k, v in enumerate(env_values(root), 1):
        pats.append((f'env:{k}', re.compile(re.escape(v))))
    return pats


def files_of(root):
    out = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '-z', '--', '.'], cwd=root,
                         capture_output=True, check=True).stdout
    return [f for f in out.decode().split('\0') if f]


def scan(root, pats):
    hits = []
    for rel in files_of(root):
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            continue
        data = open(p, 'rb').read()
        if b'\0' in data[:8192]:
            continue
        for n, line in enumerate(data.decode('utf-8', errors='replace').splitlines(), 1):
            for name, rx in pats:
                if rx.search(line):
                    hits.append((rel, n, name))
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--tokens', default=os.environ.get('FTEL_PRIVATE_TOKENS'))
    ap.add_argument('--root', default=RX)
    a = ap.parse_args()
    if not a.tokens:
        print('token_scan: N/A, no token list ($FTEL_PRIVATE_TOKENS or --tokens)')
        return 3
    if not os.path.isfile(a.tokens):
        print(f'token_scan: token list not found: {a.tokens}')
        return 1
    pats = load_tokens(a.tokens, a.root)
    hits = scan(a.root, pats)
    for rel, n, name in hits:
        print(f'{rel}:{n}: token {name}')
    nfiles = len(files_of(a.root))
    print(f'token_scan: {len(pats)} tokens, {nfiles} files, {len(hits)} hit(s): {"FAIL" if hits else "PASS"}')
    return 1 if hits else 0


if __name__ == '__main__':
    sys.exit(main())
