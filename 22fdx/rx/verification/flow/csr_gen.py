#!/usr/bin/env python3
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Origin          : the register-file tool of the flow kit of the reference IP of the in-house RTL flow,
#                   adapted on 2026-11-28 by Ho Khanh Linh (linhhk26@fpt.com) to Block No. 8 of 22fdx/rx
#                   (LOCK.json, kind adapted, with the reasons).
#-------------------------------------------------------------------------------
"""Register file of Block No. 8 from digital/config/ftel_dphy_rx_regmap.yaml with the in-house APB register generator.

1. --check: every register and field of the register map against Tables 6-1 and 6-2 of digital/doc/spec.md
   (offset, name, access, reset, bits); the registers that Table 6-2 does not detail, and the names the generator
   would build longer than the 30 characters of the RTL design rules, are reported as notes (findings for the
   HAS), not as failures.
2. Generation (no option): the workbook of the generator, version 3.4 (path in $FTEL_CSR_GEN, never kept here;
   the sha256 of its two files are pinned below), run by $FTEL_PYTHON with openpyxl; its header replaced by the
   header of this repository with a fixed date, its synchronizer renamed m_ftel_dphy_rx_csr_sync; then the ports,
   the offsets, the mode (PARA_ASYNCHRONOUS 0), the register events (o_reg_wr_en, o_reg_rd_en and their address,
   with event_sideband 1) and the priority of the hardware in every W1C field checked against the register map.
   A W1C field of the HAS whose bits are the flags of the lanes is one field per bit for the generator (per_bit),
   since the generator gives the hardware the priority per field. Output in verification/work/csr/ only
   (gitignored): the register file enters the design root of Block No. 8 as a given file, and digital/logical/
   with its import (P4).

Usage:
  csr_gen.py --check       the register map against the HAS (no generator needed)
  csr_gen.py               check, generate, check the output
  csr_gen.py selftest      planted cases (the part on a generated file needs the generator)
Exit status: 0 = done and every check passes, 1 = a check fails, 2 = an input is missing.
"""
import argparse
import copy
import hashlib
import os
import re
import subprocess
import sys
import tempfile

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flow_spec                                       # noqa: E402
from lock import env as dot_env                        # noqa: E402

RX = flow_spec.RX
REGMAP = os.path.join(RX, "digital", "config", "ftel_dphy_rx_regmap.yaml")
BUILD = os.path.join(RX, "verification", "work", "csr")
TOOL_VERSION = "3.4"
# The two Python files of the generator, found by their sha256 in the folder of $FTEL_CSR_GEN (no file name here)
TOOL_SHA256 = {"main script": "04f7b90c93d991e3f5b4a30ff7a05288caeb7f4123cb635b73015208a5e7f6ea",
               "protocol module": "f5f02d96e043df50cc1525fa2f3293211fac09d7898006e1ebeac9f6096711b9"}
DATE = "2026-11-28"
NAME_MAX = 30
CSR_TYPE = {"RW": "rw", "RO": "ro", "W1C": "w1c"}
SYNC_RAW = "m_csr_sync"
COPYRIGHT = """//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This RTL source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
"""
GEN_FLOW = f"in-house APB register generator {TOOL_VERSION}, run by verification/flow/csr_gen.py"
FLOW_PAGE = "verification/flow/RUNBOOK.md of 22fdx/rx"
# Words of the generator and of its header that must not be left after our header
WORDS = ("Generator", "AI Automation", "github", "Design Rule", SYNC_RAW, "(user)")


class Fail(Exception):
    pass


def bits_of(text):
    m = re.fullmatch(r"(\d+):(\d+)", str(text))
    if not m or int(m.group(1)) < int(m.group(2)) or int(m.group(1)) > 31:
        raise Fail(f"bits {text}: msb:lsb within 31:0 expected")
    return int(m.group(1)), int(m.group(2))


