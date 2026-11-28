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
"""Summary of the code coverage of the DUT from the text report of urg -> work/sim/cov_summary.json.

Shared tool of verification/flow/ for every unit, copied from the kit of the reference IP of the flow (LOCK.json). The
values of the unit come from unit.json, key "coverage": the metric recorded (the lowest one, for example toggle), the
instance of the per-instance lines, the scope, the exclusions and what was done since the first baseline. The flow
takes a baseline first; a target is set only by /code_coverage. The toggle bits of the exclusions are constant by the
standard: they are reported as exclusions with their reason, never removed from the numbers.

Usage: cov_summary.py --unit unit.json --report work/sim/cov_report --out work/sim/cov_summary.json
       [--baseline PCT] [--version-log work/sim/compile.log]
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unit as unit_json   # noqa: E402  (verification/flow/unit.py)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--unit", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--baseline", type=float, default=None, help="default: coverage.baseline_pct of unit.json")
    ap.add_argument("--version-log", default=None, help="log of the compile with coverage, for the VCS version")
    a = ap.parse_args()
    u = unit_json.load(a.unit)
    c = u["coverage"]
    baseline = a.baseline if a.baseline is not None else c["baseline_pct"]
    dash = open(f"{a.report}/dashboard.txt").read()
    hier = open(f"{a.report}/hierarchy.txt").read()
    mod = open(f"{a.report}/modinfo.txt").read()
    # urg prints "--" for a metric the design does not have (no FSM in the unit): kept as None
    num = r"([\d.]+|--)"
    m = re.search(rf"Total Coverage Summary\s*\nSCORE\s+LINE\s+COND\s+TOGGLE\s+FSM\s+BRANCH\s*\n\s*{num}\s+{num}\s+"
                  rf"{num}\s+{num}\s+{num}\s+{num}", dash)
    if not m:
        print(f"FAIL {a.report}/dashboard.txt: no total line with SCORE LINE COND TOGGLE FSM BRANCH")
        sys.exit(1)
    score, line, cond, tog, fsm, br = (None if x == "--" else float(x) for x in m.groups())
    metric = {"line": line, "condition": cond, "toggle": tog, "fsm": fsm, "branch": br}[c["metric"]]
    if metric is None:
        print(f"FAIL {a.report}/dashboard.txt: the metric of unit.json ({c['metric']}) is not in the design ('--')")
        sys.exit(1)
    ntests = int(re.search(r"Number of tests: (\d+)", dash).group(1))
    cov = tot = 0
    for blk in re.split(r"(?=Toggle Coverage for Module : )", mod)[1:]:
        t = re.search(r"Total Bits 0->1\s+(\d+)\s+(\d+)", blk)
        v = re.search(r"Total Bits 1->0\s+(\d+)\s+(\d+)", blk)
        if t and v:
            tot += int(t.group(1)) + int(v.group(1))
            cov += int(t.group(2)) + int(v.group(2))
    per_inst = [ln.strip() for ln in hier.splitlines() if c["instance"] in ln]
    seeds = ",".join(str(s) for s in c["seeds"])
    out = {
        "status": "baseline_only", "metric": c["metric"],
        "baseline_pct": baseline if baseline is not None else metric, "final_pct": metric, "target_pct": None,
        "covered_points": cov, "coverable_points": tot,
        "scope": f"{u['tb_top']}.{u['dut_instance']} ({c['scope']}); "
                 f"merged over {ntests} runs ({len(u['tests'])} tests x seeds {seeds})",
        "exclusions": [f"{k}: {v} (reported, not removed from the numbers)" for k, v in c["exclusions"].items()],
        "simulator": "VCS", "simulator_version": unit_json.vcs_version(a.version_log), "iterations": 1,
        "added_test_ids": [], "added_test_files": [],
        "make_targets": ["make coverage"],
        "raw_database": "work/sim/cov.vdb", "report_file": f"{a.report}/dashboard.txt",
        "log_files": ["work/sim/urg.log", "work/sim/compile.log"],
        "note": (f"Every metric, merged: score {score}, line {line}, condition {cond}, toggle {tog}, FSM {fsm}, branch {br} "
                 f"(percent). Per instance: {' | '.join(per_inst)}. {c['history']}"),
    }
    json.dump(out, open(a.out, "w"), indent=2)
    print(f"coverage: line {line} cond {cond} toggle {tog} fsm {fsm} branch {br}; toggle points {cov}/{tot}")


if __name__ == "__main__":
    main()
