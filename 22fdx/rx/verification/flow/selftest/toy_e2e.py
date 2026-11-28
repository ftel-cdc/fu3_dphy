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
# Description     : End-to-end run of the flow kit on the toy unit of selftest/toy/ (step S4 of
#                   verification/PLAN_FLOW_KIT.md, test L1-flow-kit).
#-------------------------------------------------------------------------------
"""End-to-end run of the flow kit of verification/flow/ on the toy unit (selftest/toy/), test L1-flow-kit.

In a temporary folder:
  1. a scratch copy of 22fdx/rx: the kit verification/flow/, verification/.env and token_scan.py, the cell
     m_ftel_dphy_rx_sync of digital/logical/, the HAS of the toy (selftest/toy/has/) as digital/doc/, the sources
     of the toy (selftest/toy/unit/) as verification/toy/flow/;
  2. make_root.py: a detached worktree of $FTEL_RTL_FLOW at its pinned commit inside the temporary folder; the
     records of Phase 1 to 3a, built again in the root, must equal those of selftest/toy/unit/schemas/;
  3. the chain of verification/flow/verif.mk on VCS: unit-check, sva-compile, tb-compile, dut-compile,
     regression, mutation, coverage, inspection;
  4. planted: no sign-off file, so make report leaves signed_off and gate 5 false, and the import is refused
     without writing anything;
  5. the sign-off file of the toy, make report and make dashboard again; a full import over the work in progress
     of the toy is refused (planted); the work in progress removed, the import, then --check;
  6. make_root.py --update: the root rebuilt from the import equals the root before it, file for file;
  7. planted: a file of the import edited, so --check fails; a test broken, so the regression fails; the
     mutation run with one test only, so mutants survive;
  8. the worktree removed: the flow checkout keeps no worktree and no branch of the run.

Usage: toy_e2e.py [--keep] [--jobs N]
       toy_e2e.py --refresh    steps 1 and 2 only, then the records of Phase 1 to 3a built in the root written back to
                               selftest/toy/unit/schemas/ (after a change of the toy, flow_spec.py or the builders)
Environment: FTEL_RTL_FLOW, FTEL_PYTHON (Python 3.12 with jsonschema and PyYAML), VCS through a login shell;
FTEL_PRIVATE_TOKENS for the scan of the import (else skipped, said so). All from verification/.env as well.
Exit status: 0 = every step and every planted case as expected, 1 = not, 2 = an input is missing.
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path.insert(0, KIT)
import flow_import as imp                              # noqa: E402
import make_root                                       # noqa: E402
from lock import env as dot_env                        # noqa: E402

RX = imp.REPO
TOY = os.path.join(HERE, "toy")
UNIT = "toy"
CELL = "m_ftel_dphy_rx_sync.sv"
RECORDS = ("structured_spec.json", "final_config.json", "verification_contract.json", "selected_testplan.json")
SNAP = ("src", "schemas", "spec", "unit.json", "Makefile", "rtl.mk", "verif.mk")
RESULTS = []


def step(name, ok, detail=""):
    RESULTS.append((name, bool(ok)))
    print(f"toy_e2e: {'PASS' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""), flush=True)
    return bool(ok)


def attempt(fn, *a, **k):
    try:
        return fn(*a, **k), None
    except imp.Stop as e:
        return None, str(e)


def scratch_repo(t):
    repo = os.path.join(t, "rx")
    skip = shutil.ignore_patterns("__pycache__", "import.json")
    shutil.copytree(KIT, os.path.join(repo, "verification", "flow"), ignore=skip)
    for f in ("token_scan.py", ".env"):
        if os.path.isfile(os.path.join(RX, "verification", f)):
            shutil.copyfile(os.path.join(RX, "verification", f), os.path.join(repo, "verification", f))
    os.makedirs(os.path.join(repo, "digital", "logical"))
    shutil.copyfile(os.path.join(RX, "digital", "logical", CELL), os.path.join(repo, "digital", "logical", CELL))
    shutil.copytree(os.path.join(TOY, "has"), os.path.join(repo, "digital", "doc"))
    shutil.copytree(os.path.join(TOY, "unit"), os.path.join(repo, "verification", UNIT, "flow"), ignore=skip)
    return repo


def make(root, target, logs, env):
    """make <target> in the root under a login shell; returns (exit status, log path)."""
    name = target.split()[0]
    log = os.path.join(logs, f"{name}.log")
    with open(log, "a") as fh:
        p = subprocess.run(["bash", "-lc", f"source work/flow_env.sh && make {target}"], cwd=root, env=env,
                           stdout=fh, stderr=subprocess.STDOUT)
    return p.returncode, log


def tail(log, n=6):
    lines = open(log, errors="replace").read().strip().splitlines()
    return " | ".join(x.strip() for x in lines[-n:])


def snapshot(root):
    out = {}
    for top in SNAP:
        p = os.path.join(root, top)
        paths = [p] if os.path.isfile(p) else glob.glob(os.path.join(p, "**", "*"), recursive=True)
        for f in paths:
            if os.path.isfile(f) and "__pycache__" not in f:
                out[os.path.relpath(f, root)] = hashlib.sha256(open(f, "rb").read()).hexdigest()
    return out


def jload(path):
    return json.load(open(path, encoding="utf-8"))


def run(a, t, flow, env):
    logs = os.path.join(t, "logs")
    os.makedirs(logs)
    work = os.path.join(t, "work")
    repo = scratch_repo(t)
    imp.REPO = repo
    step("scratch copy of 22fdx/rx with the toy unit", os.path.isfile(os.path.join(repo, "digital", "doc", "spec.md")),
         repo)

    # 2. design root
    have = [r for r in RECORDS if os.path.isfile(os.path.join(TOY, "unit", "schemas", r))]
    got, err = attempt(make_root.build_root, UNIT, flow=flow, work=work, detach=True)
    if not step("make_root.py: detached worktree, spec, verif.mk, builders of Phase 1 to 3a", err is None, err or ""):
        return None
    root, changed = got
    if a.refresh:
        for r in RECORDS:
            text = open(os.path.join(root, "schemas", r), encoding="utf-8").read()
            dst = os.path.join(TOY, "unit", "schemas", r)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, "w", encoding="utf-8").write(imp.portable(text, f"schemas/{r}", root))
        step("records written back to selftest/toy/unit/schemas/", True, ", ".join(RECORDS))
        return root
    step("records of Phase 1 to 3a built again equal those of the toy", len(have) == len(RECORDS) and not changed,
         f"{len(have)} of {len(RECORDS)} in the toy; rebuilt and different: {changed or 'none'}"
         + ("" if len(have) == len(RECORDS) else "; run toy_e2e.py --refresh"))

    # 3. chain of verif.mk
    for target in ("unit-check", "sva-compile", "tb-compile", "dut-compile", "regression",
                   f"mutation JOBS={a.jobs}", "coverage", "inspection"):
        rc, log = make(root, target, logs, env)
        if not step(f"make {target}", rc == 0, tail(log, 3)):
            return root
    reg = open(os.path.join(root, "work", "sim", "regression.txt")).read().split("\n")
    step("regression: the three tests pass", sum(" PASS " in x + " " for x in reg) == 3, " / ".join(x for x in reg if x))
    mut = jload(os.path.join(root, "work", "mutation", "results.json"))
    eq = jload(os.path.join(root, "src", "verification", "mutation_equivalent.json"))["mutants"]
    eq_keys = {(e["file"], e["line"], e["mutated"]) for e in eq}
    survived = [m for m in mut["mutants"] if m["status"] == "survived" and (m["file"], m["line"], m["mutated"]) not in eq_keys]
    step("mutation: every mutant killed or listed as equivalent", mut["total"] > 0 and not survived,
         f"{mut['killed']}/{mut['total']} killed, {len(eq)} equivalent; survivors: "
         + (", ".join(f"{m['file']}:{m['line']} {m['mutated']}" for m in survived[:8]) or "none"))
    cov = jload(os.path.join(root, "work", "sim", "cov_summary.json"))
    step("coverage: summary written", cov.get("final_pct") is not None, f"{cov['metric']} {cov['final_pct']}%")
    ins = jload(os.path.join(root, "work", "inspection.json"))
    pc = ins["_positive_control"]
    step("inspection: REQ-005 passes, every planted defect caught", ins.get("REQ-005", {}).get("pass")
         and all(x["caught"] for x in pc), f"{len(ins['REQ-005']['checks'])} checks; "
         f"{sum(x['caught'] for x in pc)}/{len(pc)} planted defects caught")

    # 4. no sign-off file
    rc, log = make(root, "report", logs, env)
    rtm = jload(os.path.join(root, "schemas", "rtm.json"))
    unsigned = not os.path.exists(os.path.join(root, "work", "gate5_signoff.json"))
    step("planted: without the sign-off file signed_off and gate 5 stay false", rc == 0 and unsigned
         and rtm["metadata"]["gate_5_approved"] is False and not any(r["signed_off"] for r in rtm["requirements"]),
         f"{sum(r['eligible_for_signoff'] for r in rtm['requirements'])}/{len(rtm['requirements'])} eligible")
    _, err = attempt(imp.do_import, UNIT, root, None)
    step("planted: the import before Gate 5 is refused and writes nothing", err and "Gate 5" in err
         and not os.path.exists(imp.record_path()) and not glob.glob(os.path.join(repo, "digital", "logical", "*toy*")),
         (err or "")[:100])

    # 5. sign-off, import
    shutil.copyfile(os.path.join(TOY, "gate5_signoff.json"), os.path.join(root, "work", "gate5_signoff.json"))
    rc, log = make(root, "report", logs, env)
    rc2, log2 = make(root, "dashboard", logs, env)
    rtm = jload(os.path.join(root, "schemas", "rtm.json"))
    step("with the sign-off file: every requirement signed, gate 5 approved, dashboard written",
         rc == 0 and rc2 == 0 and rtm["metadata"]["gate_5_approved"] is True
         and all(r["signed_off"] for r in rtm["requirements"])
         and os.path.isfile(os.path.join(root, "work", "gate5_dashboard.md")), tail(log, 2))
    tokens = dot_env("FTEL_PRIVATE_TOKENS")
    _, err = attempt(imp.do_import, UNIT, root, tokens)
    out, _, _ = imp.rtl_files(UNIT, root, imp.target_of(UNIT))
    out.update(imp.flow_sources(UNIT, root, False))
    stale = imp.not_written(UNIT, out)
    step("planted: a full import over the work in progress of the toy is refused, lists it, writes nothing",
         err and "git rm" in err and stale and all(s in err for s in stale) and not os.path.exists(imp.record_path()),
         f"{len(stale)} files listed")
    for rel in stale:                      # in the scratch copy only: the work in progress that the import supersedes
        os.remove(os.path.join(repo, rel))
    _, err = attempt(imp.do_import, UNIT, root, tokens)
    step("the import into the scratch copy (tokens " + ("scanned" if tokens else "not scanned: no list") + ")",
         err is None, err or "")
    if err:
        return root
    _, err = attempt(imp.do_check, UNIT)
    step("--check after the import", err is None, err or "")

    # 6. round trip
    before = snapshot(root)
    got, err = attempt(make_root.build_root, UNIT, update=True, flow=flow, work=work, detach=True)
    after = snapshot(root)
    diff = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    rebuilt = got[1] if got else ["(no root)"]
    step("make_root.py --update: the root made again from the import equals the root before it",
         err is None and not diff and not rebuilt,
         err or f"{len(before)} files compared; different: {diff[:8] or 'none'}; records rebuilt and different: "
         f"{rebuilt or 'none'}")

    # 7. planted
    p = os.path.join(repo, "digital", "logical", "m_ftel_dphy_rx_toy_cnt.sv")
    keep = open(p).read()
    open(p, "a").write("// edited after the import\n")
    _, err = attempt(imp.do_check, UNIT)
    step("planted: a file of the import edited, --check fails", err and "m_ftel_dphy_rx_toy_cnt.sv" in err)
    open(p, "w").write(keep)
    tc = os.path.join(root, "src", "tb", "tests", "tc_002.svh")
    text = open(tc).read()
    broken = text.replace("  cycles(6);\nendtask", "  cycles(6);\n  errors++;\nendtask")
    open(tc, "w").write(broken)
    rc1, _ = make(root, "dut-compile", logs, env)
    rc2, _ = make(root, "regression", logs, env)
    reg = open(os.path.join(root, "work", "sim", "regression.txt")).read()
    step("planted: a broken test, the regression fails", broken != text and rc1 == 0 and rc2 != 0 and "tc_002 FAIL" in reg,
         " / ".join(x for x in reg.split("\n") if x))
    one = os.path.join(t, "mutation_one_test")
    os.makedirs(one)
    shutil.copyfile(os.path.join(root, "work", "mutation", "mutants.json"), os.path.join(one, "mutants.json"))
    p = subprocess.run([dot_env("FTEL_PYTHON") or sys.executable, os.path.join(repo, "verification", "flow", "run_mutation.py"),
                        "--simv", os.path.join(root, "work", "mutation", "simv"),
                        "--vec", os.path.join(root, "work", "vectors"), "--out", one, "--tests", "tc_001",
                        "--jobs", str(a.jobs), "--seed", "1", "--timeout", "60"], cwd=root, env=env,
                       capture_output=True, text=True)
    res = jload(os.path.join(one, "results.json")) if os.path.isfile(os.path.join(one, "results.json")) else {}
    step("planted: the mutation with one test only (tc_001), mutants survive", p.returncode == 0
         and res.get("survived", 0) > len(survived), f"{res.get('survived')} survived of {res.get('total')}")
    return root


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--keep", action="store_true", help="keep the temporary folder")
    ap.add_argument("--refresh", action="store_true", help="write the records of Phase 1 to 3a back to the toy")
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    flow = dot_env("FTEL_RTL_FLOW")
    py = dot_env("FTEL_PYTHON") or sys.executable
    if not flow or not os.path.isdir(os.path.join(flow, ".git")):
        print("toy_e2e: N/A, FTEL_RTL_FLOW is not a checkout of the flow")
        sys.exit(2)
    env = dict(os.environ, VCS_HOME=os.environ.get("VCS_HOME", "/opt/synopsys/vcs/X-2025.06"))
    probe = subprocess.run(["bash", "-lc", "command -v vcs || test -x \"$VCS_HOME/bin/vcs\""], env=env,
                           capture_output=True, text=True)
    if probe.returncode:
        print("toy_e2e: N/A, no VCS")
        sys.exit(2)
    wt_before = subprocess.run(["git", "-C", flow, "worktree", "list", "--porcelain"], capture_output=True,
                               text=True).stdout
    br_before = subprocess.run(["git", "-C", flow, "branch", "--list"], capture_output=True, text=True).stdout
    t = tempfile.mkdtemp(prefix="toy_e2e_")
    keep_repo = imp.REPO
    root = os.path.join(t, "work", UNIT)          # the worktree of the run, whether or not a step failed
    try:
        run(a, t, flow, dict(env, FTEL_PYTHON=py))
    finally:
        imp.REPO = keep_repo
        if os.path.isdir(root):
            subprocess.run(["git", "-C", flow, "worktree", "remove", "--force", root], capture_output=True)
        wt_after = subprocess.run(["git", "-C", flow, "worktree", "list", "--porcelain"], capture_output=True,
                                  text=True).stdout
        br_after = subprocess.run(["git", "-C", flow, "branch", "--list"], capture_output=True, text=True).stdout
        step("the flow checkout keeps no worktree and no branch of the run", wt_after == wt_before
             and br_after == br_before)
        if a.keep:
            print(f"toy_e2e: kept {t}")
        else:
            shutil.rmtree(t, ignore_errors=True)
    bad = [n for n, ok in RESULTS if not ok]
    print(f"toy_e2e: {len(RESULTS) - len(bad)}/{len(RESULTS)} steps: {'PASS' if not bad else 'FAIL'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