def load_map(path=REGMAP, doc=None):
    m = yaml.safe_load(open(path, encoding="utf-8")) if doc is None else doc
    regs = []
    for r in m["registers"]:
        if r.get("lanes_of"):
            if not str(r["lanes_of"]).endswith("_x"):
                raise Fail(f"{r['name']}: lanes_of {r['lanes_of']}: the name of a per-lane field, ending in _x")
            fields = [{"name": f"{r['lanes_of'][:-2]}_{x}", "msb": 8 * x + 7, "lsb": 8 * x, "access": "RO", "reset": 0}
                      for x in range(m["lanes"])]
        else:
            fields = []
            for f in r["fields"]:
                msb, lsb = bits_of(f["bits"])
                if f["access"] not in CSR_TYPE:
                    raise Fail(f"{r['name']}.{f['name']}: access {f['access']} not one of {', '.join(CSR_TYPE)}")
                if f["reset"] >> (msb - lsb + 1):
                    raise Fail(f"{r['name']}.{f['name']}: reset 0x{f['reset']:X} wider than the field")
                if f["access"] == "W1C" and msb > lsb and not f.get("per_bit"):
                    raise Fail(f"{r['name']}.{f['name']}: a W1C field of {msb - lsb + 1} bits: the generator gives the "
                               f"hardware the priority over the whole field, so a clear of one flag is lost when "
                               f"another flag of the field is set in the same cycle; mark it per_bit")
                if f.get("per_bit"):
                    if f["access"] != "W1C":
                        raise Fail(f"{r['name']}.{f['name']}: per_bit is for W1C fields only")
                    fields += [{"name": f"{f['name']}_{k}", "msb": lsb + k, "lsb": lsb + k, "access": "W1C",
                                "reset": (f["reset"] >> k) & 1, "group": (f["name"], msb, lsb)}
                               for k in range(msb - lsb + 1)]
                    continue
                fields.append({"name": f["name"], "msb": msb, "lsb": lsb, "access": f["access"], "reset": f["reset"]})
        used = 0
        for f in fields:
            mask = ((1 << (f["msb"] - f["lsb"] + 1)) - 1) << f["lsb"]
            if used & mask:
                raise Fail(f"{r['name']}: field {f['name']} overlaps another")
            used |= mask
        regs.append({"name": r["name"], "offset": r["offset"], "fields": fields, "lanes_of": r.get("lanes_of")})
    if m.get("event_sideband", 0) not in (0, 1):
        raise Fail(f"event_sideband {m['event_sideband']}: 0 or 1")
    return {"module": m["module"], "address_width": m["address_width"], "lanes": m["lanes"], "registers": regs,
            "event_sideband": m.get("event_sideband", 0)}


def reg_access(r):
    kinds = {f["access"] for f in r["fields"]}
    if kinds == {"RW"}:
        return "RW"
    if kinds == {"RO"}:
        return "RO"
    if kinds == {"W1C"}:
        return "RW1C"
    return "mixed"


def reg_reset(r):
    return sum(f["reset"] << f["lsb"] for f in r["fields"])


def has_rows(doc):
    """Table 6-1 {name: (offset, access, reset or None)} and Table 6-2 [(register, field, msb, lsb)], per lane."""
    _, head, rows = flow_spec.table(doc, "Table 6-1")
    h = flow_spec.cells(head[0])
    i_off, i_name, i_acc, i_rst = (h.index(c) for c in ("Offset", "Name", "Access", "Reset"))
    t61 = {}
    for row in rows:
        c = flow_spec.cells(row)
        rst = c[i_rst].replace("_", "")
        t61[flow_spec.key_of(c[i_name])] = (int(c[i_off], 16), c[i_acc], None if rst in ("-", "") else int(rst, 16))
    _, head, rows = flow_spec.table(doc, "Table 6-2")
    h = flow_spec.cells(head[0])
    i_reg, i_bits, i_field = (h.index(c) for c in ("Register", "Bits", "Field"))
    t62 = []
    for row in rows:
        c = flow_spec.cells(row)
        reg, field, b = flow_spec.key_of(c[i_reg]), flow_spec.key_of(c[i_field]), c[i_bits].replace(" ", "")
        lane = re.fullmatch(r"(\d+)x\+(\d+)to(\d+)x(?:\+(\d+))?", b)
        if lane:
            a1, b1, a2, b2 = (int(g) if g else 0 for g in lane.groups())
            if not field.endswith("_x"):
                raise Fail(f"Table 6-2: {reg} {field}: bits per lane, but the field name does not end in _x")
            for x in range(4):
                t62.append((reg, f"{field[:-2]}_{x}", a1 * x + b1, a2 * x + b2))
            continue
        m = re.fullmatch(r"(\d+)(?::(\d+))?", b)
        if not m:
            raise Fail(f"Table 6-2: {reg} {field}: bits {c[i_bits]} not understood")
        t62.append((reg, field, int(m.group(1)), int(m.group(2) if m.group(2) else m.group(1))))
    return t61, t62


