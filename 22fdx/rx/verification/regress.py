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
# Description     : The one regression process of the D-PHY receiver (22fdx/rx): runs the tests of
#                   testlist.yaml by tier, level or id, writes one summary per run, and builds the
#                   requirement status from it.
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
"""The one regression process of the D-PHY receiver (22fdx/rx). See README.md.

  regress.py list     [--tier smoke|full] [--level L0 ...]
  regress.py run      --tier smoke|full [--level L0 ...] [--only ID ...] [--streams N] [--tag TEXT] [--dry-run]
  regress.py baseline [--save NAME --since 'YYYY-MM-DD HH:MM']
  regress.py rtm      [--run DIR] [--publish]
  regress.py selftest

run: every selected test runs under a login shell (bash -lc) in its folder; its log, status and time go to
work/regress/<stamp>-<tier>/ with summary.json and summary.md. A test passes only when its exit code and the
patterns of its `pass` rule all hold. A test whose tool, variable or path is missing is N/A, never PASS; a test
after a test that did not pass is BLOCKED. Tests of one stream run one after the other in file order; up to
--streams streams run at once (default 1: one heavy run per machine).
Exit: 0 every selected test passed; 1 a test failed, timed out or was blocked; 3 incomplete (N/A, nothing
failed); 2 usage, testlist or lock error.
"""
import argparse
import collections
import concurrent.futures as cf
import datetime
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
RX = os.path.dirname(HERE)                          # 22fdx/rx: the folder every cwd of the testlist is relative to
TESTLIST = os.path.join(HERE, 'testlist.yaml')
WORK = os.path.join(HERE, 'work', 'regress')
RTM_JSON = os.path.join(RX, 'digital', 'req', 'rtm.json')
LEVELS = ('L0', 'L1', 'L2', 'L3', 'L4')
TIERS = ('smoke', 'full')
TEST_KEYS = {'id', 'level', 'tiers', 'what', 'cwd', 'cmd', 'minutes', 'pass', 'needs', 'stream', 'after', 'reqs',
             'timeout_min', 'notes'}
REQUIRED = ('id', 'level', 'tiers', 'what', 'cwd', 'cmd', 'minutes')
PASS_KEYS = {'exit', 'expect', 'reject'}
NEED_KEYS = {'tools', 'env', 'paths', 'python'}
ID_RE = re.compile(r'^L[0-4]-[A-Za-z0-9][A-Za-z0-9_.-]*$')
REQ_RE = re.compile(r'^REQ-\d{3}$')
STATUSES = ('PASS', 'FAIL', 'TIMEOUT', 'BLOCKED', 'N/A')

_procs = set()                                      # process groups still running, killed on Ctrl-C
_procs_lock = threading.Lock()


# ----------------------------------------------------------------------------- testlist
def load(path=TESTLIST):
    doc = yaml.safe_load(open(path, encoding='utf-8'))
    if not isinstance(doc, dict) or not isinstance(doc.get('tests'), list):
        raise SystemExit(f'{path}: needs a mapping with a list "tests"')
    for t in doc['tests']:
        if isinstance(t, dict):
            t.setdefault('stream', 'main')
            t.setdefault('after', [])
            t.setdefault('reqs', [])
            t.setdefault('needs', {})
            t.setdefault('pass', {})
    doc.setdefault('baselines', [])
    return doc


