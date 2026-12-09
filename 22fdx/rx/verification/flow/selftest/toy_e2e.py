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
Then the same steps again for the toy verified in place (RULE_DELTA RD-20), steps named "in place:":
  - the RTL of selftest/toy/in_place/ (the toy in the style of the core: packages, typed parameters, sensitivity
    with or; the same ports and behaviour) and its two packages in digital/logical/ of the scratch copy;
  - the manifest names them under rtl_in_place and reuse, the sources of the toy hold no src/rtl/, the inspection
    of unit.json keeps only the checks that RD-20 allows;
  - make_root.py copies the RTL byte for byte and read-only; the import writes no RTL and records its sha256;
  - planted besides: the RTL edited in the root, so the import is refused; the RTL changed in digital/logical/
    after the Gate 5, so --check fails.

Usage: toy_e2e.py [--keep] [--jobs N] [--variant flow|in_place|both]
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
IN_PLACE = os.path.join(TOY, "in_place")
UNIT = "toy"
CELL = "m_ftel_dphy_rx_sync.sv"
# checks of the inspection that RULE_DELTA RD-20 leaves out for a unit verified in place (they test the style)
RD20_OUT = ("block_names", "internal_names", "localparam_names", "rule_check", "no_parameter", "clock_reset_ports",
            "instances", "top_structural")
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


def scratch_repo(t, in_place=False):
    repo = os.path.join(t, "rx")
    skip = shutil.ignore_patterns("__pycache__", "import.json")
    shutil.copytree(KIT, os.path.join(repo, "verification", "flow"), ignore=skip)
    for f in ("token_scan.py", ".env"):
        if os.path.isfile(os.path.join(RX, "verification", f)):
            shutil.copyfile(os.path.join(RX, "verification", f), os.path.join(repo, "verification", f))
    logical = os.path.join(repo, "digital", "logical")
    os.makedirs(logical)
    shutil.copyfile(os.path.join(RX, "digital", "logical", CELL), os.path.join(logical, CELL))
    shutil.copytree(os.path.join(TOY, "has"), os.path.join(repo, "digital", "doc"))
    unit_src = os.path.join(TOY, "unit")

    def skip_unit(d, names):                # in place: the sources of the toy hold no src/rtl/ (RD-20)
        return set(skip(d, names)) | ({"rtl"} if in_place and os.path.samefile(d, os.path.join(unit_src, "src"))
                                      else set())
    shutil.copytree(unit_src, os.path.join(repo, "verification", UNIT, "flow"), ignore=skip_unit)
    if in_place:                            # the RTL of the toy in the style of the core, in digital/logical/
        for n in sorted(os.listdir(IN_PLACE)):
            shutil.copyfile(os.path.join(IN_PLACE, n), os.path.join(logical, n))
        mods = sorted(n[:-3] for n in os.listdir(IN_PLACE) if n.startswith("m_"))
        man = (f"rtl_in_place: [{', '.join(mods)}]\n"
               f"reuse: [{', '.join(n[:-3] for n in imp.PACKAGES)}, {CELL[:-3]}]\n")
        blk = os.path.join(repo, "digital", "doc", "blocks", f"{imp.PREFIX}_{UNIT}.md")
        text = open(blk, encoding="utf-8").read()
        open(blk, "w", encoding="utf-8").write(text.replace(f"block: {UNIT}\n", f"block: {UNIT}\n{man}", 1))
        uj = os.path.join(repo, "verification", UNIT, "flow", "unit.json")
        u = json.load(open(uj, encoding="utf-8"))
        u["inspection"]["checks"] = {r: [c for c in cs if c not in RD20_OUT]
                                     for r, cs in u["inspection"]["checks"].items()}
        u["mutation"]["skip_files"] = list(imp.PACKAGES) + u["mutation"]["skip_files"]   # src/reuse/: never mutated
        open(uj, "w", encoding="utf-8").write(json.dumps(u, indent=2) + "\n")
    return repo


def sums(folder):
    return {n: hashlib.sha256(open(os.path.join(folder, n), "rb").read()).hexdigest() for n in sorted(os.listdir(folder))}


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


