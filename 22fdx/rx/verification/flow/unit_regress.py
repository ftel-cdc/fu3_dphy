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
# Created Date    : 2026-12-01
# Description     : Regression of a unit imported from the in-house RTL flow, from the repository alone
#                   (tests L1-<unit> and L1-<unit>-full of verification/testlist.yaml, step S4 of
#                   verification/PLAN_CFG_STATUS.md).
#-------------------------------------------------------------------------------
"""Regression of a unit imported from the in-house RTL flow, from the repository alone (tests L1-<unit>).

In a temporary folder:
  1. make_root.py: a detached worktree of $FTEL_RTL_FLOW at the commit of the record of the unit in
     verification/flow/import.json, the unit restored from 22fdx/rx (RTL from <target>/logical/, bench, checker,
     adapter, sources of the flow; every restored file checked against the rewrite of the import, the RTL of a
     unit verified in place against its sha256 in the record, RULE_DELTA RD-20); the records of
     Phase 1 to 3a built again must equal those of the repository;
  2. make unit-check dut-compile regression: every test of unit.json passes at the configuration of the contract;
     when the unit has the target regression-configs (its own verif.mk), every test passes at every verification
     configuration of schemas/final_config.json;
  3. --full: make mutation coverage inspection report, then each negative elaboration script of the unit
     (work/explore/neg_elab*.sh) must exit 0; the gates and the results of schemas/ (flow_import.record_gates) must
     equal those of the record of the import, field for field: the repository gives back what Gate 5 signed;
  4. the worktree removed: the flow checkout keeps no worktree and no branch of the run.

Usage: unit_regress.py <unit> [--full] [--jobs N] [--keep]
Environment: FTEL_RTL_FLOW, FTEL_PYTHON (Python 3.12 with jsonschema and PyYAML), VCS through a login shell; all
from verification/.env as well.
Exit status: 0 = every step passes, 1 = a step fails, 2 = N/A (no flow checkout, no VCS, the unit not imported).
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flow_import as imp                              # noqa: E402
import make_root                                       # noqa: E402
from lock import env as dot_env                        # noqa: E402

RESULTS = []


def step(name, ok, detail=""):
    RESULTS.append((name, bool(ok)))
    print(f"unit_regress: {'PASS' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""), flush=True)
    return bool(ok)


def shell(root, cmd, log, env):
    """cmd under a login shell in the root, after work/flow_env.sh; returns the exit status."""
    with open(log, "a") as fh:
        fh.write(f"### {cmd}\n")
        fh.flush()
        p = subprocess.run(["bash", "-lc", f"source work/flow_env.sh && {cmd}"], cwd=root, env=env,
                           stdout=fh, stderr=subprocess.STDOUT)
    return p.returncode


def tail(log, n=3):
    lines = open(log, errors="replace").read().strip().splitlines()
    return " | ".join(x.strip() for x in lines[-n:])


def results(path):
    """(lines, lines that are not PASS) of a regression summary."""
    lines = [x for x in open(path).read().splitlines() if x.strip()] if os.path.isfile(path) else []
    return lines, [x for x in lines if " PASS " not in f"{x} "]


def diff(a, b, at=""):
    """Paths where two JSON values differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [d for k in sorted(set(a) | set(b)) for d in diff(a.get(k), b.get(k), f"{at}.{k}" if at else k)]
    return [] if a == b else [f"{at}: {b!r} in the record, {a!r} now"]


