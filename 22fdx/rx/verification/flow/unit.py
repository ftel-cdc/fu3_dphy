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
"""One unit of the RTL flow for the shared tools of this folder: verification/<unit>/flow/unit.json.

The shared scripts of Phase 4 and 5 (verif.mk, cov_summary.py, inspect_rtl.py, build_report.py, gate5_dashboard.py)
read the values that differ between units from this file instead of carrying them in a copy per unit. The keys:

  unit, title, blocks          name of the unit (verification/<unit>/), its title and its block numbers, for the records
  rtl_top, rtl_modules         top module and every module of src/rtl/ (file name = module name)
  hierarchy                    {parent module: [child modules]}: the instances, named u_<module without "m_">
  clock, reset                 the one clock port and the one reset port (active low)
  tb_top, dut_instance         top module of the bench and the instance of the DUT in it (scope of the coverage)
  sva_files                    checker files, paths from the design root
  contract_tops                tops of the compile of the checker against the contract shell (make sva-compile)
  vectors                      true when src/tb/gen_vectors.py makes the expected values from the model
  tests                        tests of the regression, the names of src/tb/tests/<tc>.svh
  mutation                     test_order (fast first), timeout_s, max_per_site, threshold (score per requirement),
                               skip_files (optional: given files copied without mutant)
  coverage                     seeds, baseline_pct, metric, instance (filter of the per-instance lines), scope,
                               exclusions {bits: reason}, history (what was done since the first baseline)
  inspection                   checks {REQ: [check names of inspect_rtl.py]}, parameters of the checks, not_verified
                               {REQ: [parts no tool checks]}, unit_script (path, reqs) for the checks of the unit alone
  report                       delegation (note of the gates), gate_3a_at, gate_3b_at, last_updated

Usage:
  unit.py <unit.json>            check the file, print a summary
  unit.py <unit.json> --make     print the make variables of verif.mk (written to work/unit.mk by verif.mk)
Exit status: 0 = the file is complete, 2 = a key is missing or has the wrong type.
"""
import json
import os
import re
import sys

KEYS = {"unit": str, "title": str, "blocks": str, "rtl_top": str, "rtl_modules": list, "hierarchy": dict,
        "clock": str, "reset": str, "tb_top": str, "dut_instance": str, "sva_files": list, "contract_tops": list,
        "vectors": bool, "tests": list, "mutation": dict, "coverage": dict, "inspection": dict, "report": dict}
SUB = {"mutation": {"test_order": list, "timeout_s": int, "max_per_site": int, "threshold": float},
       "coverage": {"seeds": list, "baseline_pct": (float, type(None)), "metric": str, "instance": str,
                    "scope": str, "exclusions": dict, "history": str},
       "inspection": {"checks": dict, "not_verified": dict},
       "report": {"delegation": str, "gate_3a_at": str, "gate_3b_at": str, "last_updated": str}}


def load(path):
    """unit.json as a dict; exits with 2 and the list of problems when a key is missing or has the wrong type."""
    try:
        u = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL {path}: {exc}")
        sys.exit(2)
    bad = [f"{k} ({t.__name__})" for k, t in KEYS.items() if not isinstance(u.get(k), t)]
    for k, sub in SUB.items():
        bad += [f"{k}.{s} ({t.__name__ if isinstance(t, type) else t[0].__name__})" for s, t in sub.items()
                if isinstance(u.get(k), dict) and not isinstance(u[k].get(s), t)]
    if isinstance(u.get("rtl_modules"), list) and u.get("rtl_top") not in u["rtl_modules"]:
        bad.append("rtl_top not in rtl_modules")
    if isinstance(u.get("mutation"), dict) and isinstance(u.get("tests"), list):
        if sorted(u["mutation"].get("test_order") or []) != sorted(u["tests"]):
            bad.append("mutation.test_order is not a permutation of tests")
    if bad:
        print(f"FAIL {path}: missing or wrong keys: {', '.join(bad)}")
        sys.exit(2)
    return u


def vcs_version(log):
    """Version of VCS from the head of a compile log, for example X-2025.06_Full64."""
    if log and os.path.isfile(log):
        head = open(log, errors="replace").read(20000)
        m = (re.search(r"Compiler version\s*=?\s*(?:VCS\s+)?(\S+)", head)
             or re.search(r"\bVersion\s+(\S+_Full64)\b", head))
        if m:
            return m.group(1)
    return "unknown"


def make_vars(u):
    m, c = u["mutation"], u["coverage"]
    return {"UNIT": u["unit"], "RTL_TOP_UNIT": u["rtl_top"], "TB_TOP": u["tb_top"],
            "CONTRACT_TOPS": " ".join(f"-top {t}" for t in u["contract_tops"]),
            "TCS": " ".join(u["tests"]), "MUT_TCS": ",".join(m["test_order"]), "MUT_TIMEOUT": str(m["timeout_s"]),
            "MUT_MAX": str(m["max_per_site"]), "COV_SEEDS": " ".join(str(s) for s in c["seeds"]),
            "HAS_VECTORS": "1" if u["vectors"] else "", "MUT_SKIP": ",".join(m.get("skip_files", []))}


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    u = load(sys.argv[1])
    if "--make" in sys.argv[2:]:
        print("# Made by verification/flow/unit.py from unit.json; never edit")
        for k, v in make_vars(u).items():
            print(f"{k} := {v}")
    else:
        print(f"PASS {sys.argv[1]}: unit {u['unit']}, {len(u['rtl_modules'])} modules, {len(u['tests'])} tests, "
              f"{len(u['inspection']['checks'])} requirements checked by inspection")


if __name__ == "__main__":
    main()