def rtl_names(m):
    """Names that the generator builds from the register map (ports, flip-flops, wires, offsets)."""
    out = []
    for r in m["registers"]:
        n = r["name"].lower()
        out += [f"LPARA_{r['name']}_OFFSET", f"w_we_{n}", f"w_rd_{n}", f"w_{n}_value"]
        for f in r["fields"]:
            fn = f"{n}_{f['name']}"
            out += [f"i_{fn}"] if f["access"] == "RO" else [f"o_{fn}", f"reg_{fn}", f"w_{fn}_nxt"]
            if f["access"] == "W1C":
                out += [f"i_hw_wdata_{fn}", f"i_hw_we_{fn}"]
    return out


def check_has(m, doc):
    """(failures, notes) of the register map against Tables 6-1 and 6-2."""
    t61, t62 = has_rows(doc)
    bad, notes = [], []
    mine = {r["name"]: r for r in m["registers"]}
    for name in sorted(set(t61) | set(mine)):
        if name not in mine:
            bad.append(f"{name}: in Table 6-1, not in the register map")
            continue
        if name not in t61:
            bad.append(f"{name}: in the register map, not in Table 6-1")
            continue
        off, acc, rst = t61[name]
        r = mine[name]
        if off != r["offset"]:
            bad.append(f"{name}: offset 0x{off:02X} in Table 6-1, 0x{r['offset']:02X} in the register map")
        if acc != reg_access(r):
            bad.append(f"{name}: access {acc} in Table 6-1, {reg_access(r)} in the register map")
        if rst is not None and rst != reg_reset(r):
            bad.append(f"{name}: reset 0x{rst:08X} in Table 6-1, 0x{reg_reset(r):08X} from the fields of the map")
    detailed = {reg for reg, _, _, _ in t62}
    want = {(reg, f): (msb, lsb) for reg, f, msb, lsb in t62}
    for r in m["registers"]:
        if r["name"] not in detailed:
            notes.append(f"{r['name']}: no row in Table 6-2; its {len(r['fields'])} field(s) follow the register map "
                         f"({'per lane, ' + r['lanes_of'] if r['lanes_of'] else 'as written'})")
            continue
        seen = set()
        for f in r["fields"]:
            # a per_bit field is compared as the group of Table 6-2 it comes from (errsoths at 3:0)
            name, bits = (f["group"][0], f["group"][1:]) if f.get("group") else (f["name"], (f["msb"], f["lsb"]))
            if name in seen:
                continue
            seen.add(name)
            got = want.pop((r["name"], name), None)
            if got is None:
                bad.append(f"{r['name']}.{name}: in the register map, not in Table 6-2")
            elif got != bits:
                bad.append(f"{r['name']}.{name}: bits {got[0]}:{got[1]} in Table 6-2, {bits[0]}:{bits[1]} in the map")
    for (reg, f) in sorted(want):
        if reg in mine:
            bad.append(f"{reg}.{f}: in Table 6-2, not in the register map")
    long = [n for n in rtl_names(m) if len(n) > NAME_MAX]
    if long:
        notes.append(f"{len(long)} name(s) that the generator builds are longer than {NAME_MAX} characters (NAM-07): "
                     + ", ".join(f"{n} ({len(n)})" for n in long))
    return bad, notes


