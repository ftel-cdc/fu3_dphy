#!/usr/bin/env python3
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Author          : Ho Khanh Linh
# Email           : linhhk26@fpt.com
# Created Date    : 2026-12-04
# Description     : Probe of step P5.3 of verification/PLAN_P5_CORE.md: the port tables of the digital HAS
#                   (Tables 5-5 to 5-10) against the RTL of the receiver core, read only.
#-------------------------------------------------------------------------------
"""The port tables of the receiver core in the digital HAS against the RTL (step P5.3 of PLAN_P5_CORE.md).

For each unit verified in place (Blocks No. 1, 2, 3, 4, 6, 7), read only:
  1. ports: the rows of its table, read by the parser of verification/flow/flow_spec.py (the names the flow
     derives: prefix of the direction added), equal the ports of its top module in digital/logical/ by name,
     direction and width, typed ports included (enum and packed struct of the packages), at 1, 2 and 4 lanes and
     the other parameters at their defaults;
  2. other ends: each "No.N `port`" of the column From / to is a port of the module of Block No. N on the same net
     of m_ftel_dphy_rx.sv, the core top; each "PPI", "AFE" or "No.8" end is a port of the core top on that net.
The tables come from the RTL (names, directions, widths, clocks, wiring): this probe proves that they were copied
right. It is no part of the verification of a block, which reads the HAS and never the RTL.

Usage: has_ports.py            exit 0 when every check passes, 1 when one fails
       has_ports.py selftest   three faults planted in a copy of the HAS (a width, a direction, an other end),
                               each must be caught
"""
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FLOW = os.path.dirname(HERE)
RX = os.path.dirname(os.path.dirname(FLOW))
LOGICAL = os.path.join(RX, "digital", "logical")
sys.path.insert(0, FLOW)
import flow_spec                                       # noqa: E402

UNITS = {"afe_adapter": ("1", "Table 5-5"), "cl_ctrl": ("2", "Table 5-6"), "dl_ctrl": ("3", "Table 5-7"),
         "hs_datapath": ("4", "Table 5-8"), "timing_init": ("6", "Table 5-9"), "ppi_out": ("7", "Table 5-10")}
BLOCK_OF = {v[0]: k for k, v in UNITS.items()}
LANES = (1, 2, 4)


def strip(text):
    return re.sub(r"/\*.*?\*/", "", re.sub(r"//[^\n]*", "", text), flags=re.S)


def package_env():
    """Integer constants and type widths of the two packages."""
    env, types = {}, {}
    for name in ("ftel_dphy_rx_config_pkg.sv", "ftel_dphy_rx_pkg.sv"):
        t = strip(open(os.path.join(LOGICAL, name), encoding="utf-8").read())
        for n, v in re.findall(r"localparam\s+int\s+(?:unsigned\s+)?(\w+)\s*=\s*([^;]+);", t):
            env[n] = evaluate(v, env)
        for body, n in re.findall(r"typedef\s+enum\s+logic\s*(\[[^\]]+\])[^{]*\{[^}]*\}\s*(\w+)\s*;", t):
            types[n] = dims(body, env)
        for body, n in re.findall(r"typedef\s+struct\s+packed\s*\{([^}]*)\}\s*(\w+)\s*;", t):
            types[n] = sum(dims(d, env) if d else 1 for d in re.findall(r"logic\s*((?:\[[^\]]+\])*)\s*\w+\s*;", body))
    return env, types


def evaluate(expr, env):
    e = re.sub(r"\b\w+::", "", expr.strip())
    e = re.sub(r"\$clog2\(", "clog2(", e)
    return int(eval(e, {"__builtins__": {}}, dict(env, clog2=lambda n: max(1, (int(n) - 1).bit_length()),
                                                    f_lane_sel_w=lambda n: 1 if n <= 1 else (int(n) - 1).bit_length())))


