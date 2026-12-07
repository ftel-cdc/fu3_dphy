"""Phase 1 record of the unit cl_ctrl (Block No. 2 of the D-PHY receiver): schemas/structured_spec.json.

The RTL of the unit exists and is verified in place (RULE_DELTA.md RD-20): this record lists what the bench and
the checker must verify, nothing is written from it. The requirements are those of the IP, with their REQ-IDs,
read from $DPHY_RX_PATH/req/structured_spec.json (RULE_DELTA.md RD-12, option a): the unit never numbers its own.
The record holds:
  1. every requirement of block No.2 whose quote is in the normative parts (2 to 4) of the specification of the
     unit; a requirement of block No.2 outside them is listed in OUT_OF_UNIT with its reason, or the build stops;
  2. the conventions of section 5.4 that apply to the ports of this block (CONVENTIONS): the names, the order of
     the bits of a line state, the code of an FSM state and the status toggle;
  3. the requirements of Part 6 (context) on the clock, the reset or a crossing at a port of this block (CONTEXT):
     core_clk, the quasi-static timer value, the spacing of the events of the status toggle and the shutdown of a
     lane by its enable.
Every other requirement whose quote is in parts 2 to 4 is listed in NOT_PICKED with its reason, or the build stops.
A requirement whose reading Gate 3a settled by a decision that the HAS does not state (DECIDED) is flagged as
ambiguous with that decision (E10 of Gate 3a, done at the rebuild on HAS v0.23).
The module has no parameter: the width of cfg_clk_settle_cyc is a constant of the package of the IP.
Every quote is checked against the specification of the unit (spec/, written by verification/flow/flow_spec.py),
and the IP record against the HAS it was built from, so a stale record stops the build.
"""
import hashlib
import json
import os
import re

import jsonschema

ROOT = os.environ["FTEL_RTL_ROOT"]
IP = os.environ["DPHY_RX_PATH"]
UNIT = "cl_ctrl"
BLOCK = "No.2"
SPEC = f"spec/ftel_dphy_rx_{UNIT}_spec.md"
SCH = os.path.join(ROOT, ".claude", "skills", "rtl-flow-maintainer", "schemas", "structured_spec_schema.json")
GATE = ("approved", "2026-12-07")  # Gate 1: approved 2026-12-05 on HAS v0.22, its delta of HAS v0.23 on 2026-12-07

OUT_OF_UNIT = {
    "REQ-015": "section 1.4, outside the specification of the unit: the features of the clock lane, which this block "
               "implements as REQ-084 (CIL-SCNN) and the rows of Table 4-4 (REQ-085 to REQ-095); continuous-clock "
               "operation is a property of the IP (REQ-016, C5)",
    "REQ-224": "row of Table 5-1, the PPI as the CSI-2 Rx controller sees it (an asynchronous output); the inactive "
               "value of cl_stopstate reaches the unit in Part 7 (5.1) and is checked through REQ-063 and REQ-097",
    "REQ-226": "row of Table 5-1, as REQ-224, for cl_ulpsactivenot",
    "REQ-229": "row of Table 5-1, as REQ-224, for cl_rxclkactivehs",
    "REQ-230": "row of Table 5-1, as REQ-224, for cl_ulpsclknot",
    "REQ-255": "section 5.1, a property at the PPI that also takes rxbyteclkhs of Block No. 1; the part of this block "
               "is REQ-089, REQ-090 and REQ-101, the whole is checked at the level of the IP (L2)",
    "REQ-287": "chapter 8, a scenario of the tests of the IP; its counterpart at this block, the clock activity "
               "arriving after clk_settle_cyc, is REQ-101",
    "REQ-337": "Part 6: the crossing of the byte-clock enable is made in Block No. 1 (a reset synchronizer in the DDR "
               "clock); this block only drives the enable, REQ-090 and REQ-479",
}
CONVENTIONS = ["REQ-442", "REQ-444", "REQ-445", "REQ-446"]       # rule 2, part 3
CONTEXT = ["REQ-047", "REQ-057", "REQ-061", "REQ-063"]          # rule 3, part 6
NOT_PICKED = {
    "REQ-443": "lane bits and one instance per data lane: this block has no port of a lane signal",
    "REQ-448": "row core_rst_n of Table 5-5 (Block No. 1), the same text as the row of Table 5-6, which is REQ-470",
    "REQ-481": "row core_clk of Table 5-7 (Block No. 3), the same text as the row of Table 5-6, which is REQ-469",
    "REQ-482": "row core_rst_n of Table 5-7 (Block No. 3), the same text as the row of Table 5-6, which is REQ-470",
    "REQ-415": "Block No. 8 reading the codes in STS_STATE; the rule at the port of this block is REQ-445 with REQ-476",
}
DECIDED = {  # E10: readings that Gate 3a (2026-12-05) settled by a decision; HAS v0.23 does not state them
    "REQ-446": "decision D7: one inversion of the status toggle per abort arc, at the edge after the arc or the next "
               "one; en neither causes nor cancels it, a reset cancels it (HAS v0.23 gives no cycle)",
    **{rid: "decision D9: a line state that the row of Table 4-4 does not list keeps the state (no exit); only "
            "LP-11, en Low or a reset end a visit early" for rid in ("REQ-086", "REQ-088", "REQ-090", "REQ-091",
                                                                    "REQ-093", "REQ-094")},
}
CATEGORY = {"functional": "functional", "reset": "functional", "interface": "interface", "timing": "timing",
            "clocking": "timing", "constraint": "constraint", "parameter": "constraint", "decision": "constraint",
            "verification": "constraint"}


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
    rid, p = r["req_id"], part_of(r["source_quote"])
    if r["block"] == BLOCK and rid not in OUT_OF_UNIT:
        if p not in (2, 3, 4):
            stop(f"{rid} of block {BLOCK} has its quote in part {p} of {SPEC}: pick it or list it in OUT_OF_UNIT")
        picked.append(rid)
        why[rid] = f"block {BLOCK}"
    elif p in (2, 3, 4) and r["block"] != BLOCK and rid not in CONVENTIONS + list(NOT_PICKED):
        stop(f"{rid} (block {r['block']}) has its quote in part {p} of {SPEC}: list it in CONVENTIONS or NOT_PICKED")