def xlsx(m, path):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CSR"
    for row in (("Table - Configuration",), ("Config", "Value", "Description"),
                ("Module Name", m["module"], "generated from digital/config/ftel_dphy_rx_regmap.yaml"),
                ("Protocol", "APB", ""), ("Data Width", 32, ""), ("Address Width", m["address_width"], ""),
                ("Write Strobe", 4, ""), ("Asynchronous", 0, "the registers run on the clock of the APB port"),
                ("Register Event Sideband", m["event_sideband"], "one-cycle register events with their address"), (),
                ("Table - Register Definition",),
                ("REGISTER", "OFFSET", "BIT NAME", "FIELD WIDTH", "BIT TYPE", "RESET VALUE", "DESCRIPTION")):
        ws.append(row)
    for r in m["registers"]:
        ws.append((r["name"].lower(), f"0x{r['offset']:04X}", None, None, None, f"0x{reg_reset(r):X}", r["name"]))
        top = 31
        for f in sorted(r["fields"], key=lambda f: -f["lsb"]):
            if f["msb"] < top:
                ws.append((None, None, "reserved", f"[{top}:{f['msb'] + 1}]", "ro", "0x0", "Reserved: reads 0."))
            ws.append((None, None, f["name"], f"[{f['msb']}:{f['lsb']}]", CSR_TYPE[f["access"]], f"0x{f['reset']:X}",
                       f["name"]))
            top = f["lsb"] - 1
        if top >= 0:
            ws.append((None, None, "reserved", f"[{top}:0]", "ro", "0x0", "Reserved: reads 0."))
    wb.save(path)


def header(module, what):
    return (COPYRIGHT + "/*\n * Project      : ftel_dphy_rx\n * Author       : Ho Khanh Linh\n"
            f" * AI Flow      : {GEN_FLOW}\n * AI Flow Page : {FLOW_PAGE}\n * Date         : {DATE}\n"
            f" * Description  : {what}\n */\n`timescale 1ns/1ps\n")


def own(raw, head, sync):
    mark = "`timescale 1ns/1ps\n"
    if not raw.startswith("/*") or raw.find("*/\n" + mark) < 0:
        raise Fail("the output of the generator does not start with its header comment")
    body = re.sub(rf"\b{SYNC_RAW}\b", sync, raw[raw.find(mark) + len(mark):])
    return (head + body).rstrip("\n") + "\n"


def expected_ports(m):
    ports = {"i_clk_apb": ("input", 1), "i_rst_n_apb": ("input", 1), "i_clk_reg": ("input", 1),
             "i_rst_n_reg": ("input", 1), "i_apb_psel": ("input", 1), "i_apb_penable": ("input", 1),
             "i_apb_pwrite": ("input", 1), "i_apb_paddr": ("input", m["address_width"]),
             "i_apb_pwdata": ("input", 32), "i_apb_pstrb": ("input", 4), "i_apb_pprot": ("input", 3),
             "o_apb_pready": ("output", 1), "o_apb_pslverr": ("output", 1), "o_apb_prdata": ("output", 32),
             "i_protect_en": ("input", 1), "i_slverr_en": ("input", 1)}
    if m["event_sideband"]:
        ports.update({"o_reg_rd_en": ("output", 1), "o_reg_rd_addr": ("output", m["address_width"]),
                      "o_reg_wr_en": ("output", 1), "o_reg_wr_addr": ("output", m["address_width"])})
    for r in m["registers"]:
        for f in r["fields"]:
            n, w = f"{r['name'].lower()}_{f['name']}", f["msb"] - f["lsb"] + 1
            ports[f"i_{n}" if f["access"] == "RO" else f"o_{n}"] = ("input" if f["access"] == "RO" else "output", w)
            if f["access"] == "W1C":
                ports[f"i_hw_wdata_{n}"] = ("input", w)
                ports[f"i_hw_we_{n}"] = ("input", 1)
    return ports


def width_of(msb, m):
    for k, v in {"LPARA_ADDR_W": m["address_width"], "LPARA_DATA_W": 32, "LPARA_STRB_W": 4}.items():
        msb = msb.replace(k, str(v))
    if not re.fullmatch(r"[0-9+\-*/ ]+", msb):
        raise Fail(f"width expression {msb} not understood")
    return int(eval(msb)) + 1     # noqa: S307: digits and + - * / only, checked above