def validate(doc, root=RX, req_ids=None, check_paths=True):
    """Errors of a testlist: keys, ids, levels, tiers, order of `after`, pass rules, folders, scripts, REQ-IDs."""
    errs, seen = [], []
    for k, t in enumerate(doc['tests']):
        where = f'test {k + 1}'
        if not isinstance(t, dict):
            errs.append(f'{where}: not a mapping')
            continue
        where = t.get('id', where)
        for key in REQUIRED:
            if key not in t:
                errs.append(f'{where}: missing "{key}"')
        for key in set(t) - TEST_KEYS:
            errs.append(f'{where}: unknown key "{key}"')
        if 'id' in t and not ID_RE.match(str(t['id'])):
            errs.append(f'{where}: id must look like L<n>-<name>')
        if t.get('id') in seen:
            errs.append(f'{where}: duplicate id')
        if t.get('level') not in LEVELS:
            errs.append(f'{where}: level must be one of {LEVELS}')
        elif not str(t.get('id', '')).startswith(t['level'] + '-'):
            errs.append(f'{where}: id must start with its level')
        tiers = t.get('tiers')
        if not isinstance(tiers, list) or not tiers or any(x not in TIERS for x in tiers):
            errs.append(f'{where}: tiers must be a non-empty list of {TIERS}')
        if not isinstance(t.get('minutes', 0), (int, float)) or t.get('minutes', 0) <= 0:
            errs.append(f'{where}: minutes must be a positive number')
        for d in t.get('after', []):
            if d not in seen:
                errs.append(f'{where}: after "{d}", which is not an earlier test')
        p = t.get('pass', {})
        if not isinstance(p, dict) or set(p) - PASS_KEYS:
            errs.append(f'{where}: pass takes only {sorted(PASS_KEYS)}')
        else:
            for key in ('expect', 'reject'):
                for rx in p.get(key, []):
                    try:
                        re.compile(rx, re.M)
                    except re.error as e:
                        errs.append(f'{where}: pass.{key} {rx!r}: {e}')
        n = t.get('needs', {})
        if not isinstance(n, dict) or set(n) - NEED_KEYS:
            errs.append(f'{where}: needs takes only {sorted(NEED_KEYS)}')
        for r in t.get('reqs', []):
            if not REQ_RE.match(str(r)):
                errs.append(f'{where}: bad REQ-ID {r!r}')
            elif req_ids is not None and r not in req_ids:
                errs.append(f'{where}: {r} is not a requirement of {os.path.relpath(RTM_JSON, RX)}')
        if check_paths and 'cwd' in t:
            cwd = os.path.join(root, t['cwd'])
            if not os.path.isdir(cwd):
                errs.append(f'{where}: cwd {t["cwd"]} does not exist')
            else:
                for s in scripts_of(t.get('cmd', '')):
                    if not os.path.exists(os.path.join(cwd, s)):
                        errs.append(f'{where}: script {s} not found in {t["cwd"]}')
        if 'id' in t:
            seen.append(t['id'])
    for w in doc.get('baselines', []):
        if check_paths and not os.path.isdir(os.path.join(root, w)):
            errs.append(f'baselines: {w} does not exist')
    return errs


def scripts_of(cmd):
    """Relative script paths that a command runs (after bash, sh, python3 or as the first word)."""
    out = []
    for m in re.finditer(r'(?:^|[;&|(]\s*|\b(?:bash|sh|python3(?: -B| -I)*)\s+)([\w.][\w./-]*\.(?:sh|py))\b', cmd):
        out.append(m.group(1))
    return out


def select(doc, tier, levels=None, only=None):
    tests = [t for t in doc['tests'] if tier in t['tiers']]
    if levels:
        tests = [t for t in tests if t['level'] in levels]
    if only:
        unknown = set(only) - {t['id'] for t in doc['tests']}
        if unknown:
            raise SystemExit(f'unknown test id(s): {", ".join(sorted(unknown))}')
        tests = [t for t in doc['tests'] if t['id'] in only]
    return tests


# ----------------------------------------------------------------------------- environment
def read_env(path):
    vals = {}
    if os.path.isfile(path):
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                v = os.path.expanduser(v.strip().strip('"').strip("'"))
                if v:
                    vals[k.strip()] = v
    return vals


def make_env(env_file):
    env = dict(os.environ)
    for k, v in read_env(env_file).items():
        env.setdefault(k, v)
    env['DPHY_RX_VERIF'] = HERE
    return env


