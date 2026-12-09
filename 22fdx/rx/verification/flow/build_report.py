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
"""Phase 5 records of one unit: schemas/rtm.json and schemas/verification_report.json.

Shared tool of verification/flow/ for every unit, copied from the kit of the reference IP of the flow (LOCK.json); the
values of the unit (checker files, threshold of the mutation score, the note and the dates of the gates) come from
unit.json.

Inputs: the approved contract and test plan, the logs of the regression (work/sim/<tc>.log), the mutation results
(work/mutation/results.json, when present) with the equivalent mutants (src/verification/mutation_equivalent.json),
the coverage summary (work/sim/cov_summary.json, when present) and the inspection (work/inspection.json, when
present). Sign-off fields are set only from work/gate5_signoff.json, the record of the explicit words of the HW
owner; without that file signed_off and gate_5_approved stay false.

The signature (RULE_DELTA RD-21, 2026-12-08) has "format": 2, the list of the requirements it covers and the sha256
of what the HW owner was shown: work/gate5_evidence.md, work/decisions.md, the structured specification, the
contract (each made portable as the import writes it, so that a design root restored elsewhere gives the same sha256)
and the RTL of src/rtl/. Only the listed requirements are signed, and none when a sha256 no longer matches. A
signature without format is read only for the units signed before RD-21 (LEGACY).

Usage: build_report.py --unit unit.json [--root DESIGN_ROOT]   (the root defaults to $FTEL_RTL_ROOT)
       build_report.py --unit unit.json --digest               the sha256 values that a signature of format 2 records
       build_report.py selftest                                planted cases of the signature rules
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unit as unit_json   # noqa: E402  (verification/flow/unit.py)
from flow_import import portable   # noqa: E402  (the rewrite of the import, for the sha256 of a signature)

# units signed before RD-21 (2026-12-08): their signature has no format and no sha256
LEGACY = {"cfg_status", "cl_ctrl"}
DIGEST = (("evidence", "work/gate5_evidence.md"), ("decisions", "work/decisions.md"),
          ("structured_spec", "schemas/structured_spec.json"), ("contract", "schemas/verification_contract.json"))


def jload(path, default=None):
    return json.load(open(path)) if os.path.isfile(path) else default


def digest(root):
    """The sha256 values that a signature of format 2 records: the files of DIGEST made portable (None when absent)
    and the RTL of src/rtl/ as the report hashes it."""
    root = os.path.abspath(root)
    d = {}
    for key, rel in DIGEST:
        p = os.path.join(root, rel)
        d[key] = (hashlib.sha256(portable(open(p, encoding="utf-8").read(), rel, root).encode("utf-8")).hexdigest()
                  if os.path.isfile(p) else None)
    rtl = sorted(glob.glob(f"{root}/src/rtl/*.sv"))
    d["dut"] = hashlib.sha256(b"".join(open(p, "rb").read() for p in rtl)).hexdigest() if rtl else None
    return d


def signature_scope(sign, unit, req_ids, dig):
    """(the requirements that the signature covers, a sentence that says why)."""
    if not sign:
        return set(), "no work/gate5_signoff.json, nothing signed"
    excluded = set(sign.get("excluded", []))
    if sign.get("format") == 2:
        listed, shas = sign.get("requirements"), sign.get("sha256")
        if not isinstance(listed, list) or not isinstance(shas, dict):
            return set(), "a signature of format 2 without its list of requirements or its sha256, nothing signed"
        stale = sorted(k for k in dig if shas.get(k) != dig[k])
        if stale:
            return set(), (f"the signature is stale, changed since it was given: {', '.join(stale)}; nothing signed, "
                           "ask the HW owner to sign again")
        scope = set(listed) - excluded
        unknown = sorted(set(listed) - set(req_ids))
        return scope, (f"format 2, {len(scope)} requirements listed, the sha256 of {', '.join(sorted(dig))} match"
                       + (f"; listed but not in the unit: {', '.join(unknown)}" if unknown else ""))
    if unit in LEGACY:
        if isinstance(sign.get("requirements"), list):
            return set(sign["requirements"]) - excluded, "no format (signed before RD-21), its list of requirements"
        return set(req_ids) - excluded, "no format and no list (signed before RD-21), every requirement of the unit"
    return set(), "a signature without format 2 (RD-21), nothing signed; ask the HW owner to sign again"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--unit", required=True)
    ap.add_argument("--root", default=os.environ.get("FTEL_RTL_ROOT"))
    ap.add_argument("--digest", action="store_true", help="print the sha256 values of a signature of format 2")
    a = ap.parse_args()
    if not a.root:
        ap.error("give --root or set FTEL_RTL_ROOT")
    ROOT = os.path.abspath(a.root)
    if a.digest:
        print(json.dumps(digest(ROOT), indent=2))
        return
    import jsonschema
    u = unit_json.load(a.unit)
    rep_u = u["report"]
    thr = u["mutation"]["threshold"]
    SCH = f"{ROOT}/.claude/skills/rtl-flow-maintainer/schemas"
    DELEG = rep_u["delegation"]

    ss = json.load(open(f"{ROOT}/schemas/structured_spec.json"))
    ct = json.load(open(f"{ROOT}/schemas/verification_contract.json"))
    tp = json.load(open(f"{ROOT}/schemas/selected_testplan.json"))
    tc_file = {t["tc_id"]: os.path.basename(t["file"]).replace(".svh", "") for t in tp["tests"]}
    sign = jload(f"{ROOT}/work/gate5_signoff.json")
    scope, why = signature_scope(sign, u["unit"], [r["req_id"] for r in ss["requirements"]], digest(ROOT))

    # ---- regression logs ----
    tc_res, tc_rows, sva_fail_by_prop, sva_hits_by_prop, covbins = {}, [], {}, {}, set()
    for tc, f in tc_file.items():
        log = f"{ROOT}/work/sim/{f}.log"
        if not os.path.isfile(log):
            tc_res[tc] = "skipped"
            tc_rows.append({"tc_id": tc, "name": f, "status": "skipped", "cycles": None, "sva_violations": 0,
                            "log_file": os.path.relpath(log, ROOT)})
            continue
        text = open(log, errors="replace").read()
        ok = re.search(r"^RESULT: ALL PASS", text, re.M) and re.search(r"^exit status of simv: 0", text, re.M)
        timeout = "watchdog" in text
        nviol = 0
        for m in re.finditer(r"^SVA  (\S+) .*? hits (\d+) fails (\d+)", text, re.M):
            prop, hits, fails = m.group(1), int(m.group(2)), int(m.group(3))
            sva_fail_by_prop[prop] = sva_fail_by_prop.get(prop, 0) + fails
            sva_hits_by_prop[prop] = sva_hits_by_prop.get(prop, 0) + hits
            nviol += fails
        covbins.update(re.findall(r"^COVBIN (.+)$", text, re.M))
        status = "pass" if ok else ("timeout" if timeout else "fail")
        tc_res[tc] = status
        tc_rows.append({"tc_id": tc, "name": f, "status": status, "cycles": None, "sva_violations": nviol,
                        "log_file": os.path.relpath(log, ROOT)})

    # ---- mutation ----
    mut = jload(f"{ROOT}/work/mutation/results.json")
    eq = jload(f"{ROOT}/src/verification/mutation_equivalent.json", {"mutants": []})
    eq_keys = {(e["file"], e["line"], e["mutated"]): e["class"] for e in eq["mutants"]}
    mut_by_req = {}
    if mut:
        for mu in mut["mutants"]:            # a survivor listed as equivalent (VER-11) leaves the denominator
            if mu["status"] == "survived" and (mu["file"], mu["line"], mu["mutated"]) in eq_keys:
                mu["status"] = "equivalent"
                mu["equivalent_class"] = eq_keys[(mu["file"], mu["line"], mu["mutated"])]
        for mu in mut["mutants"]:
            for r in mu["req_ids"]:
                d = mut_by_req.setdefault(r, {"total": 0, "killed": 0, "survived": 0, "equivalent": 0, "compile_error": 0})
                if mu["status"] in ("compile_error", "equivalent"):
                    d[mu["status"]] += 1
                else:
                    d["total"] += 1
                    d["killed" if mu["status"] == "killed" else "survived"] += 1

    inspect = jload(f"{ROOT}/work/inspection.json", {})

    rows = []
    for r, c in zip(ss["requirements"], ct["requirements"]):
        rid = r["req_id"]
        tcs = c["test_ids"]
        props = c["property_ids"]
        res = {t: tc_res.get(t, "skipped") for t in tcs}
        viol = sum(sva_fail_by_prop.get(p, 0) for p in props)
        sim_ok = bool(tcs) and all(v == "pass" for v in res.values()) and viol == 0
        md = mut_by_req.get(rid)
        score = round(md["killed"] / md["total"], 4) if md and md["total"] else "N/A"
        ins = inspect.get(rid)
        if not tcs and ins:                  # requirements checked by inspection (contract disposition)
            sim_ok = ins["pass"]
        # an inspection that fails keeps the requirement from sign-off, also when tests cover it
        eligible = (bool(r["source_section"]) and c["status"] == "reviewed" and (bool(props) or bool(tcs) or bool(ins))
                    and sim_ok and (not ins or ins["pass"]) and (score == "N/A" or score >= thr))
        row = {"req_id": rid, "text": r["text"], "category": r["category"], "feature_id": r["feature_id"],
               "spec_traced": True, "standard_traced": True, "oracle_reviewed": c["status"] == "reviewed",
               "source_refs": c["sources"], "sva_traced": bool(props), "sva_assertions": props,
               "sva_files": list(u["sva_files"]) if props else [], "tc_traced": bool(tcs), "tc_ids": tcs,
               "sim_pass": sim_ok, "sim_tc_results": res, "sva_violation_count": viol, "mutation_score": score,
               "signed_off": False, "sign_off_note": None, "sign_off_at": None, "eligible_for_signoff": eligible}
        if sign and eligible and rid in scope:
            row.update(signed_off=True, sign_off_at=sign["at"],
                       sign_off_note=f"Signed by the {sign['signed_by']}: \"{sign['words']}\" (work/gate5_signoff.json)")
        if md:
            row["mutation_detail"] = md
        if ins:
            row["implementation_audit"] = ins
        if c.get("disposition"):
            row.setdefault("implementation_audit", {})["contract_disposition"] = c["disposition"]
        rows.append(row)

    gap = {"req_ids_no_spec": [], "req_ids_no_standard": [],
           "req_ids_no_oracle": [x["req_id"] for x in rows if not x["oracle_reviewed"]],
           "req_ids_no_sva": [x["req_id"] for x in rows if not x["sva_traced"]],
           "req_ids_no_tc": [x["req_id"] for x in rows if not x["tc_traced"]],
           "req_ids_sim_fail": [x["req_id"] for x in rows if not x["sim_pass"]],
           "req_ids_low_mut": [x["req_id"] for x in rows if isinstance(x["mutation_score"], float) and x["mutation_score"] < thr],
           "req_ids_unsigned": [x["req_id"] for x in rows if not x["signed_off"]]}
    n_signed = sum(x["signed_off"] for x in rows)
    gate5 = bool(sign) and n_signed == len(rows)
    note5 = (DELEG + f" Gate 5 signed by the {sign['signed_by']} on {sign['at']}; Phase 6 {sign['phase_6']}.") if gate5 else DELEG
    rtm = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "spec_revision": ss["metadata"]["spec_revision"],
                        "gate_3a_approved": True, "gate_3a_at": rep_u["gate_3a_at"],
                        "gate_3b_approved": True, "gate_3b_at": rep_u["gate_3b_at"],
                        "gate_5_approved": gate5, "gate_5_at": sign["at"] if gate5 else None,
                        "last_updated": rep_u["last_updated"], "note": note5},
           "requirements": rows, "gap_report": gap}
    jsonschema.validate(rtm, json.load(open(f"{SCH}/rtm_schema.json")))
    json.dump(rtm, open(f"{ROOT}/schemas/rtm.json", "w"), indent=2, ensure_ascii=False)

    cov = jload(f"{ROOT}/work/sim/cov_summary.json")
    per_req = []
    for x in rows:
        s = x["mutation_score"]
        per_req.append({"req_id": x["req_id"], "total": x.get("mutation_detail", {}).get("total", 0),
                        "killed": x.get("mutation_detail", {}).get("killed", 0), "score": s,
                        "pass": s == "N/A" or s >= thr})
    allm = mut["mutants"] if mut else []
    valid = [m for m in allm if m["status"] not in ("compile_error", "equivalent")]
    killed = sum(m["status"] == "killed" for m in valid)
    rtl = sorted(glob.glob(f"{ROOT}/src/rtl/*.sv"))
    rep = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "spec_revision": ss["metadata"]["spec_revision"],
                        "verification_contract_revision": ct["metadata"]["contract_revision"],
                        "golden_baseline_hashes": {g["document"][:60]: g["sha256"] for g in ct["golden_sources"] if g["sha256"]},
                        "dut_sha256": hashlib.sha256(b"".join(open(p, "rb").read() for p in rtl)).hexdigest() if rtl else None,
                        "phase": 5, "gate_5_approved": gate5, "approved_at": sign["at"] if gate5 else None},
           "tool_versions": {"vcs": unit_json.vcs_version(f"{ROOT}/work/sim/compile.log"), "yosys": "not installed",
                             "pdk": "none (synthesis not run)", "riscv_gcc": "not used"},
           "sim_summary": {"total_tc": len(tc_rows), "pass": sum(t["status"] == "pass" for t in tc_rows),
                           "fail": sum(t["status"] == "fail" for t in tc_rows),
                           "timeout": sum(t["status"] == "timeout" for t in tc_rows),
                           "sva_violations": sum(sva_fail_by_prop.values()), "tc_results": tc_rows},
           "code_coverage": cov or {"status": "not_requested"},
           "mutation_summary": {"threshold": thr, "total_req_ids": len(rows),
                                "above_threshold": sum(1 for p in per_req if p["score"] != "N/A" and p["pass"]),
                                "below_threshold": sum(1 for p in per_req if not p["pass"]),
                                "na": sum(1 for p in per_req if p["score"] == "N/A"),
                                "total_mutations": len(valid), "total_killed": killed,
                                "global_score": round(killed / len(valid), 4) if valid else 0.0,
                                "per_req_id": per_req,
                                "injected": len(allm), "equivalent": sum(m["status"] == "equivalent" for m in allm),
                                "survived_test_gap": sum(m["status"] == "survived" for m in valid),
                                "raw_score": round(sum(m["status"] == "killed" for m in allm) / len(allm), 4) if allm else None,
                                "tool": (mut or {}).get("tool"),
                                "equivalence_file": "src/verification/mutation_equivalent.json"},
           "rtm_summary": {"total_req_ids": len(rows), "signed_off": n_signed, "pending": len(rows) - n_signed, "locked": 0,
                           "sign_off_pct": round(100.0 * n_signed / len(rows), 1),
                           "gap_report": {"no_spec": [], "no_standard": [], "no_oracle": gap["req_ids_no_oracle"],
                                          "no_sva": gap["req_ids_no_sva"], "no_tc": gap["req_ids_no_tc"],
                                          "sim_fail": gap["req_ids_sim_fail"], "low_mut": gap["req_ids_low_mut"]}},
           "synth_sign_off": {"status": "not_run", "cell_count": None, "area_um2": None, "pdk": "none", "corner": "none"},
           "sva_hits": sva_hits_by_prop, "functional_coverage_bins": sorted(covbins)}
    jsonschema.validate(rep, json.load(open(f"{SCH}/verification_report_schema.json")))
    json.dump(rep, open(f"{ROOT}/schemas/verification_report.json", "w"), indent=2, ensure_ascii=False)
    ms = rep["mutation_summary"]
    print(f"tests: {rep['sim_summary']['pass']}/{rep['sim_summary']['total_tc']} pass, "
          f"SVA violations {rep['sim_summary']['sva_violations']}")
    print(f"requirements eligible for sign-off: {sum(x['eligible_for_signoff'] for x in rows)}/{len(rows)}; "
          f"signed off {n_signed}; sim gaps {gap['req_ids_sim_fail']}; low mutation {gap['req_ids_low_mut']}")
    if mut:
        print(f"mutation: {ms['total_killed']}/{ms['total_mutations']} killed, {ms['equivalent']} equivalent, "
              f"{ms['survived_test_gap']} test gaps, global {ms['global_score']} (raw {ms['raw_score']})")
    print(f"gate 5 signature: {why}")
    print("properties never triggered:", sorted(p for p, h in sva_hits_by_prop.items() if h == 0))
    print("functional coverage bins hit:", len(covbins))


def selftest():
    """Planted cases of the signature rules on a scratch design root."""
    import shutil
    import tempfile
    ok = True

    def expect(what, cond):
        nonlocal ok
        print(f"  {'ok  ' if cond else 'FAIL'} {what}")
        ok &= bool(cond)

    with tempfile.TemporaryDirectory() as t:
        root = os.path.join(t, "root_a")
        for rel, text in (("work/gate5_evidence.md", f"### E1. run in {root}/work/sim\n"),
                          ("schemas/structured_spec.json", '{"requirements": []}\n'),
                          ("schemas/verification_contract.json", '{"requirements": []}\n'),
                          ("src/rtl/m_a.sv", "module m_a; endmodule\n")):
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            open(os.path.join(root, rel), "w").write(text)
        reqs = ["REQ-1", "REQ-2", "REQ-3"]
        d0 = digest(root)
        sign = {"format": 2, "requirements": ["REQ-1", "REQ-2"], "sha256": dict(d0), "excluded": []}
        s, _ = signature_scope(sign, "new_unit", reqs, d0)
        expect("format 2: only the listed requirements are signed", s == {"REQ-1", "REQ-2"})
        s, _ = signature_scope(dict(sign, excluded=["REQ-2"]), "new_unit", reqs, d0)
        expect("format 2: an excluded requirement is not signed", s == {"REQ-1"})
        s, w = signature_scope(dict(sign, requirements=["REQ-1", "REQ-9"]), "new_unit", reqs, d0)
        expect("format 2: a listed requirement outside the unit is named", s == {"REQ-1", "REQ-9"} and "REQ-9" in w)
        s, _ = signature_scope(None, "new_unit", reqs, d0)
        expect("no signature: nothing signed", s == set())
        root_b = os.path.join(t, "root_b")
        shutil.copytree(root, root_b)
        ev_b = os.path.join(root_b, "work/gate5_evidence.md")
        text_b = open(ev_b).read().replace(root, root_b)
        open(ev_b, "w").write(text_b)
        expect("the same root restored at another path gives the same sha256", digest(root_b) == d0)
        for key, rel, text in (("evidence", "work/gate5_evidence.md", "### E1. changed after the signature\n"),
                               ("decisions", "work/decisions.md", "| D1 | a decision added after the signature |\n"),
                               ("structured_spec", "schemas/structured_spec.json", '{"requirements": [1]}\n'),
                               ("contract", "schemas/verification_contract.json", '{"requirements": [1]}\n'),
                               ("dut", "src/rtl/m_a.sv", "module m_a; wire w; endmodule\n")):
            r = os.path.join(t, f"root_{key}")
            shutil.copytree(root, r)
            open(os.path.join(r, rel), "w").write(text)
            s, w = signature_scope(sign, "new_unit", reqs, digest(r))
            expect(f"planted: {key} changed after the signature, nothing signed", s == set() and key in w)
        for bad, what in (({k: v for k, v in sign.items() if k != "sha256"}, "without sha256"),
                          ({k: v for k, v in sign.items() if k != "requirements"}, "without its list")):
            s, _ = signature_scope(bad, "new_unit", reqs, d0)
            expect(f"planted: format 2 {what}, nothing signed", s == set())
        old = {"signed_by": "HW owner", "words": "w", "at": "2026-12-01", "excluded": ["REQ-3"]}
        s, _ = signature_scope(old, "new_unit", reqs, d0)
        expect("planted: a unit outside LEGACY with a signature without format, nothing signed", s == set())
        s, _ = signature_scope(old, "cfg_status", reqs, d0)
        expect("LEGACY without list: every requirement but the excluded ones", s == {"REQ-1", "REQ-2"})
        s, _ = signature_scope(dict(old, requirements=["REQ-1"]), "cl_ctrl", reqs, d0)
        expect("LEGACY with a list: the list only", s == {"REQ-1"})
    print(f"SELFTEST: {'PASS' if ok else 'FAIL'}")
    return ok


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        sys.exit(0 if selftest() else 1)
    main()
