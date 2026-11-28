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
"""Results of a design root against the record of the import of its unit in verification/flow/import.json.

A unit rebuilt from this repository (verification/flow/make_root.py, then Phase 5 with the shared tools) must give the
results recorded when it was imported. The record of the root is computed by record_gates() of
verification/flow/flow_import.py, the function that wrote verification/flow/import.json, so both sides are read the same way: the
specification, the gates and the results (tests, assertion failures, mutants killed, coverage baseline,
requirements eligible and signed off). The equivalent mutants are printed too (not in the record).

Usage: compare_import.py <unit> [--root DESIGN_ROOT]   (the root defaults to $FTEL_RTL_ROOT)
Exit status: 0 = every value equal, 1 = a value differs, 2 = an input is missing.
"""
import argparse
import importlib.util
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def flatten(d, pre=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(flatten(v, f"{pre}{k}."))
        else:
            out[f"{pre}{k}"] = v
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("unit")
    ap.add_argument("--root", default=os.environ.get("FTEL_RTL_ROOT"))
    a = ap.parse_args()
    if not a.root:
        ap.error("give --root or set FTEL_RTL_ROOT")
    rec = json.load(open(os.path.join(REPO, "verification", "flow", "import.json"))).get(a.unit)
    if not rec or rec.get("stage") != "imported":
        print(f"FAIL verification/flow/import.json has no imported record of {a.unit}")
        sys.exit(2)
    spec = importlib.util.spec_from_file_location("flow_import", os.path.join(REPO, "verification", "flow", "flow_import.py"))
    imp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(imp)
    root = imp.record_gates(os.path.abspath(a.root))
    want = flatten({k: rec[k] for k in ("spec", "gates", "results")})
    got = flatten(root)
    bad = 0
    for k in want:
        same = want[k] == got.get(k)
        bad += not same
        print(f"{'same     ' if same else 'DIFFERENT'} {k}: repository {want[k]!r}"
              + ("" if same else f", design root {got.get(k)!r}"))
    rep = json.load(open(os.path.join(a.root, "schemas", "verification_report.json")))
    ms = rep["mutation_summary"]
    print(f"mutants of the design root: {ms['injected']} injected, {ms['total_killed']} killed, {ms['equivalent']} "
          f"equivalent, {ms['survived_test_gap']} test gaps")
    print(f"{'PASS' if not bad else 'FAIL'} {a.unit}: {len(want) - bad}/{len(want)} values of verification/flow/import.json equal")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