def check_csr(text, m, head):
    bad = []
    mod, sync = m["module"], m["module"] + "_sync"
    if not text.startswith(head + f"\nmodule {mod} #("):
        bad.append("the file does not start with the header of this repository followed by the module")
    for word in WORDS:
        if re.search(r"(?<!\w)" + re.escape(word), text[len(head):]):
            bad.append(f"'{word}' appears after the header: a word of the generator or of its header is left")
    if not re.search(r"parameter logic \[31:0\] PARA_ASYNCHRONOUS = 32'd0,", text):
        bad.append("PARA_ASYNCHRONOUS is not 0 by default")
    if f"\n      {sync} #(" not in text:
        bad.append(f"the synchronizer is not instantiated as {sync}")
    params = {k: int(v, 16) for k, v in re.findall(r"localparam logic \[31:0\] LPARA_(\w+)_OFFSET = 32'h([0-9a-fA-F]+)",
                                                   text)}
    want = {r["name"].upper(): r["offset"] for r in m["registers"]}
    for k in sorted(set(params) | set(want)):
        if params.get(k) != want.get(k):
            bad.append(f"offset of {k}: RTL {params.get(k)}, register map {want.get(k)}")
    ports = {}
    for d, msb, name in re.findall(r"^  (input|output) +(?:wire|logic) +(?:\[([^\]:]+):0\] +)?(\w+),?$", text, re.M):
        ports[name] = (d, width_of(msb, m) if msb else 1)
    exp = expected_ports(m)
    for k in sorted(set(ports) | set(exp)):
        if ports.get(k) != exp.get(k):
            bad.append(f"port {k}: RTL {ports.get(k)}, register map {exp.get(k)}")
    w1c = [f"{r['name'].lower()}_{f['name']}" for r in m["registers"] for f in r["fields"] if f["access"] == "W1C"]
    hw_first = [n for n in w1c if re.search(rf"  assign w_{n}_nxt = \(i_hw_we_{n}\) \? i_hw_wdata_{n}\n +: ", text)]
    if hw_first != w1c:
        bad.append(f"{len(hw_first)} of the {len(w1c)} W1C fields give the hardware the priority: "
                   f"{', '.join(sorted(set(w1c) - set(hw_first)))}")
    return bad