for rid, rule, want in [(x, "rule 2", {3}) for x in CONVENTIONS] + [(x, "rule 3", {6}) for x in CONTEXT]:
    p = part_of(by_id[rid]["source_quote"])
    if p not in want:
        stop(f"{rid} ({rule}): its quote is in part {p} of {SPEC}, expected part {sorted(want)}")
    picked.append(rid)
    why[rid] = rule
for rid in OUT_OF_UNIT:
    if rid not in by_id or by_id[rid]["block"] != BLOCK:
        stop(f"{rid} of OUT_OF_UNIT is no longer a requirement of block {BLOCK}: review the list")
for rid in DECIDED:
    if rid not in picked:
        stop(f"{rid} of DECIDED is not a requirement of the unit: review the list")
for rid in NOT_PICKED:
    if rid not in by_id or part_of(by_id[rid]["source_quote"]) not in (2, 3, 4):
        stop(f"{rid} of NOT_PICKED no longer has its quote in parts 2 to 4: review the list")

reqs = []
for rid in sorted(picked, key=lambda x: by_id[x]["source_line"]):
    r = by_id[rid]
    sec = r["source_section"].split(" ")[0].rstrip(".")
    reqs.append({"req_id": rid, "text": r["text"], "category": CATEGORY[r["category"]],
                 "ambiguity_score": r["ambiguity_score"], "needs_review": r["ambiguity_score"] > 0.3 or r["needs_review"],
                 "source_section": f"HAS {r['source_section']}, line {r['source_line']}; spec of the unit, part "
                                   f"{part_of(r['source_quote'])}",
                 "feature_id": f"HAS-{sec}", "parameters_affected": [],
                 "ip_category": r["category"], "ip_spec_status": r["spec_status"], "ip_release": r["release"],
                 "selected_by": why[rid], "source_quote": r["source_quote"]})

record = {"metadata": {"ip_name": f"ftel_dphy_rx_{UNIT}", "spec_revision": has_rev, "phase": 1,
                       "gate_status": GATE[0], "approved_at": GATE[1], "block_file_version": block_ver,
                       "req_source": "digital/req/structured_spec.json", "req_source_sha256": ipj["metadata"]["spec_sha256"],
                       "rtl_in_place": True, "out_of_unit": OUT_OF_UNIT, "not_picked": NOT_PICKED,
                       "decided_at_gate_3a": DECIDED,
                       "parameters_note": "the module has no parameter; the width of cfg_clk_settle_cyc, 8 bits "
                                          "(Table 5-6), is a constant of the package of the IP"},
          "source_spec": {"file": SPEC, "sha256": sha(text), "sha256_body": sha(body)},
          "requirements": reqs, "parameters": [],
          "ambiguity_flags": [x["req_id"] for x in reqs if x["ambiguity_score"] > 0.3 or x["req_id"] in DECIDED]}
jsonschema.validate(record, json.load(open(SCH)))
os.makedirs(os.path.join(ROOT, "schemas"), exist_ok=True)
with open(os.path.join(ROOT, "schemas", "structured_spec.json"), "w", encoding="utf-8") as fh:
    json.dump(record, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
cats, sel = {}, {}
for x in reqs:
    cats[x["category"]] = cats.get(x["category"], 0) + 1
    sel[x["selected_by"]] = sel.get(x["selected_by"], 0) + 1
print(f"schemas/structured_spec.json: {len(reqs)} requirements ({', '.join(f'{k} {v}' for k, v in sorted(cats.items()))}; "
      f"{', '.join(f'{k} {v}' for k, v in sel.items())}), {len(OUT_OF_UNIT)} out of the unit, {len(NOT_PICKED)} not "
      f"picked, {len(record['ambiguity_flags'])} flagged, HAS v{has_rev}, block file v{block_ver}, body sha256 "
      f"{sha(body)[:16]}, gate {GATE[0]}")
