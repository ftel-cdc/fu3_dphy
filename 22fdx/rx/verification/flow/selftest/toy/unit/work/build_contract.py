"""Phase 3a records of the toy unit (verification/flow/selftest/toy_e2e.py): schemas/verification_contract.json and
schemas/selected_testplan.json.

One contract row per requirement of schemas/structured_spec.json, in its order: the tests and properties that
check it, or the inspection for REQ-005 (outputs are flip-flops), whose checks unit.json lists. Validated against
the schema of the flow.
"""
import hashlib
import json
import os

import jsonschema

ROOT = os.environ["FTEL_RTL_ROOT"]
SCH = os.path.join(ROOT, ".claude", "skills", "rtl-flow-maintainer", "schemas", "verification_contract_schema.json")
DATE = "2026-11-28"
TESTS = {"TC-001": ("tc_001", "the enable High for 300 cycles: one wrap"),
         "TC-002": ("tc_002", "random enable and clear for 4000 cycles, one reset while counting"),
         "TC-003": ("tc_003", "clear and enable together at 255: no wrap")}
ROWS = {  # requirement: (tests, properties, coverage points, observable behaviour)
    "REQ-001": (["TC-001", "TC-002"], ["SVA-001"], ["COVBIN reset while the count is not 0"],
                "o_count is 0 and o_wrap Low while i_rst_n is Low and after its release"),
    "REQ-002": (["TC-001", "TC-002"], ["SVA-002"], ["COVBIN wrap after 255"],
                "o_count adds i_en of three rising edges before, modulo 256, when i_clr was Low"),
    "REQ-003": (["TC-002", "TC-003"], ["SVA-003"], ["COVBIN clear with the enable High", "COVBIN clear at 255"],
                "o_count is 0 and o_wrap Low one edge after i_clr High"),
    "REQ-004": (["TC-001", "TC-002", "TC-003"], ["SVA-004", "SVA-005"], ["COVBIN wrap after 255", "COVBIN clear at 255"],
                "o_wrap High for one cycle exactly after a count from 255 to 0"),
    "REQ-005": ([], [], [], "every output driven by a flip-flop of i_clk with the asynchronous reset i_rst_n"),
}

ss = json.load(open(os.path.join(ROOT, "schemas", "structured_spec.json")))
spec = ss["source_spec"]
ids = [r["req_id"] for r in ss["requirements"]]
if ids != sorted(ROWS):
    raise SystemExit(f"schemas/structured_spec.json has {ids}, the contract {sorted(ROWS)}")
reqs = []
for r in ss["requirements"]:
    tcs, props, cov, obs = ROWS[r["req_id"]]
    reqs.append({"req_id": r["req_id"], "sources": [f"{spec['file']}, {r['source_section']}"],
                 "preconditions": ["i_rst_n released after at least one rising edge of i_clk"],
                 "stimulus": [TESTS[t][1] for t in tcs] or ["none: checked on the RTL text"],
                 "observable_behavior": obs, "timing": "at the rising edges of i_clk" if tcs else None,
                 "error_recovery": [], "test_ids": tcs, "property_ids": props, "coverage_points": cov,
                 "assumptions": [], "status": "reviewed",
                 "disposition": None if tcs else "inspection: verification/flow/inspect_rtl.py, checks of unit.json"})
ports = [("i_en", "input", "1"), ("i_clr", "input", "1"), ("o_count", "output", "8"), ("o_wrap", "output", "1")]
record = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "contract_revision": "0.1",
                       "spec_revision": ss["metadata"]["spec_revision"], "config_revision": "0.1", "status": "approved"},
          "golden_sources": [{"kind": "design_spec", "document": spec["file"], "revision": ss["metadata"]["spec_revision"],
                              "clauses": ["Part 2", "Part 3", "Part 5"], "errata": [], "profile": None,
                              "sha256": spec["sha256"]}],
          "interface_contract": {"interface_name": "toy_dut", "description": "the ports of m_ftel_dphy_rx_toy",
                                 "clocks_resets": [{"name": "i_clk", "role": "clock", "polarity": None,
                                                    "sources": ["Table 5-1"]},
                                                   {"name": "i_rst_n", "role": "reset", "polarity": "active_low",
                                                    "sources": ["Table 5-1"]}],
                                 "signals": [{"name": n, "direction": d, "width": w, "protocol_role": None,
                                              "sources": ["Table 5-1"]} for n, d, w in ports],
                                 "parameters": []},
          "requirements": reqs,
          "approval": {"status": "approved", "approved_at": DATE,
                       "decision_note": "toy unit: recorded by verification/flow/selftest/toy_e2e.py"}}
jsonschema.validate(record, json.load(open(SCH)))
plan = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "contract_revision": "0.1", "approved_at": DATE},
        "tests": [{"tc_id": t, "file": f"src/tb/tests/{f}.svh", "title": what,
                   "req_ids": [r for r, row in ROWS.items() if t in row[0]]} for t, (f, what) in TESTS.items()]}
for name, data in (("verification_contract.json", record), ("selected_testplan.json", plan)):
    with open(os.path.join(ROOT, "schemas", name), "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
print(f"schemas/verification_contract.json: {len(reqs)} requirements; schemas/selected_testplan.json: {len(TESTS)} tests")
