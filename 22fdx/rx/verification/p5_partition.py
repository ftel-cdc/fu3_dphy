#!/usr/bin/env python3
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Author          : Ho Khanh Linh (linhhk26@fpt.com)
# Created         : 2026-12-08
# Version         : v0.1
#-------------------------------------------------------------------------------
"""Partition of the requirements of the IP over the units of P5 (PLAN_P5_PIPELINE.md, step Q1, section 2.3).

Every requirement of digital/req/structured_spec.json gets one place: picked by one or more units (Phase 1 record
of the unit), listed out of a unit or not picked by it with the reason that names who checks it, claimed by a test of
L2 or above in testlist.yaml, outside the RTL scope of the requirement flow (digital/req/rtm.json), or without an
owner. A requirement without an owner is listed for the HW owner at Gate 5 (an exclusion) unless a unit or a test
takes it first. Block No. 5 (R2) is outside P5.

The Phase 1 record of a unit is read from its design root ($FTEL_RTL_WORK/<unit>/schemas/) when it exists, else from
its imported copy (verification/<unit>/flow/schemas/).

Usage:
  p5_partition.py            print the counts and the requirements without an owner
  p5_partition.py --ledger   rewrite section 3 of P5_LEDGER.md (between its markers) from the records
Exit status: 0, or 2 when a record is missing.
"""
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RX = os.path.dirname(HERE)
UNITS = ("cfg_status", "cl_ctrl", "timing_init", "dl_ctrl", "ppi_out", "hs_datapath", "afe_adapter")
BEGIN, END = "<!-- p5_partition.py: begin -->", "<!-- p5_partition.py: end -->"


def record(unit):
    work = os.environ.get("FTEL_RTL_WORK", "")
    for p in (os.path.join(work, unit, "schemas", "structured_spec.json") if work else "",
              os.path.join(HERE, unit, "flow", "schemas", "structured_spec.json")):
        if p and os.path.isfile(p):
            return json.load(open(p, encoding="utf-8"))
    print(f"FAIL no Phase 1 record of {unit}")
    sys.exit(2)


def claims():
    text = open(os.path.join(HERE, "testlist.yaml"), encoding="utf-8").read()
    out = collections.defaultdict(set)
    for m in re.finditer(r"- id: (\S+)(.*?)(?=\n  - id: |\Z)", text, re.S):
        rq = re.search(r"reqs: \[(.*?)\]", m.group(2), re.S)
        if rq and not m.group(1).startswith(("L0", "L1")):
            for r in re.findall(r"REQ-\d+", rq.group(1)):
                out[r].add(m.group(1))
    return out


def partition():
    ipj = json.load(open(os.path.join(RX, "digital", "req", "structured_spec.json"), encoding="utf-8"))
    rtm = {x["req_id"]: x for x in json.load(open(os.path.join(RX, "digital", "req", "rtm.json"),
                                                   encoding="utf-8"))["requirements"]}
    picked, reason = collections.defaultdict(list), collections.defaultdict(list)
    for u in UNITS:
        s = record(u)
        for r in s["requirements"]:
            picked[r["req_id"]].append(u)
        for key, kind in (("out_of_unit", "out of"), ("not_picked", "not picked by")):
            for rid, why in s["metadata"].get(key, {}).items():
                reason[rid].append(f"{kind} {u}: {why}")
    l2 = claims()
    rows, count = [], collections.Counter()
    for r in ipj["requirements"]:
        rid = r["req_id"]
        if r["block"] == "No.5":
            count["Block No. 5 (R2), outside P5"] += 1
        elif picked.get(rid):
            count["picked by a unit"] += 1
        else:
            if l2.get(rid):
                kind, where = "test of L2 or above", ", ".join(sorted(l2[rid]))
            elif reason.get(rid):
                kind, where = "named by a unit", " / ".join(reason[rid])
            elif not rtm[rid]["in_rtl_scope"]:
                kind, where = "outside the RTL scope", rtm[rid]["excluded_reason"] or ""
            else:
                kind, where = "no owner", "listed at Gate 5 unless a unit or a test of L2 takes it"
            count[kind] += 1
            rows.append((kind, rid, r["block"], r["source_section"].split(":")[0][:40], where))
    return count, rows


def table(count, rows):
    order = ("no owner", "named by a unit", "test of L2 or above", "outside the RTL scope")
    out = [BEGIN, "", "| Place | Requirements |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in count.items()]
    out += ["", "| Place | REQ | Block | Section of the HAS | Owner or reason |", "|---|---|---|---|---|"]
    for k in order:
        out += [f"| {k} | {rid} | {b} | {s} | {w.replace('|', '/')} |" for kk, rid, b, s, w in rows if kk == k]
    return "\n".join(out + ["", END])


def main():
    count, rows = partition()
    if sys.argv[1:] == ["--ledger"]:
        path = os.path.join(HERE, "P5_LEDGER.md")
        text = open(path, encoding="utf-8").read()
        if BEGIN not in text or END not in text:
            print(f"FAIL {path}: no markers of section 3")
            return 2
        new = text[:text.index(BEGIN)] + table(count, rows) + text[text.index(END) + len(END):]
        open(path, "w", encoding="utf-8").write(new)
        print(f"P5_LEDGER.md section 3: {dict(count)}")
        return 0
    print(dict(count))
    for kind, rid, b, s, w in rows:
        if kind == "no owner":
            print(f"  {rid} {b:5s} {s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