def run(a, t, flow, env, rec):
    logs = os.path.join(t, "logs")
    os.makedirs(logs)
    got, err = None, None
    try:
        got = make_root.build_root(a.unit, flow=flow, work=os.path.join(t, "work"), detach=True)
    except imp.Stop as e:
        err = str(e)
    if not step(f"make_root.py: the unit restored from the repository at flow {rec['flow_commit']}", err is None,
                err or ""):
        return
    root, changed = got
    step("records of Phase 1 to 3a built again equal those of the repository", not changed,
         f"different: {changed or 'none'}")
    u = json.load(open(os.path.join(root, "unit.json")))
    tests = [x if isinstance(x, str) else x.get("name") for x in u["tests"]]
    log = os.path.join(logs, "make.log")
    for target in ("unit-check", "dut-compile", "regression"):
        if not step(f"make {target}", shell(root, f"make {target}", log, env) == 0, tail(log)):
            return
    lines, bad = results(os.path.join(root, "work", "sim", "regression.txt"))
    step(f"regression: {len(tests)} tests of unit.json, each PASS", len(lines) == len(tests) and not bad,
         f"{len(lines) - len(bad)}/{len(lines)} PASS" + (f"; {bad[:4]}" if bad else ""))
    has_cfg = shell(root, "make -n regression-configs", os.path.join(logs, "probe.log"), env) == 0
    if has_cfg:
        cfgs = json.load(open(os.path.join(root, "schemas", "final_config.json"))).get("verification_configurations", [])
        rc = shell(root, "make regression-configs", log, env)
        lines, bad = results(os.path.join(root, "work", "regression_configs.txt"))
        step(f"regression-configs: {len(tests)} tests at {len(cfgs)} configurations, each PASS",
             rc == 0 and cfgs and len(lines) == len(tests) * len(cfgs) and not bad,
             f"{len(lines) - len(bad)}/{len(lines)} PASS" + (f"; {bad[:4]}" if bad else ""))
    if not a.full:
        return
    for target in (f"mutation JOBS={a.jobs}", "coverage", "inspection", "report"):
        if not step(f"make {target}", shell(root, f"make {target}", log, env) == 0, tail(log)):
            return
    for sh in sorted(glob.glob(os.path.join(root, "work", "explore", "neg_elab*.sh"))):
        rel = os.path.relpath(sh, root)
        slog = os.path.join(logs, os.path.basename(sh) + ".log")
        rc = shell(root, f'VCS="$VCS_HOME/bin/vcs -full64" bash {rel}', slog, env)
        step(f"{rel}: every set as expected", rc == 0, tail(slog, 2))
    now = imp.record_gates(root)
    old = {k: rec.get(k) for k in now}
    d = diff(now, old)
    step("gates and results equal the record of the import", not d,
         "; ".join(d[:6]) if d else f"tests {now['results']['tests']}, mutation {now['results']['mutation_killed']}"
         f" (score {now['results']['mutation_global_score']}), coverage {now['results']['code_coverage']}, "
         f"eligible {now['results']['eligible_for_signoff']}/{now['results']['requirements']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("unit")
    ap.add_argument("--full", action="store_true", help="mutation, coverage, inspection, report, compared")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--keep", action="store_true", help="keep the temporary folder")
    a = ap.parse_args()
    flow = dot_env("FTEL_RTL_FLOW")
    py = dot_env("FTEL_PYTHON") or sys.executable
    if not flow or not os.path.isdir(os.path.join(flow, ".git")):
        print("unit_regress: N/A, FTEL_RTL_FLOW is not a checkout of the flow")
        sys.exit(2)
    rec = (json.load(open(imp.record_path())) if os.path.isfile(imp.record_path()) else {}).get(a.unit)
    if not rec or rec.get("stage") != "imported":
        print(f"unit_regress: N/A, verification/flow/import.json has no imported record of {a.unit}")
        sys.exit(2)
    env = dict(os.environ, VCS_HOME=os.environ.get("VCS_HOME", "/opt/synopsys/vcs/X-2025.06"), FTEL_PYTHON=py)
    probe = subprocess.run(["bash", "-lc", "command -v vcs || test -x \"$VCS_HOME/bin/vcs\""], env=env,
                           capture_output=True, text=True)
    if probe.returncode:
        print("unit_regress: N/A, no VCS")
        sys.exit(2)
    try:
        lock = make_root.flow_lock(flow)            # units run in parallel (RD-21): make_root.py waits for this run
        env[make_root.FLOW_LOCK_HELD] = lock.__enter__()
    except make_root.Stop as e:
        print(f"unit_regress: FAIL {e}")
        sys.exit(1)
    wt_before = subprocess.run(["git", "-C", flow, "worktree", "list", "--porcelain"], capture_output=True,
                               text=True).stdout
    br_before = subprocess.run(["git", "-C", flow, "branch", "--list"], capture_output=True, text=True).stdout
    t = tempfile.mkdtemp(prefix=f"unit_regress_{a.unit}_")
    root = os.path.join(t, "work", a.unit)          # the worktree of the run, whether or not a step failed
    try:
        run(a, t, flow, env, rec)
    finally:
        if os.path.isdir(root):
            subprocess.run(["git", "-C", flow, "worktree", "remove", "--force", root], capture_output=True)
        wt_after = subprocess.run(["git", "-C", flow, "worktree", "list", "--porcelain"], capture_output=True,
                                  text=True).stdout
        br_after = subprocess.run(["git", "-C", flow, "branch", "--list"], capture_output=True, text=True).stdout
        step("the flow checkout keeps no worktree and no branch of the run", wt_after == wt_before
             and br_after == br_before)
        lock.__exit__(None, None, None)
        if a.keep:
            print(f"unit_regress: kept {t} (the worktree itself is removed)")
        else:
            shutil.rmtree(t, ignore_errors=True)
    bad = [n for n, ok in RESULTS if not ok]
    print(f"unit_regress {a.unit}{' --full' if a.full else ''}: {len(RESULTS) - len(bad)}/{len(RESULTS)} steps: "
          f"{'PASS' if not bad else 'FAIL'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