class Needs:
    """Whether the tools, variables and paths of a test exist; tools looked up once under a login shell."""

    def __init__(self, env, root, ctx):
        self.env, self.root, self.ctx, self.tools = env, root, ctx, {}
        self.modules = {}

    def tool(self, name):
        if name not in self.tools:
            r = subprocess.run(['bash', '-lc', f'command -v {name}'], capture_output=True, env=self.env)
            self.tools[name] = r.returncode == 0
        return self.tools[name]

    def module(self, name):
        """Whether the Python of this runner, which the tests call as python3, imports the module."""
        if name not in self.modules:
            r = subprocess.run([sys.executable, '-c', f'import {name}'], capture_output=True)
            self.modules[name] = r.returncode == 0
        return self.modules[name]

    def missing(self, t):
        n = t.get('needs', {})
        miss = [f'tool {x}' for x in n.get('tools', []) if not self.tool(x)]
        miss += [f'variable {x}' for x in n.get('env', []) if not self.env.get(x)]
        miss += [f'python module {x}' for x in n.get('python', []) if not self.module(x)]
        for p in n.get('paths', []):
            q = os.path.expandvars(os.path.expanduser(p))
            if '$' in q or not os.path.exists(os.path.join(self.root, q)):
                miss.append(f'path {p}')
        if '{baseline}' in t['cmd'] and not self.ctx.get('baseline'):
            miss.append('a saved baseline (regress.py baseline --save)')
        return ', '.join(miss) or None


# ----------------------------------------------------------------------------- one test
def judge(t, rc, text):
    p = t.get('pass', {})
    want = p.get('exit', 0)
    if rc != want:
        return f'exit {rc}, expected {want}'
    for rx in p.get('expect', []):
        if not re.search(rx, text, re.M):
            return f'missing /{rx}/'
    for rx in p.get('reject', []):
        m = re.search(rx, text, re.M)
        if m:
            return f'found /{rx}/: {m.group(0)[:80]}'
    return None


def run_test(t, root, rundir, env, ctx):
    logs = os.path.join(rundir, 'logs')
    tmp = os.path.join(rundir, 'tmp', t['id'])
    os.makedirs(logs, exist_ok=True)
    os.makedirs(tmp, exist_ok=True)
    log = os.path.join(logs, t['id'] + '.log')
    cmd = t['cmd'].strip().replace('{baseline}', ctx.get('baseline') or '')
    shim = python_shim(rundir)
    cwd = os.path.join(root, t['cwd'])
    tenv = dict(env, REGRESS_TMP=tmp, REGRESS_TEST=t['id'])
    limit = 60 * float(t.get('timeout_min', max(10.0, 3 * float(t['minutes']))))
    t0 = time.time()
    with open(log, 'w', encoding='utf-8') as f:
        f.write(f'# test {t["id"]}\n# cwd  {t["cwd"]}\n# cmd  {cmd}\n# start {now()}\n')
        f.flush()
        body = f.tell()
        p = subprocess.Popen(['bash', '-lc', f'export PATH="{shim}:$PATH"\n{cmd}'], cwd=cwd, stdout=f, stderr=subprocess.STDOUT, env=tenv,
                             start_new_session=True)
        with _procs_lock:
            _procs.add(p.pid)
        try:
            rc = p.wait(timeout=limit)
            timed_out = False
        except subprocess.TimeoutExpired:
            kill(p.pid)
            rc, timed_out = p.wait(), True
        finally:
            with _procs_lock:
                _procs.discard(p.pid)
    secs = round(time.time() - t0, 1)
    with open(log, encoding='utf-8', errors='replace') as f:
        f.seek(body)
        text = f.read()
    if timed_out:
        status, reason = 'TIMEOUT', f'killed after {limit / 60:.1f} min'
    else:
        reason = judge(t, rc, text)
        status = 'FAIL' if reason else 'PASS'
    with open(log, 'a', encoding='utf-8') as f:
        f.write(f'\n# end {now()} rc {rc} {status}{": " + reason if reason else ""}\n')
    return result(t, status, rc=rc, seconds=secs, log=os.path.relpath(log, rundir), reason=reason)


def python_shim(rundir):
    """A folder holding only python3 and python, links to the interpreter of this runner. A login shell puts the
    Python of the EDA tools first on PATH (3.11 here), and the scripts of the benches need 3.12 or later; moving
    the whole folder of this interpreter first would also shadow the other tools of the login PATH."""
    d = os.path.join(rundir, 'bin')
    if not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
        for name in ('python3', 'python'):
            try:
                os.symlink(sys.executable, os.path.join(d, name))
            except FileExistsError:
                pass
    return d


