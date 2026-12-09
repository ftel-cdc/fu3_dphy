#!/usr/bin/env python3
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Origin          : the flow kit of the reference IP of the in-house RTL flow, copied on 2026-11-28 by
#                   Ho Khanh Linh (linhhk26@fpt.com). The logic is that of the source: lock.py proves it and
#                   LOCK.json records the source (kind copy: names and comments only; kind adapted: the
#                   recorded changes only).
#-------------------------------------------------------------------------------
"""Runs the mutants of the schema made by mutate.py on the compiled schema (work/mutation/simv).

Shared tool of verification/flow/ for every unit, copied from the kit of the reference IP of the flow (LOCK.json);
called by verification/flow/verif.mk with the values of unit.json.

+MUT=0 must pass every test first, otherwise nothing is scored. Then for each mutant the tests run in the order given
(the fast ones first) and stop at the first test that fails: that mutant is killed. A test fails when its log does not
end with "RESULT: ALL PASS", when simv exits with a non-zero status, or when it runs longer than the time limit.
A mutant that no test kills survived. Results go to <out>/results.json in the form that build_report.py reads.

Usage: run_mutation.py --simv work/mutation/simv --vec work/vectors --out work/mutation --tests tc_010,tc_005,...
       [--jobs N] [--seed 1] [--timeout 120] [--only 1,2,3]
       run_mutation.py selftest
"""
import argparse
import concurrent.futures as cf
import json
import os
import subprocess
import sys
import time


LIC_FAIL = "Failed to obtain license"
LIC_TRIES = 20


def run_test(simv, vec, tc, seed, mut, log, timeout):
    # +vcs+lic+wait queues simv for its runtime license; a start that still fails for want of a license is tried
    # again and never scored: it is not a fail of the design (adapted 2026-12-09, see LOCK.json)
    cmd = [simv, f"+TC={tc}", f"+VEC={vec}", f"+ntb_random_seed={seed}", f"+MUT={mut}", "+vcs+lic+wait", "-l", log]
    for _ in range(LIC_TRIES):
        try:
            p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
            rc, out = p.returncode, p.stdout.decode(errors="replace")
        except subprocess.TimeoutExpired:
            return False, "timeout"
        text = open(log, errors="replace").read() if os.path.isfile(log) else ""
        if LIC_FAIL not in out and LIC_FAIL not in text:
            break
        time.sleep(float(os.environ.get("RUN_MUTATION_LIC_SLEEP", "30")))
    else:
        raise SystemExit(f"run_mutation: no simulator license after {LIC_TRIES} tries ({tc}, MUT={mut}); nothing scored")
    res = [ln for ln in text.splitlines() if ln.startswith("RESULT")]
    ok = rc == 0 and bool(res) and res[-1].startswith("RESULT: ALL PASS")
    return ok, (res[-1] if res else f"no RESULT line, exit {rc}")


def selftest():
    """A fake simv that fails for want of a license first: the test is tried again and passes, never scored as
    killed; a license that never comes stops the run; a real fail (no RESULT line) is still a fail."""
    import tempfile
    os.environ["RUN_MUTATION_LIC_SLEEP"] = "0"
    fails = 0
    with tempfile.TemporaryDirectory() as d:
        state, simv, log = os.path.join(d, "n"), os.path.join(d, "simv"), os.path.join(d, "t.log")
        open(simv, "w").write(
            "#!/bin/bash\nlog=\"${@: -1}\"\nn=$(cat " + state + " 2>/dev/null || echo 0); echo $((n+1)) > " + state + "\n"
            "mode=$(cat " + state + ".mode)\n"
            "if [ \"$mode\" = lic ] && [ $n -lt 2 ] || [ \"$mode\" = never ]; then echo 'Failed to obtain license ...'; exit 255; fi\n"
            "if [ \"$mode\" = fail ]; then echo hdr > \"$log\"; exit 255; fi\n"
            "echo 'RESULT: ALL PASS (tc_x)' > \"$log\"; exit 0\n")
        os.chmod(simv, 0o755)

        def case(mode):
            open(state + ".mode", "w").write(mode)
            if os.path.exists(state):
                os.remove(state)
            try:
                return run_test(simv, d, "tc_x", 1, 7, log, 10)
            except SystemExit as e:
                return "stop", str(e)
        for mode, want, what in (("lic", True, "two license failures then a pass: a pass"),
                                 ("fail", False, "no RESULT line without a license message: a fail"),
                                 ("never", "stop", "no license ever: the run stops"),
                                 ("pass", True, "a plain pass")):
            got = case(mode)
            good = (got[0] == want) if want != "stop" else (got[0] == "stop")
            print(f"  {'ok  ' if good else 'FAIL'} {what}: {got}")
            fails += not good
    print("SELFTEST: " + ("PASS" if not fails else "FAIL"))
    raise SystemExit(1 if fails else 0)


def run_mutant(a, m, tests):
    logdir = os.path.join(a.out, "logs")
    log = os.path.join(logdir, f"m{m['id']:04d}.log")
    for tc in tests:
        ok, why = run_test(a.simv, a.vec, tc, a.seed, m["id"], log, a.timeout)
        if not ok:
            return dict(m, status="killed", killed_by=tc, detail=why)
    os.remove(log) if os.path.isfile(log) else None
    return dict(m, status="survived", killed_by=None, detail="every test passed")


def main():
    if sys.argv[1:2] == ["selftest"]:
        selftest()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--simv", required=True)
    ap.add_argument("--vec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tests", required=True)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 4))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    tests = a.tests.split(",")
    os.makedirs(os.path.join(a.out, "logs"), exist_ok=True)
    muts = json.load(open(os.path.join(a.out, "mutants.json")))["mutants"]
    if a.only:
        keep = {int(x) for x in a.only.split(",")}
        muts = [m for m in muts if m["id"] in keep]
    t0 = time.time()
    base = []
    for tc in tests:
        ok, why = run_test(a.simv, a.vec, tc, a.seed, 0, os.path.join(a.out, "logs", f"m0000_{tc}.log"), a.timeout)
        base.append((tc, ok, why))
        print(f"MUT=0 {tc} {'PASS' if ok else 'FAIL'} {why}", flush=True)
    if not all(ok for _, ok, _ in base):
        print("RESULT: the original design (MUT=0) fails a test; no mutant scored")
        raise SystemExit(1)
    res = []
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        futs = {ex.submit(run_mutant, a, m, tests): m["id"] for m in muts}
        for n, f in enumerate(cf.as_completed(futs), 1):
            r = f.result()
            res.append(r)
            if n % 25 == 0 or n == len(muts):
                k = sum(x["status"] == "killed" for x in res)
                print(f"{n}/{len(muts)} done, {k} killed, {time.time() - t0:.0f} s", flush=True)
    res.sort(key=lambda x: x["id"])
    k = sum(x["status"] == "killed" for x in res)
    out = {"tool": "text mutant schema (mutate.py) run on VCS (run_mutation.py)", "seed": a.seed, "tests": tests,
           "baseline": [{"tc": t, "pass": ok} for t, ok, _ in base], "total": len(res), "killed": k,
           "survived": len(res) - k, "score": round(k / len(res), 4) if res else None,
           "seconds": round(time.time() - t0), "mutants": res}
    json.dump(out, open(os.path.join(a.out, "results_partial.json" if a.only else "results.json"), "w"), indent=1)
    print(f"RESULT: {k}/{len(res)} mutants killed ({out['score']}), {len(res) - k} survived, {out['seconds']} s")


if __name__ == "__main__":
    main()
