"""Phase 2 record of the toy unit (verification/flow/selftest/toy_e2e.py): schemas/final_config.json.

The toy has no parameter: one feature (the counter, mandatory) and the rule file of the flow as the source of the
style constraints. Validated against the schema of the flow.
"""
import json
import os

import jsonschema

ROOT = os.environ["FTEL_RTL_ROOT"]
SCH = os.path.join(ROOT, ".claude", "skills", "rtl-flow-maintainer", "schemas", "final_config_schema.json")

ss = json.load(open(os.path.join(ROOT, "schemas", "structured_spec.json")))
record = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "spec_revision": ss["metadata"]["spec_revision"],
                       "phase": 2, "gate_status": "approved", "gate_2_approved": True},
          "parameters": {}, "constraints": {},
          "style_constraints": {"source_file": os.environ["FTEL_RTL_RULE"], "source_kind": "repository_default",
                                "lint_rules": [{"id": "RULES-V2", "source": "default_rule_file",
                                                "rule": "every rule of the RTL design rule file of the flow"}]},
          "feature_matrix": {"F1": {"enabled": True, "mandatory": True, "parameters_driving": [],
                                    "req_ids": [r["req_id"] for r in ss["requirements"]]}}}
jsonschema.validate(record, json.load(open(SCH)))
with open(os.path.join(ROOT, "schemas", "final_config.json"), "w", encoding="utf-8") as fh:
    json.dump(record, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
print(f"schemas/final_config.json: 0 parameters, 1 feature, {len(ss['requirements'])} requirements")
