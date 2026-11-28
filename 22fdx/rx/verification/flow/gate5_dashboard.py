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
"""Gate 5 dashboard of one unit from schemas/rtm.json and schemas/verification_report.json -> work/gate5_dashboard.md.

Shared tool of verification/flow/ for every unit, copied from the kit of the reference IP of the flow (LOCK.json). One
row per requirement: tests and their results, properties with hits and failures, mutation evidence, inspection,
eligibility. When the design root holds work/gate5_evidence.md (one ### item per anomaly met in Phase 5: what
happened, why it matters, the command that reproduces it, its result and control, the conclusion), its text becomes
the section "Evidence of this unit" and the summary gives its sha256, so that the signature covers it. Sign-off is the
HW owner's: this script never writes signed_off or gate_5_approved.

Usage: gate5_dashboard.py --unit unit.json [--root DESIGN_ROOT]   (the root defaults to $FTEL_RTL_ROOT)
"""
import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unit as unit_json   # noqa: E402  (verification/flow/unit.py)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--unit", required=True)
    ap.add_argument("--root", default=os.environ.get("FTEL_RTL_ROOT"))
    a = ap.parse_args()
    if not a.root:
        ap.error("give --root or set FTEL_RTL_ROOT")
    ROOT = os.path.abspath(a.root)
    u = unit_json.load(a.unit)
    rtm = json.load(open(f"{ROOT}/schemas/rtm.json"))
    rep = json.load(open(f"{ROOT}/schemas/verification_report.json"))
    ins = json.load(open(f"{ROOT}/work/inspection.json"))
    hits = rep["sva_hits"]
    ms = rep["mutation_summary"]
    cc = rep["code_coverage"]
    seeds = [str(s) for s in u["coverage"]["seeds"]]
    reqs_ins = [k for k in ins if k.startswith("REQ")]
    pc = ins.get("_positive_control", [])
    signed = rtm["metadata"]["gate_5_approved"]
    L = [f"# Gate 5 dashboard: {u['title']} (Block No. {u['blocks']})", "",
         f"Contract revision {rep['metadata']['verification_contract_revision']}, specification "
         f"{rep['metadata']['spec_revision']}, DUT sha256 {(rep['metadata']['dut_sha256'] or '')[:16]}.", "",
         "## Summary", "",
         "| Evidence | Result |", "|---|---|",
         f"| Tests | {rep['sim_summary']['pass']}/{rep['sim_summary']['total_tc']} pass in the last logs of work/sim "
         f"(make coverage runs the regression at seeds {', '.join(seeds)}), "
         f"{rep['sim_summary']['sva_violations']} assertion failures |",
         f"| Properties | {len(hits)} properties and assumptions, "
         f"{len([p for p, h in hits.items() if not h]) or 'none'} without a trigger |",
         f"| Mutation | {ms['injected']} injected, {ms['total_killed']} killed, {ms['equivalent']} equivalent, "
         f"{ms['survived_test_gap']} test gaps; score {ms['global_score']} (raw {ms['raw_score']}); requirements below "
         f"{ms['threshold']}: {ms['below_threshold']} |",
         f"| Code coverage | {cc.get('note', '').split('. Per instance')[0]}; status {cc['status']}, no target set |",
         f"| Inspection | {sum(1 for k in reqs_ins if ins[k]['pass'])}/{len(reqs_ins)} requirements pass; flip-flops "
         f"{ins['_design_facts']['flip_flops_total']}; positive control {sum(x['caught'] for x in pc)}/{len(pc)} "
         "planted defects caught |",
         f"| Eligible for sign-off | {sum(r['eligible_for_signoff'] for r in rtm['requirements'])}/{len(rtm['requirements'])} |",
         f"| Signed off | {sum(r['signed_off'] for r in rtm['requirements'])} "
         + (f"(signed by the HW owner on {rtm['metadata']['gate_5_at']}) |" if signed else "(the HW owner signs) |"),
         "| Not verified | " + "; ".join(sorted({n for k in reqs_ins for n in ins[k]["not_verified"]} | {"synthesis N/A"}))
         + " |", "",
         "## Requirements", "",
         "| REQ | Category | Tests | Properties (hits, fails) | Mutation killed/total (equivalent) | Inspection | Eligible |",
         "|---|---|---|---|---|---|---|"]
    for r in rtm["requirements"]:
        tcs = ", ".join(f"{t} {s}" for t, s in r["sim_tc_results"].items()) or "none"
        props = ", ".join(f"{p} ({hits.get(p, {}).get('hits', 0) if isinstance(hits.get(p), dict) else hits.get(p, 0)}, 0)"
                          for p in r["sva_assertions"]) or "none"
        md = r.get("mutation_detail")
        mut = f"{md['killed']}/{md['total']} ({md.get('equivalent', 0)})" if md else "N/A"
        iv = ins.get(r["req_id"])
        insp = (("PASS" if iv["pass"] else "FAIL")
                + (" (not verified: " + "; ".join(iv["not_verified"]) + ")" if iv["not_verified"] else "")) if iv else ""
        L.append(f"| {r['req_id']} | {r['category']} | {tcs} | {props} | {mut} | {insp} | "
                 f"{'yes' if r['eligible_for_signoff'] else 'no'} |")
    ev_path = f"{ROOT}/work/gate5_evidence.md"      # evidence of the unit (anomalies of Phase 5), when it has one
    if os.path.isfile(ev_path):
        ev = open(ev_path, encoding="utf-8").read()
        sha = hashlib.sha256(ev.encode("utf-8")).hexdigest()
        n = len(re.findall(r"^### ", ev, re.M))
        at = L.index("## Requirements")
        L[at - 1:at - 1] = [f"| Evidence of the unit | {n} items, section below (work/gate5_evidence.md, sha256 "
                            f"{sha[:16]}) |"]
        at = L.index("## Requirements")
        L[at:at] = ["## Evidence of this unit", "", ev.rstrip("\n"), ""]
    L += ["", "## Reproduce", "", "```", f"python3 $DPHY_RX_ROOT/verification/flow/make_root.py {u['unit']}",
          "source $FTEL_RTL_ROOT/work/flow_env.sh",
          "bash -lc 'make dut-compile regression mutation-schema mutation JOBS=8 coverage inspection report dashboard'",
          "```", ""]
    open(f"{ROOT}/work/gate5_dashboard.md", "w", encoding="utf-8").write("\n".join(L))
    print(f"wrote work/gate5_dashboard.md ({len(rtm['requirements'])} requirements)")


if __name__ == "__main__":
    main()