def kill(pid):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pid, sig)
        except ProcessLookupError:
            return
        time.sleep(3)


def result(t, status, rc=None, seconds=0.0, log=None, reason=None):
    return {'id': t['id'], 'level': t['level'], 'stream': t['stream'], 'status': status, 'rc': rc,
            'seconds': seconds, 'log': log, 'reason': reason, 'what': t['what']}


# ----------------------------------------------------------------------------- scheduler
def schedule(tests, streams, start, needs, echo=print):
    """Run tests: one at a time per stream in file order, up to `streams` at once; returns results in file order."""
    queues = collections.OrderedDict()
    for t in tests:
        queues.setdefault(t['stream'], collections.deque()).append(t)
    ids = {t['id'] for t in tests}
    res, running, busy = {}, {}, set()
    with cf.ThreadPoolExecutor(max_workers=max(1, streams)) as ex:
        while any(queues.values()) or running:
            moved = False
            for s, q in queues.items():
                if not q or s in busy or len(running) >= streams:
                    continue
                t = q[0]
                deps = [d for d in t['after'] if d in ids]
                if any(d not in res for d in deps):
                    continue
                q.popleft()
                moved = True
                bad = [d for d in deps if res[d]['status'] != 'PASS']
                if bad:
                    res[t['id']] = result(t, 'BLOCKED', reason='after ' + ', '.join(bad))
                    echo(f'{now()}  BLOCKED  {t["id"]} (after {", ".join(bad)})')
                    continue
                why = needs.missing(t)
                if why:
                    res[t['id']] = result(t, 'N/A', reason='needs ' + why)
                    echo(f'{now()}  N/A      {t["id"]} (needs {why})')
                    continue
                echo(f'{now()}  start    {t["id"]} [{s}] ~{t["minutes"]} min')
                running[ex.submit(start, t)] = t
                busy.add(s)
            if running:
                done, _ = cf.wait(list(running), return_when=cf.FIRST_COMPLETED)
                for fut in done:
                    t = running.pop(fut)
                    busy.discard(t['stream'])
                    r = fut.result()
                    res[t['id']] = r
                    echo(f'{now()}  {r["status"]:<8} {t["id"]} ({r["seconds"]:.0f} s)'
                         + (f': {r["reason"]}' if r['reason'] else ''))
            elif not moved:
                for q in queues.values():
                    while q:
                        t = q.popleft()
                        res[t['id']] = result(t, 'BLOCKED', reason='waits for a test that cannot run')
    return [res[t['id']] for t in tests]


def verdict(results):
    st = collections.Counter(r['status'] for r in results)
    if st['FAIL'] or st['TIMEOUT'] or st['BLOCKED']:
        return 'FAIL', 1
    if st['N/A']:
        return 'INCOMPLETE', 3
    return 'PASS', 0