def generate(m, out=BUILD):
    tool = dot_env("FTEL_CSR_GEN")
    folder = tool if tool and os.path.isdir(tool) else os.path.dirname(tool or "")
    if not tool or not os.path.isdir(folder):
        raise Fail("FTEL_CSR_GEN must give the in-house APB register generator (its folder or its main script)")
    found = {}
    for f in sorted(os.listdir(folder)):
        p = os.path.join(folder, f)
        if f.endswith(".py") and os.path.isfile(p):
            found.setdefault(hashlib.sha256(open(p, "rb").read()).hexdigest(), p)
    for role, want in TOOL_SHA256.items():
        if want not in found:
            raise Fail(f"no Python file in the folder of FTEL_CSR_GEN has the pinned sha256 {want[:16]} of the "
                       f"{role} of the generator {TOOL_VERSION}")
    tool = found[TOOL_SHA256["main script"]]
    py = dot_env("FTEL_PYTHON") or sys.executable
    os.makedirs(out, exist_ok=True)
    book = os.path.join(out, f"{m['module']}.xlsx")
    xlsx(m, book)
    with open(os.path.join(out, "generator.log"), "w") as log:
        run = subprocess.run([py, "-E", "-s", tool, book, "CSR", "--out", out, "--project", "ftel_dphy_rx",
                              "--author", "Ho Khanh Linh"], cwd=out, stdout=log, stderr=subprocess.STDOUT)
    if run.returncode:
        raise Fail(f"the generator exited with {run.returncode}; see {os.path.join(out, 'generator.log')}")
    mod, sync = m["module"], m["module"] + "_sync"
    csr_head = header(mod, f"Register file of Block No. 8 (Table 6-1 of the HAS digital/doc/spec.md).\n"
                      f" *                GENERATED by verification/flow/csr_gen.py from digital/config/ftel_dphy_rx_regmap.yaml\n"
                      f" *                with the {GEN_FLOW.split(',')[0]}: do not edit by hand. One clock for the bus\n"
                      f" *                and the registers (PARA_ASYNCHRONOUS 0). In every W1C field the update of the\n"
                      f" *                hardware wins over the clear of the software in the same cycle (HAS 4.10);\n"
                      f" *                each sticky flag is a field of its own, so this holds per flag. o_reg_wr_en\n"
                      f" *                and o_reg_rd_en mark each register write and read, with its address.")
    sync_head = header(sync, f"Synchronizer of the register file {mod}: one bit, PARA_LEVELS stages.\n"
                       f" *                GENERATED by verification/flow/csr_gen.py: do not edit by hand. Not\n"
                       f" *                instantiated while PARA_ASYNCHRONOUS is 0.")
    csr = own(open(os.path.join(out, "RTL", f"{mod}.sv"), encoding="utf-8").read(), csr_head, sync)
    syn = own(open(os.path.join(out, "RTL", "models", f"{SYNC_RAW}.sv"), encoding="utf-8").read(), sync_head, sync)
    bad = check_csr(csr, m, csr_head)
    for word in WORDS:
        if re.search(r"(?<!\w)" + re.escape(word), syn[len(sync_head):]):
            bad.append(f"'{word}' appears after the header of {sync}.sv")
    paths = {os.path.join(out, f"{mod}.sv"): csr, os.path.join(out, f"{sync}.sv"): syn}
    for p, t in paths.items():
        open(p, "w", encoding="utf-8").write(t)
    return bad, csr, csr_head, list(paths)


