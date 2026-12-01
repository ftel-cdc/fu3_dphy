"""Phase 1 record of the unit cfg_status (Block No. 8 of the D-PHY receiver): schemas/structured_spec.json.

The requirements are those of the IP, with their REQ-IDs, read from $DPHY_RX_PATH/req/structured_spec.json
(RULE_DELTA.md RD-12, option a): the unit never numbers its own. The record holds:
  1. every requirement of block No.8 whose quote is in the specification of the unit, except
     - those of release R2 only (the deskew bypass, REQ-211: no part of R1),
     - the open item for the CSI team (REQ-299: a confirmation asked of another team; its default is the design
       itself, REQ-395),
     - those whose quote is outside the specification of the unit (REQ-416, the decision record ADR-005, whose
       rule is stated by REQ-395 and REQ-401);
  2. the requirements of other blocks on a parameter that Part 5 of the specification gives to the block (REQ-030);
  3. the requirements of Part 6 (context) on a crossing or a synchronizer cell that ends in this block: the status
     toggles, the lane FSM states and the clears into Block No. 8 (REQ-054, REQ-055, REQ-394), the level and toggle
     synchronizer cells (REQ-059, REQ-060) and the spacing of the events at the toggle synchronizers (REQ-061).
Every quote is checked against the specification of the unit (spec/, written by verification/flow/flow_spec.py), and
the IP record against the HAS it was built from, so a stale record stops the build.
"""
import hashlib
import json
import os
import re

import jsonschema

ROOT = os.environ["FTEL_RTL_ROOT"]
IP = os.environ["DPHY_RX_PATH"]
UNIT = "cfg_status"
SPEC = f"spec/ftel_dphy_rx_{UNIT}_spec.md"
SCH = os.path.join(ROOT, ".claude", "skills", "rtl-flow-maintainer", "schemas", "structured_spec_schema.json")
GATE = ("approved", "2026-12-01")  # Gate 1: approved by the user on 2026-12-01

OUT_OF_UNIT = {"REQ-211": "release R2 only: the deskew bypass is no part of R1",
               "REQ-299": "open item K3 for the CSI team (a confirmation); its default is the design itself, REQ-395",
               "REQ-416": "decision record ADR-005, outside the specification of the unit; its rule is REQ-395, REQ-401"}
OTHER_BLOCKS = ["REQ-030"]                                                   # rule 2
CONTEXT = ["REQ-054", "REQ-055", "REQ-394", "REQ-059", "REQ-060", "REQ-061"]  # rule 3
CATEGORY = {"functional": "functional", "reset": "functional", "interface": "interface", "timing": "timing",
            "clocking": "timing", "constraint": "constraint", "parameter": "constraint", "decision": "constraint",
            "verification": "constraint"}
# Rows of Table 3-1 in Part 5: type in the RTL, the legal values stated in the row, derived or not
PARAMS = {"PARA_NUM_LANES": ("int", "1, 2 or 4", "1, 2 or 4", False),
          "PARA_CNT_WIDTH": ("int", "1 to 8", "1 to 8", False),
          "PARA_LANE_SEL_W": ("int", "1 when `PARA_NUM_LANES` ≤ 2, else 2",
                              "derived: 1 when PARA_NUM_LANES <= 2, else 2", True)}


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def stop(msg):
    raise SystemExit(f"build_structured_spec.py: {msg}")


text = open(os.path.join(ROOT, SPEC), encoding="utf-8").read()
body = text[text.index("-->\n") + 4:]
src = re.search(r"Sources: digital/doc/spec\.md DRAFT v(\d+\.\d+); digital/doc/blocks/\S+ v(\d+\.\d+)", text)
if not src:
    stop(f"{SPEC}: no source line in the header")
has_rev, block_ver = src.groups()

ipj = json.load(open(os.path.join(IP, "req", "structured_spec.json"), encoding="utf-8"))
has = open(os.path.join(IP, "doc", "spec.md"), encoding="utf-8").read()
if ipj["metadata"]["spec_sha256"] != hashlib.sha256(has.encode("utf-8")).hexdigest():
    stop("digital/req/structured_spec.json was not built from digital/doc/spec.md: run the req flow (CF-SPEC)")
if not ipj["metadata"]["spec_revision"].startswith(f"v{has_rev}"):
    stop(f"the IP record is HAS {ipj['metadata']['spec_revision']}, the specification of the unit v{has_rev}")

parts = [(m.start(), int(m.group(1))) for m in re.finditer(r"^## Part (\d)\.", body, re.M)]
nbody = norm(body)
bounds = [(len(norm(body[:p])) + (1 if p else 0), n) for p, n in parts]