# ----------------------------------------------------------------------------- run
def now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def git_info(root):
    def git(*a):
        r = subprocess.run(['git', *a], cwd=root, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ''
    dirty = [x for x in git('status', '--porcelain', '--', '.').splitlines() if x]
    return {'commit': git('rev-parse', '--short', 'HEAD'), 'dirty_files': len(dirty)}


class Lock:
    """One regression at a time on this machine (heavy runs)."""

    def __init__(self, work):
        self.path = os.path.join(work, '.lock')

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        if os.path.exists(self.path):
            try:
                pid = int(open(self.path).read().split()[0])
                os.kill(pid, 0)
                raise SystemExit(f'another regression runs (pid {pid}, {self.path}); exit 2')
            except (ValueError, IndexError, ProcessLookupError):
                pass
        with open(self.path, 'w') as f:
            f.write(f'{os.getpid()} {now()}\n')
        return self

    def __exit__(self, *exc):
        if os.path.exists(self.path):
            os.remove(self.path)


def baseline_name(work):
    p = os.path.join(work, 'baseline.json')
    return json.load(open(p))['name'] if os.path.isfile(p) else None


def do_run(a, doc, root=RX, work=WORK, env_file=os.path.join(HERE, '.env'), echo=print):
    tests = select(doc, a.tier, a.level, a.only)
    if not tests:
        raise SystemExit('no test selected')
    env = make_env(env_file)
    ctx = {'baseline': baseline_name(work)}
    needs = Needs(env, root, ctx)
    if a.dry_run:
        for t in tests:
            why = needs.missing(t)
            echo(f'{t["id"]:<28} {t["level"]} [{t["stream"]}] ~{t["minutes"]} min  '
                 + (f'N/A (needs {why})' if why else 'ready'))
        echo(f'{len(tests)} test(s), ~{sum(t["minutes"] for t in tests):.0f} min of runs')
        return 0
    with Lock(work):
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        base = os.path.join(work, f'{stamp}-{a.tier}' + (f'-{a.tag}' if a.tag else ''))
        rundir, k = base, 1
        while os.path.exists(rundir):
            k += 1
            rundir = f'{base}.{k}'
        os.makedirs(rundir)
        info = {'tier': a.tier, 'levels': a.level, 'only': a.only, 'streams': a.streams, 'tag': a.tag,
                'baseline': ctx['baseline'], 'git': git_info(root), 'started': now(),
                'python': f'{sys.executable} {sys.version.split()[0]}'}
        echo(f'regress: {len(tests)} test(s), tier {a.tier}, {a.streams} stream(s), run {rundir}')
        try:
            results = schedule(tests, a.streams, lambda t: run_test(t, root, rundir, env, ctx), needs, echo)
        except KeyboardInterrupt:
            with _procs_lock:
                for pid in list(_procs):
                    kill(pid)
            raise
        v, code = verdict(results)
        info.update(finished=now(), verdict=v, counts=dict(collections.Counter(r['status'] for r in results)),
                    tests=results)
        json.dump(info, open(os.path.join(rundir, 'summary.json'), 'w'), indent=2)
        open(os.path.join(rundir, 'summary.md'), 'w').write(summary_md(info))
        link = os.path.join(work, f'latest-{a.tier}')
        if os.path.islink(link) or os.path.exists(link):
            os.remove(link)
        os.symlink(os.path.basename(rundir), link)
        echo(f'regress: {v} {info["counts"]} -> {os.path.join(rundir, "summary.md")}')
        return code


def summary_md(info):
    rows = [f'| {r["id"]} | {r["level"]} | {r["status"]} | {r["seconds"]:.0f} | {(r["reason"] or "").replace("|", "/")} |'
            for r in info['tests']]
    return '\n'.join([
        f'# Regression {info["tier"]}: {info["verdict"]}', '',
        f'- Started {info["started"]}, finished {info["finished"]}; commit {info["git"]["commit"]}, '
        f'{info["git"]["dirty_files"]} file(s) changed in 22fdx/rx; baseline {info["baseline"] or "none"}.',
        f'- Counts: {info["counts"]}.', '',
        '| Test | Level | Status | Seconds | Reason |', '|---|---|---|---|---|', *rows, ''])


# ----------------------------------------------------------------------------- baseline
def do_baseline(a, doc, root=RX, work=WORK):
    p = os.path.join(work, 'baseline.json')
    if not a.save:
        print(open(p).read() if os.path.isfile(p) else 'no baseline saved')
        return 0
    if not a.since:
        raise SystemExit('--save needs --since "YYYY-MM-DD HH:MM" (the runs to keep: args.txt newer than that)')
    cmp_py = os.path.join(root, 'digital', 'fpga', 'tools', 'compare_runs.py')
    for w in doc['baselines']:
        r = subprocess.run([sys.executable, cmp_py, os.path.join(root, w), '--pre', a.save, '--copy',
                            '--since', a.since])
        if r.returncode:
            raise SystemExit(f'baseline: copy of {w} failed (exit {r.returncode}); nothing recorded')
    os.makedirs(work, exist_ok=True)
    json.dump({'name': a.save, 'since': a.since, 'saved': now(), 'works': doc['baselines'], 'git': git_info(root)},
              open(p, 'w'), indent=2)
    print(f'baseline {a.save} saved for {len(doc["baselines"])} bench(es)')
    return 0


# ----------------------------------------------------------------------------- requirement status
def rtm_rows(rtm_path=RTM_JSON):
    return json.load(open(rtm_path))['requirements']


def do_rtm(a, doc, work=WORK, rtm_path=RTM_JSON):
    run = a.run or next((os.path.join(work, x) for x in ('latest-full', 'latest-smoke')
                         if os.path.exists(os.path.join(work, x))), None)
    if not run or not os.path.isfile(os.path.join(run, 'summary.json')):
        raise SystemExit('no run with a summary.json (regress.py run first, or --run DIR)')
    run = os.path.realpath(run)
    info = json.load(open(os.path.join(run, 'summary.json')))
    status = {r['id']: r['status'] for r in info['tests']}
    claims = collections.defaultdict(list)
    for t in doc['tests']:
        for r in t['reqs']:
            claims[r].append(t['id'])
    out, count = [], collections.Counter()
    for q in rtm_rows(rtm_path):
        ts = claims.get(q['req_id'], [])
        got = [status.get(t, 'not run') for t in ts]
        if not ts:
            v = 'NO TEST'
        elif any(s in ('FAIL', 'TIMEOUT', 'BLOCKED') for s in got):
            v = 'FAILED'
        elif 'PASS' in got:
            v = 'VERIFIED'
        else:
            v = 'NOT RUN'
        count[v] += 1
        tests = ', '.join(f'{t} {s}' for t, s in zip(ts, got)) or '-'
        scope = 'yes' if q.get('in_rtl_scope') else 'no'
        out.append(f'| {q["req_id"]} | {q["block"]} | {q["category"]} | {scope} | '
                   f'{"yes" if q.get("rtl_traced") else "no"} | {tests} | {v} |')
    text = '\n'.join([
        '# Requirement status', '',
        f'Generated by `regress.py rtm` from run `{os.path.basename(run)}` (tier {info["tier"]}, verdict '
        f'{info["verdict"]}, commit {info["git"]["commit"]}, {info["git"]["dirty_files"]} file(s) changed) and '
        f'`digital/req/rtm.json`. Do not edit.', '',
        'VERIFIED: a test that claims the requirement passed in this run. FAILED: one failed, timed out or was '
        'blocked. NOT RUN: claimed only by tests not in this run or N/A. NO TEST: no test of testlist.yaml claims '
        'it yet.', '',
        '| Verdict | Requirements |', '|---|---|', *[f'| {k} | {count[k]} |' for k in
                                                ('VERIFIED', 'FAILED', 'NOT RUN', 'NO TEST')], '',
        '| REQ | Block | Category | RTL scope | RTL traced | Tests | Verdict |', '|---|---|---|---|---|---|---|',
        *out, ''])
    dst = os.path.join(run, 'rtm_status.md')
    open(dst, 'w').write(text)
    print(f'rtm: {dict(count)} -> {dst}')
    if a.publish:
        if info['tier'] != 'full' or info['verdict'] != 'PASS':
            raise SystemExit('rtm --publish takes only a full run whose verdict is PASS')
        shutil.copy(dst, os.path.join(HERE, 'rtm_status.md'))
        print(f'published {os.path.join(HERE, "rtm_status.md")}')
    return 0


# ----------------------------------------------------------------------------- selftest
def selftest():
    checks = []

    def check(ok, what):
        checks.append(ok)
        print(f'  {"ok  " if ok else "FAIL"} {what}')

    req_ids = {q['req_id'] for q in rtm_rows()}
    doc = load()
    errs = validate(doc, req_ids=req_ids)
    for e in errs:
        print('   ', e)
    check(not errs, f'testlist.yaml: {len(doc["tests"])} tests valid (keys, order, scripts, REQ-IDs)')
    bad = {'tests': [{'id': 'L0-a', 'level': 'L0', 'tiers': ['smoke'], 'what': 'x', 'cwd': '.', 'cmd': 'true',
                      'minutes': 1, 'after': ['L0-b'], 'reqs': ['REQ-9999']}], 'baselines': []}
    check(len(validate(load_doc(bad), check_paths=False)) >= 2, 'validate rejects an "after" to a later test and a bad REQ-ID')

    with tempfile.TemporaryDirectory() as root:
        work = os.path.join(root, 'work')
        env_file = os.path.join(root, '.env')
        open(env_file, 'w').write('REGRESS_SELFTEST_SET=1\n')

        def mk(id_, cmd, **kw):
            return dict({'id': id_, 'level': 'L0', 'tiers': ['smoke'], 'what': id_, 'cwd': '.', 'cmd': cmd,
                         'minutes': 0.05}, **kw)
        tests = [
            mk('L0-pass', 'echo "RESULT: PASS"', **{'pass': {'expect': ['^RESULT: PASS']}}),
            mk('L0-exit', 'exit 3'),
            mk('L0-planted', 'echo "RESULT: FAIL"', **{'pass': {'reject': ['^RESULT: FAIL']}}),
            mk('L0-noexpect', 'echo hello', **{'pass': {'expect': ['^RESULT: PASS']}}),
            mk('L0-tool', 'true', needs={'tools': ['no_such_tool_regress']}),
            mk('L0-var', 'true', needs={'env': ['REGRESS_SELFTEST_UNSET']}),
            mk('L0-varset', 'test "$REGRESS_SELFTEST_SET" = 1', needs={'env': ['REGRESS_SELFTEST_SET']}),
            mk('L0-pymod', 'true', needs={'python': ['no_such_module_regress']}),
            mk('L0-pymodok', 'true', needs={'python': ['json']}),
            mk('L0-blocked', 'true', after=['L0-exit']),
            mk('L0-chained', 'true', after=['L0-pass']),
            mk('L0-slow', 'sleep 30', timeout_min=0.04),
            mk('L0-base', 'test -n "{baseline}"'),
            mk('L0-sx', 'sleep 2', stream='x'),
            mk('L0-sy', 'sleep 2', stream='y'),
            mk('L0-python', 'test "$(python3 -c \'import os, sys, yaml; print(os.path.realpath(sys.executable))\')" = '
                            f'"{os.path.realpath(sys.executable)}"'),
        ]
        d = load_doc({'tests': tests, 'baselines': []})
        check(not validate(d, root=root), 'synthetic testlist valid')
        lines = []
        a = argparse.Namespace(tier='smoke', level=None, only=None, streams=2, tag='selftest', dry_run=False)
        t0 = time.time()
        code = do_run(a, d, root=root, work=work, env_file=env_file, echo=lines.append)
        wall = time.time() - t0
        info = json.load(open(os.path.join(work, 'latest-smoke', 'summary.json')))
        st = {r['id']: r['status'] for r in info['tests']}
        want = {'L0-pass': 'PASS', 'L0-exit': 'FAIL', 'L0-planted': 'FAIL', 'L0-noexpect': 'FAIL', 'L0-tool': 'N/A',
                'L0-var': 'N/A', 'L0-varset': 'PASS', 'L0-pymod': 'N/A', 'L0-pymodok': 'PASS', 'L0-blocked': 'BLOCKED', 'L0-chained': 'PASS',
                'L0-slow': 'TIMEOUT', 'L0-base': 'N/A', 'L0-sx': 'PASS', 'L0-sy': 'PASS', 'L0-python': 'PASS'}
        for k, v in want.items():
            check(st.get(k) == v, f'{k}: {st.get(k)} (expected {v})')
        check(code == 1 and info['verdict'] == 'FAIL', f'verdict FAIL, exit 1 (got {info["verdict"]}, {code})')
        check(wall < 4 * 60, f'whole synthetic run in {wall:.0f} s')
        sx = [r for r in info['tests'] if r['id'] in ('L0-sx', 'L0-sy')]
        check(all(r['seconds'] < 6 for r in sx), 'two streams ran their 2 s sleeps')
        ok_only = load_doc({'tests': [tests[0], tests[4]], 'baselines': []})
        a.streams = 1
        code = do_run(a, ok_only, root=root, work=work, env_file=env_file, echo=lines.append)
        check(code == 3, f'PASS plus N/A gives INCOMPLETE, exit 3 (got {code})')
        code = do_run(a, load_doc({'tests': [tests[0]], 'baselines': []}), root=root, work=work, env_file=env_file,
                      echo=lines.append)
        check(code == 0, f'PASS only gives exit 0 (got {code})')
        os.makedirs(work, exist_ok=True)
        open(os.path.join(work, '.lock'), 'w').write(f'{os.getpid()} held\n')
        try:
            do_run(a, ok_only, root=root, work=work, env_file=env_file, echo=lines.append)
            check(False, 'a second regression is refused while the lock is held')
        except SystemExit:
            check(True, 'a second regression is refused while the lock is held')
        os.remove(os.path.join(work, '.lock'))

        # token scan: a planted token must be found, a clean tree must pass
        repo = os.path.join(root, 'repo')
        os.makedirs(repo)
        subprocess.run(['git', 'init', '-q', repo], check=True)
        toks = os.path.join(root, 'tokens.txt')
        open(toks, 'w').write('# test list\n\\bsecretname\\b\n')
        open(os.path.join(repo, 'clean.txt'), 'w').write('nothing here\n')
        scan = [sys.executable, os.path.join(HERE, 'token_scan.py'), '--tokens', toks, '--root', repo]
        check(subprocess.run(scan, capture_output=True).returncode == 0, 'token_scan: clean tree passes')
        open(os.path.join(repo, 'leak.txt'), 'w').write('a SecretName in a line\n')
        r = subprocess.run(scan, capture_output=True, text=True)
        check(r.returncode == 1 and 'leak.txt:1: token list:2' in r.stdout and 'SecretName' not in r.stdout,
              'token_scan: a planted token is found, reported by number only')
        r = subprocess.run([sys.executable, os.path.join(HERE, 'token_scan.py'), '--root', repo], capture_output=True,
                           env={k: v for k, v in os.environ.items() if k != 'FTEL_PRIVATE_TOKENS'})
        check(r.returncode == 3, 'token_scan: no token list gives exit 3 (N/A)')
    ok = all(checks)
    print(f'SELFTEST: {"PASS" if ok else "FAIL"} ({sum(checks)}/{len(checks)} checks)')
    return 0 if ok else 1


def load_doc(doc):
    """A testlist given as a Python mapping, with the defaults of load()."""
    path = tempfile.NamedTemporaryFile('w', suffix='.yaml', delete=False)
    yaml.safe_dump(doc, path)
    path.close()
    try:
        return load(path.name)
    finally:
        os.remove(path.name)


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('list')
    p.add_argument('--tier', choices=TIERS)
    p.add_argument('--level', nargs='+', choices=LEVELS)
    p = sub.add_parser('run')
    p.add_argument('--tier', choices=TIERS, required=True)
    p.add_argument('--level', nargs='+', choices=LEVELS)
    p.add_argument('--only', nargs='+')
    p.add_argument('--streams', type=int, default=1)
    p.add_argument('--tag')
    p.add_argument('--dry-run', action='store_true')
    p = sub.add_parser('baseline')
    p.add_argument('--save')
    p.add_argument('--since')
    p = sub.add_parser('rtm')
    p.add_argument('--run')
    p.add_argument('--publish', action='store_true')
    sub.add_parser('selftest')
    a = ap.parse_args()
    if a.cmd == 'selftest':
        return selftest()
    doc = load()
    errs = validate(doc, req_ids={q['req_id'] for q in rtm_rows()})
    if errs:
        print('\n'.join(errs))
        return 2
    if a.cmd == 'list':
        tests = [t for t in doc['tests'] if (not a.tier or a.tier in t['tiers'])
                 and (not a.level or t['level'] in a.level)]
        for t in tests:
            print(f'{t["id"]:<28} {t["level"]} {",".join(t["tiers"]):<11} [{t["stream"]}] ~{t["minutes"]:<5} '
                  f'{t["what"]}')
        print(f'{len(tests)} test(s), ~{sum(t["minutes"] for t in tests):.0f} min of runs')
        return 0
    if a.cmd == 'run':
        return do_run(a, doc)
    if a.cmd == 'baseline':
        return do_baseline(a, doc)
    return do_rtm(a, doc)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            sys.exit(2)
        raise