def dims(text, env):
    """Bits of packed dimensions such as [A-1:0][1:0]."""
    bits = 1
    for hi, lo in re.findall(r"\[([^:\]]+):([^\]]+)\]", text):
        bits *= abs(evaluate(hi, env) - evaluate(lo, env)) + 1
    return bits


def rtl_ports(unit, lanes, env, types):
    t = strip(open(os.path.join(LOGICAL, f"m_ftel_dphy_rx_{unit}.sv"), encoding="utf-8").read())
    head = t[t.index(f"module m_ftel_dphy_rx_{unit}"):]
    head = head[:head.index(");")]
    local = dict(env)
    for n, v in re.findall(r"parameter\s+(?:int\s+)?(\w+)\s*=\s*([^,\n)]+)", head):
        local[n] = evaluate(v, local)
    if "PARA_NUM_LANES" in local:
        local["PARA_NUM_LANES"] = lanes
    out = {}
    for d, ty, w, n in re.findall(r"\b(input|output)\s+(\w+)\s*((?:\[[^\]]*\]\s*)*)(\w+)\s*(?=[,\n])", head):
        base = types.get(ty, 1)
        out[n] = (d, base * (dims(w, local) if w.strip() else 1))
    return out, local


def table_ports(doc, name, lanes, local):
    env = dict(local, PARA_NUM_LANES=lanes, PARA_LANE_SEL_W=1 if lanes <= 2 else 2)
    out, ends = {}, {}
    _, head, rows = flow_spec.table(doc, name)
    col = flow_spec.cells(head[0]).index("From / to")
    for pin, d, w, row in flow_spec.pin_rows(doc, name):
        port = flow_spec.port_of(pin, d)
        out[port] = ({"in": "input", "out": "output"}[d], evaluate(w.replace("×", "*"), env))
        ends[port] = (d, flow_spec.cells(row)[col], flow_spec.cells(row)[0])
    return out, ends


def instances():
    """{block number: {port: net}} of the core top, and {top port: net} (assigns followed)."""
    t = strip(open(os.path.join(LOGICAL, "m_ftel_dphy_rx.sv"), encoding="utf-8").read())
    conn = {}
    for unit, (no, _) in UNITS.items():
        m = re.search(rf"m_ftel_dphy_rx_{unit}\b(?:\s*#\s*\((?:[^()]|\([^()]*\))*\))?\s*\w+\s*\((.*?)\);", t, re.S)
        conn[no] = {p: re.sub(r"\[\w+\]$", "", n.strip()) for p, n in re.findall(r"\.(\w+)\s*\(([^()]*)\)", m.group(1))}
    alias = {a: b.strip() for a, b in re.findall(r"assign\s+(\w+)\s*=\s*(\w+)\s*;", t)}
    return conn, alias


def other_ends(cell, first):
    """(block or side, port names) of the column From / to; a bare 'No.N' takes the names of the row."""
    out, side = [], None
    for part in re.split(r",\s*(?=No\.|PPI|AFE)", cell):
        part = part.strip()
        m = re.match(r"(No\.\d|PPI|AFE)\s*(.*)", part)
        if not m:
            continue
        side, rest = m.group(1), m.group(2)
        names = re.findall(r"`(\w+)`", rest)
        out.append((side, names))
    return out


