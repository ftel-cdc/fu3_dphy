"""Phase 2 record of the unit cfg_status (Block No. 8 of the D-PHY receiver): schemas/final_config.json.

Reads schemas/structured_spec.json (Phase 1). The parameters take the defaults of Table 3-1 (PARA_NUM_LANES 4,
PARA_CNT_WIDTH 8, PARA_LANE_SEL_W derived 2). The elaboration constraints of the block (Part 4, section 2 of the
specification of the unit) are evaluated on every configuration below. The features are the sections of the HAS that
the requirements come from, all mandatory. The style constraints are the RTL design rule file of the flow with the
departures of verification/flow/RULE_DELTA.md.

verification_configurations: the parameter sets the bench runs (key of this repository; the schema of the flow has a
single value per parameter). CONFIGS is the answer of Gate 2.
"""
import json
import os

import jsonschema

ROOT = os.environ["FTEL_RTL_ROOT"]
SCH = os.path.join(ROOT, ".claude", "skills", "rtl-flow-maintainer", "schemas", "final_config_schema.json")
GATE = ("approved", "2026-12-01")  # Gate 2: approved by the user on 2026-12-01

# (PARA_NUM_LANES, PARA_CNT_WIDTH, role): every lane count, the two ends of the range of PARA_CNT_WIDTH and a value
# inside it; the first one is the default, the scope of coverage and mutation
CONFIGS = [(4, 8, "primary: default of Table 3-1; regression, coverage, mutation"),
           (2, 3, "regression: 2 lanes, a counter of 3 bits saturating at 7"),
           (1, 1, "regression: 1 lane (no lane-map bit), a counter of 1 bit")]


def sel_w(n):
    return 1 if n <= 2 else 2


RULES = {"PARA-N": ("PARA_NUM_LANES in {1, 2, 4}", lambda n, w, s: n in (1, 2, 4)),
         "PARA-W": ("1 <= PARA_CNT_WIDTH <= 8", lambda n, w, s: 1 <= w <= 8),
         "PARA-SEL": ("PARA_LANE_SEL_W == (PARA_NUM_LANES <= 2 ? 1 : 2)", lambda n, w, s: s == sel_w(n))}

ss = json.load(open(os.path.join(ROOT, "schemas", "structured_spec.json"), encoding="utf-8"))
p1 = {p["name"]: p for p in ss["parameters"]}
values = {"PARA_NUM_LANES": CONFIGS[0][0], "PARA_CNT_WIDTH": CONFIGS[0][1], "PARA_LANE_SEL_W": sel_w(CONFIGS[0][0])}
params = {}
for name, v in values.items():
    p = p1[name]
    params[name] = {"value": str(v), "default": p["default"], "type": p["type"],
                    "changed_from_default": str(v) != p["default"], "confirmed_by_user": GATE[0] == "approved",
                    "locked": p["locked"], "req_ids_affected": p["req_ids"], "change_reason": None}
    if params[name]["changed_from_default"]:
        raise SystemExit(f"build_config.py: {name} = {v}, the default of Table 3-1 is {p['default']}")

configs, constraints = [], {}
for n, w, role in CONFIGS:
    s = sel_w(n)
    res = {cid: rule(n, w, s) for cid, (_, rule) in RULES.items()}
    if not all(res.values()):
        raise SystemExit(f"build_config.py: configuration N={n} W={w} breaks {[c for c, ok in res.items() if not ok]}")
    configs.append({"PARA_NUM_LANES": n, "PARA_CNT_WIDTH": w, "PARA_LANE_SEL_W": s, "role": role})
for cid, (text, _) in RULES.items():
    constraints[cid] = {"rule": text, "pass": True,
                        "detail": "holds for every configuration of verification_configurations; elaboration fails "
                                  "otherwise (specification of the unit, part 4, section 2)"}

features = {}
for r in ss["requirements"]:
    f = features.setdefault(r["feature_id"], {"enabled": True, "mandatory": True, "parameters_driving": [],
                                              "req_ids": []})
    f["req_ids"].append(r["req_id"])
    f["parameters_driving"] = sorted(set(f["parameters_driving"]) | set(r["parameters_affected"]))

record = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "spec_revision": ss["metadata"]["spec_revision"],
                       "phase": 2, "gate_status": GATE[0], "gate_2_approved": GATE[0] == "approved",
                       "approved_at": GATE[1]},
          "parameters": params, "constraints": constraints,
          "style_constraints": {"source_file": os.environ["FTEL_RTL_RULE"], "source_kind": "repository_default",
                                "lint_rules": [
                                    {"id": "RULES-V2", "source": "default_rule_file",
                                     "rule": "every rule of the RTL design rule file of the flow"},
                                    {"id": "RULE-DELTA", "source": "user_rule_file",
                                     "rule": "the departures RD-1 to RD-16 of verification/flow/RULE_DELTA.md 0.4, "
                                             "approved 2026-11-28 (RD-16 confirmed 2026-11-30; RD-10 no departure since "
                                             "2026-12-01): where the IP wins, "
                                             "its rule replaces the rule of the flow"}]},
          "feature_matrix": features, "verification_configurations": configs}
jsonschema.validate(record, json.load(open(SCH)))
with open(os.path.join(ROOT, "schemas", "final_config.json"), "w", encoding="utf-8") as fh:
    json.dump(record, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
print(f"schemas/final_config.json: {len(params)} parameters at their defaults, {len(constraints)} constraints, "
      f"{len(features)} features, {len(configs)} configurations, gate {GATE[0]}")
