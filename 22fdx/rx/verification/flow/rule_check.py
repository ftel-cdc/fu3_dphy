#!/usr/bin/env python3
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Origin          : the flow kit of the reference IP of the in-house RTL flow, copied on 2026-11-28 by
#                   Ho Khanh Linh (linhhk26@fpt.com). The logic is that of the source: lock.py proves it and
#                   LOCK.json records the source (kind copy: names and comments only; kind adapted: the
#                   recorded changes only).
#-------------------------------------------------------------------------------
"""Rule check of the RTL of one unit: the rules of the RTL design rule file (v2) that VCS lint does not check.

Usage: python3 -I verification/flow/rule_check.py <design root>
Reads <design root>/src/rtl/*.sv; the top is the last file of <design root>/src/rtl/filelist.f. Prints one line per
finding and a total, "rule_check: N files, M findings"; exit code 1 when there is a finding. Phase 5 uses it for the
requirement of the design rules: "0 findings" is the pass. The header is checked by its field names only, so that the
RTL of the design root and the RTL imported into digital/logical/ or top/logical/ (copyright on top, flow fields
rewritten) both pass. A header line (CMT-05) is a line inside a block comment that starts with *: a line of code may
start with the operator *. ENM-06 (the FSM state in its own always_ff) is judged on the left-hand sides of the
non-blocking assignments: a block that writes a reg_fsm_ register and another register, or a reg_fsm_ register written
in two blocks, is a finding; a block that only reads the state is not. Positive control (verification/flow/
inspect_rtl.py, at every inspection): a casex, an initial and three ENM-06 cases planted in a copy.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
rtl = root / "src/rtl"
files = sorted(rtl.glob("*.sv"))
flist = rtl / "filelist.f"
top = Path(flist.read_text().split()[-1]).stem if flist.is_file() else ""
findings = []
# A non-blocking write: a name that starts a statement (line start, after ;, a case label, if (...), begin or else),
# any number of indexes or ranges (one level of nesting), then <=. A <= inside a condition is a comparison.
IDX = r"\[(?:[^\[\]]|\[[^\[\]]*\])*\]"
LHS = re.compile(rf"(?:^|[;:)]|\bbegin\b|\belse\b)\s*(\w+)\s*(?:{IDX}\s*)*<=", re.M)


def find(f, n, rule, text):
    findings.append(f"{f.name}:{n}: {rule}: {text}")


def ff_blocks(code):
    """(label, line, body) of every labelled always_ff block; its end is found by the depth of begin and end."""
    out = []
    for m in re.finditer(r"\balways_ff\b[^\n]*?\bbegin\s*:\s*(\w+)", code):
        depth = 1
        for w in re.finditer(r"\b(begin|end)\b", code[m.end():]):
            depth += 1 if w.group(1) == "begin" else -1
            if depth == 0:
                out.append((m.group(1), code.count("\n", 0, m.start()) + 1, code[m.end():m.end() + w.start()]))
                break
    return out


PROHIBITED = [
    (r"\balways\s*@", "P6 plain always"), (r"\binitial\b", "P2 initial"), (r"\bcasex\b", "P3 casex"),
    (r"#\s*\d", "P1 delay"), (r"\bdefparam\b", "P4 defparam"), (r"\balways_latch\b", "P7 latch"),
    (r"\binteger\b", "P20 integer"), (r"\breg\s", "P20 reg type"), (r"\bsigned\b|\$signed", "P22 signed"),
    (r"`define|`undef", "P12 define"), (r"\bpackage\b|\bimport\b|\binterface\b", "P11"),
    (r"\.\*", "P13 .*"), (r"\$display|\$random|\$urandom|\$finish", "P14 tb task"),
    (r"translate_off|synthesis\s+off|full_case|parallel_case", "P25 pragma"),
    (r"\bforce\b|\brelease\b|\bfork\b|\bwait\b|\bdisable\b", "P26"),
    (r"\breal\b|\bstring\b|\bevent\b|\bclass\b", "P27"), (r"'z|1'bz", "P24 tri-state"),
    (r"\[\s*0\s*:\s*0\s*\]", "P30 one-bit range"), (r"\b(bit|byte|shortint|longint)\b", "P21 2-state"),
    (r"`default_nettype", "TYP-03"),
]
HEADER = [r"Project\s+:\s*ftel_dphy_rx", r"Author\s+:\s*\S", r"AI Flow\s+:\s*\S", r"AI Flow Page\s+:\s*\S",
          r"Date\s+:\s*\d{4}-\d{2}-\d{2}", r"Description\s+:"]

for f in files:
    text = f.read_text()
    lines = text.split("\n")
    # FIL-01 header fields (within the first 30 lines, after a copyright block), HIE-01 one module = file name
    head = "\n".join(lines[:30])
    for h in HEADER:
        if not re.search(h, head):
            find(f, 1, "FIL-01", f"missing header field '{h.split(chr(92))[0]}'")
    mods = re.findall(r"^module\s+(\w+)", text, re.M)
    if mods != [f.stem]:
        find(f, 1, "HIE-01", f"modules {mods}")
    if "`timescale 1ns/1ps" not in text:
        find(f, 1, "FIL template", "no timescale")
    code_wo_comments = []
    in_block = False
    for n, line in enumerate(lines, 1):
        if "\t" in line:
            find(f, n, "P29", "tab")
        if "//" in line and len(line) > 100:
            find(f, n, "CMT-05", f"comment line of {len(line)} characters")
        if in_block and line.lstrip().startswith("*") and len(line) > 100:   # a line of code may start with *
            find(f, n, "CMT-05", f"header line of {len(line)} characters")
        code = line.split("//")[0]
        # the text of a block comment is not code (the AUTO_TEMPLATE of an Emacs template, inline /*AUTOINST*/)
        if in_block:
            code, in_block = (code.split("*/", 1)[1], False) if "*/" in code else ("", True)
        while "/*" in code:
            head, rest = code.split("/*", 1)
            code, in_block = (head + rest.split("*/", 1)[1], in_block) if "*/" in rest else (head, True)
        if code.lstrip().startswith("*") or code.lstrip().startswith("/*"):
            code = ""
        code_wo_comments.append(code)
        for pat, rule in PROHIBITED:
            if re.search(pat, code):
                if rule == "P20 reg type" and "reg_" in code and not re.search(r"\breg\s", code.replace("reg_", "")):
                    continue
                find(f, n, rule, line.strip())
        # wire only as input port type (P20)
        if re.search(r"\bwire\b", code) and not re.search(r"^\s*input\s+wire\b", code):
            find(f, n, "P20 wire", line.strip())
    code = "\n".join(code_wo_comments)
    # NAM-07 names of at most 30 characters, and prefixes of the declared names
    decl_names = set()
    for m in re.finditer(r"^\s*(?:input\s+wire|output\s+logic)\s*(?:\[[^\]]*\])?\s*(\w+)", code, re.M):
        decl_names.add(("port", m.group(1)))
    for m in re.finditer(r"^\s*(?:logic|ctrl_state_type_def)\s*(?:\[[^\]]*\])?\s*(\w+)\s*;", code, re.M):
        decl_names.add(("signal", m.group(1)))
    for m in re.finditer(r"localparam\s+logic\s*(?:\[[^\]]*\])?\s*(\w+)", code):
        decl_names.add(("localparam", m.group(1)))
    for m in re.finditer(r"begin\s*:\s*(\w+)", code):
        decl_names.add(("label", m.group(1)))
    for m in re.finditer(r"^\s*m_\w+\s+(u_\w+)\s*\(", code, re.M):
        decl_names.add(("instance", m.group(1)))
    for m in re.finditer(r"\b(ENUM_\w+)\s*=", code):
        decl_names.add(("enum", m.group(1)))
    for kind, name in sorted(decl_names):
        if len(name) > 30:
            find(f, 0, "NAM-07", f"{kind} {name} has {len(name)} characters")
        ok = {"port": r"^(i|o)_", "signal": r"^(reg|w)_", "localparam": r"^LPARA_[A-Z0-9_]+$",
              "label": r"^(p_com|p_ff|gen)_", "instance": r"^u_", "enum": r"^ENUM_[A-Z0-9_]+$"}[kind]
        if not re.search(ok, name):
            find(f, 0, "naming", f"{kind} {name}")
        if f.stem != top or kind != "localparam":
            # TYP-06: an internal signal or localparam that nothing uses (ports exempt; the top may document constants)
            if kind in ("signal", "localparam") and len(re.findall(r"\b" + name + r"\b", code)) < 2:
                find(f, 0, "TYP-06", f"{kind} {name} declared and not used")
    # COM-01 / SEQ: every always block is labelled; FSM state in its own always_ff (ENM-06), from the registers
    # each block writes: reading the state elsewhere is allowed
    for n, line in enumerate(code_wo_comments, 1):
        if re.search(r"\balways_(comb|ff)\b", line) and not re.search(r"begin\s*:\s*p_(com|ff)_", line):
            find(f, n, "label", line.strip())
    state_writers = {}
    for name, n, body in ff_blocks(code):
        written = set(LHS.findall(body))
        state = sorted(r for r in written if r.startswith("reg_fsm_"))
        for r in state:
            state_writers.setdefault(r, []).append(name)
        if state and len(written) > 1:
            find(f, n, "ENM-06", f"{name} holds more than the FSM state: writes {state} with "
                                 f"{sorted(written - set(state))}")
    for r, names in sorted(state_writers.items()):
        if len(names) > 1:
            find(f, 0, "ENM-06", f"{r} written in {len(names)} blocks {names}")
    # COM-03 every case has a default; COM-04 no 'x default
    n_case = len(re.findall(r"\bcasez?\s*\(", code))
    n_default = len(re.findall(r"\bdefault\s*:", code))
    if n_case != n_default:
        find(f, 0, "COM-03", f"{n_case} case statements, {n_default} defaults")
    if re.search(r"'x", code):
        find(f, 0, "COM-04", "'x value")
    # COM-08: if followed by two or more else if in one chain
    for n, line in enumerate(code_wo_comments, 1):
        if re.match(r"\s*else if\b", line):
            ind = len(line) - len(line.lstrip())
            for nxt in code_wo_comments[n:n + 40]:
                if nxt.strip() == "":
                    continue
                nind = len(nxt) - len(nxt.lstrip())
                if nind < ind:
                    break
                if nind == ind:
                    if re.match(r"\s*else if\b", nxt):
                        find(f, n, "COM-08", "if with two or more else if")
                        break
                    if not re.match(r"\s*(end\b|else\b)", nxt):
                        break
    # FIL-04: no statement on the same line as if (...) or else, without begin (a named begin, HIE-04, is a begin)
    for n, line in enumerate(code_wo_comments, 1):
        s = line.strip()
        if re.match(r"(else\s+)?if\s*\(", s) and not re.search(r"\bbegin(\s*:\s*\w+)?$", s):
            depth, i = 0, s.index("(")
            for j in range(i, len(s)):
                depth += {"(": 1, ")": -1}.get(s[j], 0)
                if depth == 0:
                    break
            if s[j + 1:].strip() not in ("",):
                find(f, n, "FIL-04", s)
        if re.match(r"else\b", s) and not re.match(r"else\s+if\b", s) and s not in ("else", "else begin"):
            find(f, n, "FIL-04", s)
    # FIL-05 port alignment: direction, type, width and name columns
    m = re.search(r"\)\s*\(\n(.*?)\n\);", code, re.S) or re.search(r"module\s+\w+\s*\(\n(.*?)\n\);", code, re.S)
    if m:
        ports = [l for l in m.group(1).split("\n") if re.match(r"\s*(input|output)\b", l)]
        dirs = [l.split()[0] for l in ports]
        dw = max(len(d) for d in dirs) + 1
        tw = max(len("wire" if d == "input" else "logic") for d in dirs) + 1
        widths = [re.search(r"(\[[^\]]*\])", l).group(1) if "[" in l else "" for l in ports]
        ww = max(len(w) for w in widths) + 1
        for l, d, w in zip(ports, dirs, widths):
            name = re.search(r"(\w+),?\s*$", l).group(1)
            expect = "  " + d.ljust(dw) + ("wire" if d == "input" else "logic").ljust(tw) + w.ljust(ww) + name
            if l.rstrip().rstrip(",") != expect:
                find(f, 0, "FIL-05", f"'{l.rstrip()}' expected '{expect}'")
    else:
        find(f, 0, "FIL-05", "port list not found")

for x in findings:
    print(x)
print(f"rule_check: {len(files)} files, {len(findings)} findings")
sys.exit(1 if findings else 0)