def check(doc_dir, quiet=False):
    env, types = package_env()
    doc = flow_spec.Doc(doc_dir)
    conn, alias = instances()
    bad, n_ports, n_ends = [], 0, 0
    for unit, (no, name) in UNITS.items():
        for lanes in LANES:
            rtl, local = rtl_ports(unit, lanes, env, types)
            tab, ends = table_ports(doc, name, lanes, local)
            diff = sorted(set(rtl.items()) ^ set(tab.items()))
            if diff:
                bad.append(f"{unit} at {lanes} lane(s): {name} and the RTL differ: {diff}")
        n_ports += len(rtl)
        nets = conn[no]
        top_nets = {v: k for k, v in alias.items()}
        for port, (d, cell, names_cell) in ends.items():
            row_names = re.findall(r"`(\w+)`", names_cell)
            pin = port[2:]
            k = row_names.index(pin) if pin in row_names else 0
            net = nets.get(port)
            if net is None:
                bad.append(f"{unit}.{port}: not connected in the core top")
                continue
            sides = other_ends(cell, row_names)
            if len(row_names) > 1 and len(sides) == len(row_names) and all(len(n) == 1 for _, n in sides):
                sides = [sides[k]]                # one end per signal of the row, in the order of the row
            for side, names in sides:
                other = names[k] if len(names) > 1 else (names[0] if names else pin)
                n_ends += 1
                if side.startswith("No."):
                    b = side[3:]
                    if b == "8" or b not in conn:     # Block No. 8: a port of the core top (wrapper)
                        want = {f"i_{other}", f"o_{other}"}
                        ok = net in want or top_nets.get(net) in want or (other.startswith("cfg_") and
                                                                           net in ("i_cfg_timing", "i_cfg_lane_map",
                                                                                   "i_cfg_lane_pol"))
                        ok = ok or (net.startswith("w_") and any(alias.get(w) == net for w in want))
                    else:
                        cand = [p for p, n in conn[b].items() if n == net]
                        ok = any(c[2:] == other for c in cand)
                else:
                    want = re.sub(r"_x$", "", other)
                    ok = net in (f"i_{want}", f"o_{want}") or (side == "AFE" and net == "i_afe_cl_hs_clk"
                                                                and other == "afe_cl_hs_clk")
                    ok = ok or (side == "PPI" and net in (f"i_{want}", f"o_{want}"))
                if not ok:
                    bad.append(f"{unit}.{port} (net {net}): the other end {side} `{other}` is not on that net")
    if not quiet:
        for b in bad:
            print(f"FAIL {b}")
        print(f"has_ports: {len(UNITS)} tables, {n_ports} ports at {len(LANES)} lane counts, {n_ends} other ends: "
              f"{'PASS' if not bad else 'FAIL'}")
    return bad


PLANTED = (
    ("a width", "| `cfg_clk_settle_cyc` | In | 8 | `core_clk` | No.6", "| `cfg_clk_settle_cyc` | In | 7 | `core_clk` | No.6",
     "cl_ctrl at"),
    ("a direction", "| `init_done` | In | 1 | `core_clk` | No.6 `cl_init_done`",
     "| `init_done` | Out | 1 | `core_clk` | No.6 `cl_init_done`", "cl_ctrl at"),
    ("an other end", "| `en` | In | 1 | `core_clk` | No.6 `cl_en`", "| `en` | In | 1 | `core_clk` | No.6 `dl_en`",
     "cl_ctrl.i_en"),
)


def selftest():
    ok = True
    src = os.path.join(RX, "digital", "doc")
    with tempfile.TemporaryDirectory() as t:
        for what, old, new, where in PLANTED:
            d = os.path.join(t, what.replace(" ", "_"))
            shutil.copytree(src, d, ignore=shutil.ignore_patterns("_docx_build", "*.docx", "*.png"))
            spec = os.path.join(d, "spec.md")
            text = open(spec, encoding="utf-8").read()
            planted = text.count(old) == 1
            open(spec, "w", encoding="utf-8").write(text.replace(old, new))
            bad = check(d, quiet=True) if planted else []
            caught = planted and any(b.startswith(where) for b in bad)
            print(f"  {'ok  ' if caught else 'FAIL'} planted {what} in Table 5-6 is caught"
                  + ("" if planted else " (the planted text is not found once in the HAS)"))
            ok &= caught
    clean = not check(src, quiet=True)
    print(f"  {'ok  ' if clean else 'FAIL'} the HAS as it is passes")
    print(f"SELFTEST: {'PASS' if ok and clean else 'FAIL'}")
    return ok and clean


def main():
    if sys.argv[1:] == ["selftest"]:
        sys.exit(0 if selftest() else 1)
    sys.exit(1 if check(os.path.join(RX, "digital", "doc")) else 0)


if __name__ == "__main__":
    main()