def run(a, t, flow, env, in_place=False):
    def st(name, ok, detail=""):
        return step(("in place: " if in_place else "") + name, ok, detail)
    logs = os.path.join(t, "logs")
    os.makedirs(logs)
    work = os.path.join(t, "work")
    repo = scratch_repo(t, in_place)
    imp.REPO = repo
    logical = os.path.join(repo, "digital", "logical")
    st("scratch copy of 22fdx/rx with the toy unit", os.path.isfile(os.path.join(repo, "digital", "doc", "spec.md")),
         repo)

    # 2. design root
    have = [r for r in RECORDS if os.path.isfile(os.path.join(TOY, "unit", "schemas", r))]
    got, err = attempt(make_root.build_root, UNIT, flow=flow, work=work, detach=True)
    if not st("make_root.py: detached worktree, spec, verif.mk, builders of Phase 1 to 3a", err is None, err or ""):
        return None
    root, changed = got
    if a.refresh:
        for r in RECORDS:
            text = open(os.path.join(root, "schemas", r), encoding="utf-8").read()
            dst = os.path.join(TOY, "unit", "schemas", r)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, "w", encoding="utf-8").write(imp.portable(text, f"schemas/{r}", root))
        st("records written back to selftest/toy/unit/schemas/", True, ", ".join(RECORDS))
        return root
    st("records of Phase 1 to 3a built again equal those of the toy", len(have) == len(RECORDS) and not changed,
         f"{len(have)} of {len(RECORDS)} in the toy; rebuilt and different: {changed or 'none'}"
         + ("" if len(have) == len(RECORDS) else "; run toy_e2e.py --refresh"))
    rtl = sorted(n for n in os.listdir(IN_PLACE) if n.startswith("m_"))
    if in_place:
        held = sorted(os.listdir(os.path.join(root, "src", "rtl")))
        st("the RTL of digital/logical/ in src/rtl/ byte for byte and read-only, the packages and the cell in "
           "src/reuse/", [n for n in held if n.endswith(".sv")] == rtl
           and all(open(os.path.join(root, "src", "rtl", n), "rb").read() == open(os.path.join(logical, n), "rb").read()
                   and not os.access(os.path.join(root, "src", "rtl", n), os.W_OK) for n in rtl)
           and all(os.path.isfile(os.path.join(root, imp.REUSE_DIR, n)) for n in imp.PACKAGES + (CELL,)),
           f"src/rtl/ holds {held}")
    logical0 = sums(logical)

    # 3. chain of verif.mk
    for target in ("unit-check", "sva-compile", "tb-compile", "dut-compile", "regression",
                   f"mutation JOBS={a.jobs}", "coverage", "inspection"):
        rc, log = make(root, target, logs, env)
        if not st(f"make {target}", rc == 0, tail(log, 3)):
            return root
    reg = open(os.path.join(root, "work", "sim", "regression.txt")).read().split("\n")
    st("regression: the three tests pass", sum(" PASS " in x + " " for x in reg) == 3, " / ".join(x for x in reg if x))
    mut = jload(os.path.join(root, "work", "mutation", "results.json"))
    eq = jload(os.path.join(root, "src", "verification", "mutation_equivalent.json"))["mutants"]
    eq_keys = {(e["file"], e["line"], e["mutated"]) for e in eq}
    survived = [m for m in mut["mutants"] if m["status"] == "survived" and (m["file"], m["line"], m["mutated"]) not in eq_keys]
    st("mutation: every mutant killed or listed as equivalent", mut["total"] > 0 and not survived,
         f"{mut['killed']}/{mut['total']} killed, {len(eq)} equivalent; survivors: "
         + (", ".join(f"{m['file']}:{m['line']} {m['mutated']}" for m in survived[:8]) or "none"))
    cov = jload(os.path.join(root, "work", "sim", "cov_summary.json"))
    st("coverage: summary written", cov.get("final_pct") is not None, f"{cov['metric']} {cov['final_pct']}%")
    ins = jload(os.path.join(root, "work", "inspection.json"))
    pc = ins["_positive_control"]
    st("inspection: REQ-005 passes, every planted defect caught", ins.get("REQ-005", {}).get("pass")
         and all(x["caught"] for x in pc), f"{len(ins['REQ-005']['checks'])} checks; "
         f"{sum(x['caught'] for x in pc)}/{len(pc)} planted defects caught")

    # 4. no sign-off file
    rc, log = make(root, "report", logs, env)
    rtm = jload(os.path.join(root, "schemas", "rtm.json"))
    unsigned = not os.path.exists(os.path.join(root, "work", "gate5_signoff.json"))
    st("planted: without the sign-off file signed_off and gate 5 stay false", rc == 0 and unsigned
         and rtm["metadata"]["gate_5_approved"] is False and not any(r["signed_off"] for r in rtm["requirements"]),
         f"{sum(r['eligible_for_signoff'] for r in rtm['requirements'])}/{len(rtm['requirements'])} eligible")
    _, err = attempt(imp.do_import, UNIT, root, None)
    st("planted: the import before Gate 5 is refused and writes nothing", err and "Gate 5" in err
         and not os.path.exists(imp.record_path()) and sums(logical) == logical0, (err or "")[:100])

    # 5. sign-off of format 2 (RULE_DELTA RD-21): the words of the signer, the requirements and the sha256 of what
    # was shown (build_report.py --digest); a change after the signature leaves every requirement unsigned
    import build_report
    sign = jload(os.path.join(TOY, "gate5_signoff.json"))
    sign.update(format=2, sha256=build_report.digest(root), requirements=[
        r["req_id"] for r in jload(os.path.join(root, "schemas", "structured_spec.json"))["requirements"]])
    with open(os.path.join(root, "work", "gate5_signoff.json"), "w") as fh:
        json.dump(sign, fh, indent=2)
    ev = os.path.join(root, "work", "gate5_evidence.md")
    ev0 = open(ev).read() if os.path.isfile(ev) else None
    with open(ev, "a") as fh:
        fh.write("\n### E9. planted: an item written after the signature\n")
    rc, log = make(root, "report", logs, env)
    rtm = jload(os.path.join(root, "schemas", "rtm.json"))
    st("planted: the evidence changed after a signature of format 2, nothing signed", rc == 0
         and rtm["metadata"]["gate_5_approved"] is False and not any(r["signed_off"] for r in rtm["requirements"])
         and "stale" in tail(log, 4), tail(log, 3))
    if ev0 is None:
        os.remove(ev)
    else:
        with open(ev, "w") as fh:
            fh.write(ev0)
    rc, log = make(root, "report", logs, env)
    rc2, log2 = make(root, "dashboard", logs, env)
    rtm = jload(os.path.join(root, "schemas", "rtm.json"))
    st("with the sign-off file: every requirement signed, gate 5 approved, dashboard written",
         rc == 0 and rc2 == 0 and rtm["metadata"]["gate_5_approved"] is True
         and all(r["signed_off"] for r in rtm["requirements"])
         and os.path.isfile(os.path.join(root, "work", "gate5_dashboard.md")), tail(log, 2))
    tokens = dot_env("FTEL_PRIVATE_TOKENS")
    _, err = attempt(imp.do_import, UNIT, root, tokens)
    out = imp.rtl_files(UNIT, root, imp.target_of(UNIT))[0]
    out.update(imp.flow_sources(UNIT, root, False))
    stale = imp.not_written(UNIT, out)
    st("planted: a full import over the work in progress of the toy is refused, lists it, writes nothing",
         err and "git rm" in err and stale and all(s in err for s in stale) and not os.path.exists(imp.record_path()),
         f"{len(stale)} files listed")
    for rel in stale:                      # in the scratch copy only: the work in progress that the import supersedes
        os.remove(os.path.join(repo, rel))
    _, err = attempt(imp.do_import, UNIT, root, tokens)
    st("the import into the scratch copy (tokens " + ("scanned" if tokens else "not scanned: no list") + ")",
         err is None, err or "")
    if err:
        return root
    _, err = attempt(imp.do_check, UNIT)
    st("--check after the import", err is None, err or "")
    if in_place:
        rec = jload(imp.record_path())[UNIT]
        st("the import writes no RTL, records the sha256 of the RTL and of the two packages",
           sums(logical) == logical0 and sorted(rec.get("rtl_in_place", {})) == [n[:-3] for n in rtl]
           and all(n[:-3] in rec.get("reuse", {}) for n in imp.PACKAGES)
           and not any("/logical/" in k for k in rec["files"]), f"rtl_in_place {sorted(rec.get('rtl_in_place', {}))}")

    # 6. round trip
    before = snapshot(root)
    got, err = attempt(make_root.build_root, UNIT, update=True, flow=flow, work=work, detach=True)
    after = snapshot(root)
    diff = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    rebuilt = got[1] if got else ["(no root)"]
    st("make_root.py --update: the root made again from the import equals the root before it",
         err is None and not diff and not rebuilt,
         err or f"{len(before)} files compared; different: {diff[:8] or 'none'}; records rebuilt and different: "
         f"{rebuilt or 'none'}")

    # 7. planted
    p = os.path.join(repo, "digital", "logical", "m_ftel_dphy_rx_toy_cnt.sv")
    keep = open(p).read()
    open(p, "a").write("// edited after the import\n")
    _, err = attempt(imp.do_check, UNIT)
    st("planted: the RTL changed in digital/logical/ after the Gate 5, --check fails" if in_place else
       "planted: a file of the import edited, --check fails",
       err and "m_ftel_dphy_rx_toy_cnt.sv" in err and (not in_place or "Gate 5" in err), (err or "")[:120])
    open(p, "w").write(keep)
    if in_place:
        rp = os.path.join(root, "src", "rtl", "m_ftel_dphy_rx_toy_cnt.sv")
        keep_r = open(rp, "rb").read()
        os.chmod(rp, 0o644)
        open(rp, "a").write("// edited in the root\n")
        rec_before = open(imp.record_path()).read()
        _, err = attempt(imp.do_import, UNIT, root, tokens)
        st("planted: the RTL edited in the root, the import is refused and writes nothing",
           err and "never edited in the root" in err and open(imp.record_path()).read() == rec_before
           and sums(logical) == logical0, (err or "")[:120])
        open(rp, "wb").write(keep_r)
        os.chmod(rp, 0o444)
    tc = os.path.join(root, "src", "tb", "tests", "tc_002.svh")
    text = open(tc).read()
    broken = text.replace("  cycles(6);\nendtask", "  cycles(6);\n  errors++;\nendtask")
    open(tc, "w").write(broken)
    rc1, _ = make(root, "dut-compile", logs, env)
    rc2, _ = make(root, "regression", logs, env)
    reg = open(os.path.join(root, "work", "sim", "regression.txt")).read()
    st("planted: a broken test, the regression fails", broken != text and rc1 == 0 and rc2 != 0 and "tc_002 FAIL" in reg,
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
    st("planted: the mutation with one test only (tc_001), mutants survive", p.returncode == 0
         and res.get("survived", 0) > len(survived), f"{res.get('survived')} survived of {res.get('total')}")
    return root


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--keep", action="store_true", help="keep the temporary folder")
    ap.add_argument("--refresh", action="store_true", help="write the records of Phase 1 to 3a back to the toy")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--variant", choices=("flow", "in_place", "both"), default="both",
                    help="the toy written by the flow, the toy verified in place (RULE_DELTA RD-20), or both")
    a = ap.parse_args()
    variants = ["flow"] if a.refresh else ["flow", "in_place"] if a.variant == "both" else [a.variant]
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
    roots = [os.path.join(t, v, "work", UNIT) for v in variants]   # the worktrees of the run, step failed or not
    try:
        for v in variants:
            run(a, os.path.join(t, v), flow, dict(env, FTEL_PYTHON=py), v == "in_place")
            imp.REPO = keep_repo
    finally:
        imp.REPO = keep_repo
        for root in roots:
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
