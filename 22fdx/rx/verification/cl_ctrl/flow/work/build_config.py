"""Phase 2 record of the unit cl_ctrl (Block No. 2 of the D-PHY receiver): schemas/final_config.json.

Reads schemas/structured_spec.json (Phase 1). The module has no parameter, so there is one configuration and no
elaboration constraint. The run-time input of the block, cfg_clk_settle_cyc (8 bits, Table 5-6; the field
clk_settle_cyc of Table 3-2, default 33), is quasi-static (REQ-057): the bench changes it only while en is Low.
RUNTIME is the answer of Gate 2: the values of cfg_clk_settle_cyc the tests must use. The features are the sections
of the HAS that the requirements come from, all mandatory. The RTL is verified in place (RULE_DELTA.md RD-20): its
rules are those of the IP, digital/doc/rtl_rule.md, not the rule file of the flow.

verification_configurations and runtime_values are keys of this repository (the schema of the flow has a single
value per parameter and no run-time value).
"""
import json
import os

import jsonschema

ROOT = os.environ["FTEL_RTL_ROOT"]
SCH = os.path.join(ROOT, ".claude", "skills", "rtl-flow-maintainer", "schemas", "final_config_schema.json")
GATE = ("approved", "2026-12-05")  # Gate 2: approved by the user on 2026-12-05 (0 kept)

# cfg_clk_settle_cyc: (value, role); the first one is the default of Table 3-2, the scope of coverage and mutation
RUNTIME = [(33, "primary: default of Table 3-2 and reset value of CFG_CLK_SETTLE (0x21)"),
           (1, "smallest value that still asks for a settle time"),
           (255, "largest value of the 8-bit field"),
           (0, "zero: the HAS asks CL_HS_TERM to last at least clk_settle_cyc cycles and to end once the clock is "
               "active; 0 is a value software can write")]
WIDTH = 8

ss = json.load(open(os.path.join(ROOT, "schemas", "structured_spec.json"), encoding="utf-8"))
if ss["parameters"]:
    raise SystemExit("build_config.py: Phase 1 lists parameters, this builder expects none")
for v, _ in RUNTIME:
    if not 0 <= v < 2 ** WIDTH:
        raise SystemExit(f"build_config.py: cfg_clk_settle_cyc = {v} does not fit {WIDTH} bits")
if RUNTIME[0][0] != 33:
    raise SystemExit("build_config.py: the primary value must be the default of Table 3-2, 33")

features = {}
for r in ss["requirements"]:
    f = features.setdefault(r["feature_id"], {"enabled": True, "mandatory": True, "parameters_driving": [],
                                              "req_ids": []})
    f["req_ids"].append(r["req_id"])

record = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "spec_revision": ss["metadata"]["spec_revision"],
                       "phase": 2, "gate_status": GATE[0], "gate_2_approved": GATE[0] == "approved",
                       "approved_at": GATE[1], "rtl_in_place": True},
          "parameters": {}, "constraints": {},
          "style_constraints": {"source_file": "digital/doc/rtl_rule.md", "source_kind": "user_supplied",
                                "lint_rules": [
                                    {"id": "RTL-RULE-IP", "source": "rtl_rule.md",
                                     "rule": "every rule of rtl_rule.md 1.x of the IP, checked by check_rtl_rules.py "
                                             "(test L0-rtl-rules); the RTL is never edited by the flow"},
                                    {"id": "RULE-DELTA-RD20", "source": "user_rule_file",
                                     "rule": "RD-20 of verification/flow/RULE_DELTA.md 0.7, approved 2026-12-01: the "
                                             "RTL is verified in place, rule_check.py of the flow is no gate, the "
                                             "style checks of the inspection are not assigned, RD-12 and RD-16 "
                                             "apply"}]},
          "feature_matrix": features,
          "verification_configurations": [{"role": "the only configuration: the module has no parameter"}],
          "runtime_values": {"cfg_clk_settle_cyc": {
              "width": WIDTH, "default": 33, "quasi_static": "changed only while en is Low (REQ-057)",
              "values": [{"value": v, "role": role} for v, role in RUNTIME]}}}
jsonschema.validate(record, json.load(open(SCH)))
with open(os.path.join(ROOT, "schemas", "final_config.json"), "w", encoding="utf-8") as fh:
    json.dump(record, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
print(f"schemas/final_config.json: no parameter, 1 configuration, cfg_clk_settle_cyc at "
      f"{[v for v, _ in RUNTIME]}, {len(features)} features, gate {GATE[0]}")