def selftest():
    ok = True

    def expect(what, cond):
        nonlocal ok
        print(f"  {'ok  ' if cond else 'FAIL'} {what}")
        ok &= bool(cond)

    raw = yaml.safe_load(open(REGMAP, encoding="utf-8"))
    doc = flow_spec.Doc(os.path.join(RX, "digital", "doc"))
    m = load_map(doc=raw)
    bad, notes = check_has(m, doc)
    expect("the register map of the repository matches Tables 6-1 and 6-2", not bad)

    def planted(what, edit, want):
        r = copy.deepcopy(raw)
        edit(r)
        try:
            b, _ = check_has(load_map(doc=r), doc)
        except Fail as e:
            b = [str(e)]
        expect(what, any(want in x for x in b))

    reg = lambda r, n: next(x for x in r["registers"] if x["name"] == n)
    planted("an offset moved is caught", lambda r: reg(r, "CFG_TINIT").update(offset=0x0C), "CFG_TINIT: offset")
    planted("a reset changed is caught", lambda r: reg(r, "CFG_HS_SETTLE")["fields"][0].update(reset=0x14),
            "CFG_HS_SETTLE: reset")
    planted("an access changed is caught", lambda r: reg(r, "STS_STICKY")["fields"][6].update(access="RW"),
            "STS_STICKY: access")
    planted("a field moved is caught", lambda r: reg(r, "STS_STATE")["fields"][4].update(bits="28:24"),
            "dl_state_3: bits")
    planted("a register left out is caught", lambda r: r["registers"].remove(reg(r, "CNT_CL_ABORT")),
            "CNT_CL_ABORT: in Table 6-1, not in")
    planted("overlapping fields are caught", lambda r: reg(r, "CFG_LANE")["fields"][1].update(bits="8:7"), "overlaps")
    planted("a per_bit group moved is caught", lambda r: reg(r, "STS_STICKY")["fields"][5].update(bits="28:25"),
            "STS_STICKY.esc_timeout: bits")
    planted("a W1C field of several bits without per_bit is refused",
            lambda r: reg(r, "STS_STICKY")["fields"][0].pop("per_bit"), "mark it per_bit")
    spec = doc.spec.replace("| 0x08 | `CFG_TINIT` | RW | 0x0000_4E20 |", "| 0x08 | `CFG_TINIT` | RW | 0x0000_4E21 |")
    d2 = copy.copy(doc)
    d2.spec = spec
    b, _ = check_has(m, d2)
    expect("a reset changed in the HAS is caught", spec != doc.spec and any("CFG_TINIT: reset" in x for x in b))
    try:
        with tempfile.TemporaryDirectory() as t:
            bad, csr, head, _ = generate(m, t)
            expect("the generated register file passes its checks", not bad)
            for what, text, want in (
                    ("the hardware priority removed from a W1C field is caught",
                     csr.replace("  assign w_sts_sticky_cl_abort_nxt = (i_hw_we_sts_sticky_cl_abort) ? "
                                 "i_hw_wdata_sts_sticky_cl_abort\n", "  assign w_sts_sticky_cl_abort_nxt = (1'b0) ? "
                                 "i_hw_wdata_sts_sticky_cl_abort\n"), "W1C fields"),
                    ("a moved offset in the RTL is caught", csr.replace("LPARA_CFG_TINIT_OFFSET = 32'h0008",
                                                                       "LPARA_CFG_TINIT_OFFSET = 32'h0009"), "offset of CFG_TINIT"),
                    ("a word of the generator left after the header is caught", csr + "// Generator\n", "Generator"),
                    ("a register event port missing in the RTL is caught",
                     re.sub(r"(output logic +)o_reg_wr_en,", r"\1o_reg_wx_en,", csr, count=1), "port o_reg_wr_en")):
                b = check_csr(text, m, head)
                expect(what, text != csr and any(want in x for x in b))
            # The generator with one byte added to its protocol module, in a copy of its Python files
            tool = dot_env("FTEL_CSR_GEN")
            folder = tool if os.path.isdir(tool) else os.path.dirname(tool)
            bent = os.path.join(t, "bent")
            os.makedirs(bent)
            for f in os.listdir(folder):
                if f.endswith(".py"):
                    s = open(os.path.join(folder, f), "rb").read()
                    extra = b"\n" if hashlib.sha256(s).hexdigest() == TOOL_SHA256["protocol module"] else b""
                    open(os.path.join(bent, f), "wb").write(s + extra)
            old = os.environ.get("FTEL_CSR_GEN")
            os.environ["FTEL_CSR_GEN"] = bent
            try:
                generate(m, os.path.join(t, "bent_out"))
                caught = False
            except Fail as e:
                caught = "protocol module" in str(e)
            finally:
                if old is None:
                    os.environ.pop("FTEL_CSR_GEN")
                else:
                    os.environ["FTEL_CSR_GEN"] = old
            expect("a generator that differs from the pinned version is refused", caught)
    except Fail as e:
        print(f"  N/A  generated-file cases: {e}")
    print(f"SELFTEST: {'PASS' if ok else 'FAIL'}")
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", nargs="?", choices=["selftest"])
    ap.add_argument("--check", action="store_true", help="the register map against the HAS only")
    a = ap.parse_args()
    if a.mode == "selftest":
        sys.exit(0 if selftest() else 1)
    try:
        m = load_map()
        bad, notes = check_has(m, flow_spec.Doc(os.path.join(RX, "digital", "doc")))
    except (Fail, flow_spec.Fail) as e:
        print(f"FAIL {e}")
        sys.exit(1)
    nf = sum(len(r["fields"]) for r in m["registers"])
    for n in notes:
        print(f"NOTE {n}")
    for b in bad:
        print(f"FAIL {b}")
    print(f"csr_gen: register map {len(m['registers'])} registers, {nf} fields against Tables 6-1 and 6-2: "
          f"{'PASS' if not bad else 'FAIL'}")
    if bad or a.check:
        sys.exit(1 if bad else 0)
    try:
        bad, _, _, paths = generate(m)
    except Fail as e:
        print(f"FAIL {e}")
        sys.exit(2)
    for b in bad:
        print(f"FAIL {b}")
    print(f"csr_gen: generator {TOOL_VERSION} wrote {', '.join(os.path.relpath(p, RX) for p in paths)}: "
          f"{'PASS' if not bad else 'FAIL'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