def part_of(quote):
    i = nbody.find(norm(quote))
    if i < 0:
        return None
    return max((n for b, n in bounds if b <= i), default=0)


by_id = {r["req_id"]: r for r in ipj["requirements"]}
picked, why = [], {}
for r in ipj["requirements"]:
    rid = r["req_id"]
    if r["block"] == "No.8":
        if rid in OUT_OF_UNIT:
            continue
        if part_of(r["source_quote"]) is None:
            stop(f"{rid} of block No.8 is not in {SPEC} and not listed in OUT_OF_UNIT")
        picked.append(rid)
        why[rid] = "block No.8"
for rid, rule, want in [(x, "rule 2", {5}) for x in OTHER_BLOCKS] + [(x, "rule 3", {6}) for x in CONTEXT]:
    p = part_of(by_id[rid]["source_quote"])
    if p not in want:
        stop(f"{rid} ({rule}): its quote is in part {p} of {SPEC}, expected part {sorted(want)}")
    picked.append(rid)
    why[rid] = rule
for rid in OUT_OF_UNIT:
    if rid not in by_id or by_id[rid]["block"] != "No.8":
        stop(f"{rid} of OUT_OF_UNIT is no longer a requirement of block No.8: review the list")

reqs = []
for rid in sorted(picked, key=lambda x: by_id[x]["source_line"]):
    r = by_id[rid]
    sec = r["source_section"].split(" ")[0].rstrip(".")
    reqs.append({"req_id": rid, "text": r["text"], "category": CATEGORY[r["category"]],
                 "ambiguity_score": r["ambiguity_score"], "needs_review": r["ambiguity_score"] > 0.3 or r["needs_review"],
                 "source_section": f"HAS {r['source_section']}, line {r['source_line']}; spec of the unit, part "
                                   f"{part_of(r['source_quote'])}",
                 "feature_id": f"HAS-{sec}", "parameters_affected": [p for p in r["parameters_affected"] if p in PARAMS],
                 "ip_category": r["category"], "ip_spec_status": r["spec_status"], "ip_release": r["release"],
                 "selected_by": why[rid], "source_quote": r["source_quote"]})

rows = {m.group(1): m.groups() for m in re.finditer(
    r"^\| \d+ \| `(PARA_\w+)` \| (.+?) \| (\w+) \| (.+?) \|$", body[body.index("**Table 3-1"):], re.M)}
params = []
for name, (typ, legal, rng, locked) in PARAMS.items():
    if name not in rows:
        stop(f"{name}: no row in Table 3-1 of {SPEC}")
    _, value, kind, desc = rows[name]
    if legal not in (value + " " + desc):
        stop(f"{name}: the row of Table 3-1 no longer states '{legal}'")
    if (kind == "Derived") != locked:
        stop(f"{name}: Table 3-1 says {kind}")
    default = value.replace("⚠️", "").strip()
    if locked:                              # the formula of the row at the default of PARA_NUM_LANES
        n = int(rows["PARA_NUM_LANES"][1])
        default = str(1 if n <= 2 else 2)
    params.append({"name": name, "type": typ, "default": default, "valid_range": rng, "description": norm(desc),
                   "locked": locked, "req_ids": [x["req_id"] for x in reqs if name in x["parameters_affected"]]})

record = {"metadata": {"ip_name": f"ftel_dphy_rx_{UNIT}", "spec_revision": has_rev, "phase": 1,
                       "gate_status": GATE[0], "approved_at": GATE[1], "block_file_version": block_ver,
                       "req_source": "digital/req/structured_spec.json", "req_source_sha256": ipj["metadata"]["spec_sha256"],
                       "out_of_unit": OUT_OF_UNIT},
          "source_spec": {"file": SPEC, "sha256": sha(text), "sha256_body": sha(body)},
          "requirements": reqs, "parameters": params,
          "ambiguity_flags": [x["req_id"] for x in reqs if x["ambiguity_score"] > 0.3]}
jsonschema.validate(record, json.load(open(SCH)))
os.makedirs(os.path.join(ROOT, "schemas"), exist_ok=True)
with open(os.path.join(ROOT, "schemas", "structured_spec.json"), "w", encoding="utf-8") as fh:
    json.dump(record, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
cats = {}
for x in reqs:
    cats[x["category"]] = cats.get(x["category"], 0) + 1
print(f"schemas/structured_spec.json: {len(reqs)} requirements ({', '.join(f'{k} {v}' for k, v in sorted(cats.items()))}), "
      f"{len(params)} parameters, {len(record['ambiguity_flags'])} flagged, HAS v{has_rev}, block file v{block_ver}, "
      f"body sha256 {sha(body)[:16]}, gate {GATE[0]}")
