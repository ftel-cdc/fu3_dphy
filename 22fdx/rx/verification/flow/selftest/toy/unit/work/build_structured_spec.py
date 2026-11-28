"""Phase 1 record of the toy unit (verification/flow/selftest/toy_e2e.py): schemas/structured_spec.json.

Reads spec/ftel_dphy_rx_toy_spec.md, the specification that verification/flow/flow_spec.py writes into the design
root: its version, the sha256 of the file and of the text below its header comment, and the rows Q1 to Q5 of the
table of requirements, numbered REQ-001 to REQ-005. Validated against the schema of the flow.
"""
import hashlib
import json
import os
import re

import jsonschema

ROOT = os.environ["FTEL_RTL_ROOT"]
SPEC = "spec/ftel_dphy_rx_toy_spec.md"
SCH = os.path.join(ROOT, ".claude", "skills", "rtl-flow-maintainer", "schemas", "structured_spec_schema.json")
CATEGORY = {"Q5": "constraint"}


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


text = open(os.path.join(ROOT, SPEC), encoding="utf-8").read()
body = text[text.index("-->\n") + 4:]
version = re.search(r"DRAFT v(\d+\.\d+)", text).group(1)
rows = re.findall(r"^\| (Q\d+) \| (.+?) \|$", body, re.M)
if [q for q, _ in rows] != ["Q1", "Q2", "Q3", "Q4", "Q5"]:
    raise SystemExit(f"{SPEC}: requirements {[q for q, _ in rows]}, expected Q1 to Q5")
reqs = [{"req_id": f"REQ-{n:03d}", "text": t, "category": CATEGORY.get(q, "functional"), "ambiguity_score": 0.0,
         "needs_review": False, "source_section": f"Table A-1, {q}", "feature_id": "F1", "parameters_affected": []}
        for n, (q, t) in enumerate(rows, 1)]
record = {"metadata": {"ip_name": "ftel_dphy_rx_toy", "spec_revision": version, "phase": 1, "gate_status": "approved"},
          "source_spec": {"file": SPEC, "sha256": sha(text), "sha256_body": sha(body)},
          "requirements": reqs, "parameters": []}
jsonschema.validate(record, json.load(open(SCH)))
os.makedirs(os.path.join(ROOT, "schemas"), exist_ok=True)
with open(os.path.join(ROOT, "schemas", "structured_spec.json"), "w", encoding="utf-8") as fh:
    json.dump(record, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
print(f"schemas/structured_spec.json: {len(reqs)} requirements, spec v{version}, body sha256 {sha(body)[:16]}")
