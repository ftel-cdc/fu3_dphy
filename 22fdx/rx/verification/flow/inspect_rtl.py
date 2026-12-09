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
"""Inspection evidence of Gate 5 for the requirements that the ports cannot show (contract disposition).

Shared tool of verification/flow/ for every unit, copied from the kit of the reference IP of the flow (LOCK.json).
Every check is mechanical on the text of src/rtl, the lint results of the RTL branch, the vector manifest and the
sources of the bench; nothing is judged by eye. unit.json, key "inspection", maps each requirement to the names of the
checks below; a check that only one unit needs stays in a script of that unit ("unit_script": its path and the
requirements taken from it, called with --root, --model-repo and --out). A part that cannot be checked here is listed
under not_verified, never counted as a pass.

outputs_registered (RULE_DELTA RD-20 0.8, P5.4): a port passes when it is written by a non-blocking assignment in an
always_ff of its module (labelled or not), or assigned from a bare name, with constant bit or part selects only, that
is written that way, or connected by name to an output of a child that passes the same rule; anything else fails with
the expression quoted. The optional key "registered_ports" {REQ: [ports]} limits the check of a requirement to the
ports a sentence of the HAS demands a register for; every output named in no list must be named, with its reason, in
not_verified of a requirement that uses the check. Without the key every output of the top is checked. The ports of
the top may be typed by a typedef (enum or packed struct) of the packages in src/reuse/ (RD-20), and their ranges may
call a constant function of those packages whose body is one return statement, with the conditional operator ?:.

The parser reads a non-blocking write with any number of indexes (reg_buf[sel][idx] <= ...), declarations with
several packed dimensions and with unpacked dimensions (arrays), and counts the flip-flops of every instance under
the top with the parameters it is given, times the trip count of the generate loops around it.

Positive control: every run plants one defect per family of checks into a copy of the RTL held in memory (and on
disk for the rule check) and records in _positive_control whether the checks catch it; one defect not caught makes
the run fail. One row is a control the other way ("expect": "no finding"): a block that only reads the FSM state
must not be reported by ENM-06; its "caught" is true when the rule check stays silent on it.

Usage: inspect_rtl.py --root DESIGN_ROOT --unit unit.json --model-repo DPHY_RX_ROOT --out work/inspection.json
       inspect_rtl.py selftest       cases on modules written by the selftest (no RTL of the IP)
Exit status: 0 = written (a requirement may still fail: see its "pass"), 1 = a planted defect was not caught,
2 = unit.json names an unknown check or has a malformed registered_ports.
"""
import argparse
import glob
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import unit as unit_json   # noqa: E402  (verification/flow/unit.py)

RULE_CHECK = os.path.join(HERE, "rule_check.py")


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


CONST_GLOBALS = {"clog2": lambda x: max(1, math.ceil(math.log2(x)))}


def conditional(v):
    """Python text of the conditional operator a ? b : c (right associative, also inside parentheses) as
    (b if a else c); a ? without its : raises ValueError, so the expression stays unresolved (P5.4)."""
    v, depth, q = v.strip(), 0, None
    for i, ch in enumerate(v):
        depth += (ch in "([{") - (ch in ")]}")
        if ch == "?" and depth == 0:
            q = i
            break
    if q is None:                                  # no top-level ?: look inside the top-level parentheses
        out, depth, start = [], 0, 0
        for i, ch in enumerate(v):
            if ch == "(" and depth == 0:
                out.append(v[start:i + 1])
                start = i + 1
            depth += (ch in "([{") - (ch in ")]}")
            if ch == ")" and depth == 0:
                out.append(conditional(v[start:i]) + ")")
                start = i + 1
        return "".join(out) + v[start:]
    depth, nest = 0, 0
    for j in range(q + 1, len(v)):
        depth += (v[j] in "([{") - (v[j] in ")]}")
        if depth == 0 and v[j] == "?":
            nest += 1
        elif depth == 0 and v[j] == ":":
            if nest == 0:
                return (f"(({conditional(v[q + 1:j])}) if ({conditional(v[:q])}) "
                        f"else ({conditional(v[j + 1:])}))")
            nest -= 1
    raise ValueError(f"? without : in {v}")


def py_expr(expr):
    """Python text of a constant expression of the RTL: package scope dropped, sized literals as integers, $clog2,
    the conditional operator ?: (P5.4). Any other operator Python does not read (&&, ||, !) raises at eval."""
    v = re.sub(r"\b\w+::", "", expr.strip())           # a package scope pkg::NAME (RD-20): NAME of d
    v = re.sub(r"\d+'d(\d+)", r"\1", v)
    v = re.sub(r"\d+'b([01_]+)", lambda x: str(int(x.group(1).replace("_", ""), 2)), v)
    v = re.sub(r"\d+'h([0-9a-fA-F_]+)", lambda x: str(int(x.group(1).replace("_", ""), 16)), v)
    return conditional(v.replace("$clog2", "clog2"))


def const(expr, d):
    """Integer of a constant expression of the RTL: sized literals, $clog2, ?:, names of d (localparams, parameters,
    and the constant functions of the packages, P5.4)."""
    return int(eval(py_expr(expr), CONST_GLOBALS, dict(d)))


FUNC = re.compile(r"\bfunction\s+(?:automatic\s+)?(?:(?:int\s+unsigned|int|integer|logic|bit)\s*(?:\[[^\]]*\]\s*)?)?"
                  r"(\w+)\s*\(([^)]*)\)\s*;\s*return\s+([^;]+);\s*endfunction")


def sv_functions(t, env):
    """{name: callable} of the constant functions of a package text whose body is one return statement (P5.4): the
    core sizes a port with one (f_lane_sel_w of Block No. 1). The body sees its arguments and env, the dict the
    caller fills with the constants of the packages. A function of any other form is left out, so an expression that
    calls it stays unresolved."""
    out = {}
    for m in FUNC.finditer(t):
        args = [a.split()[-1] for a in m.group(2).split(",") if a.strip()]
        body = py_expr(m.group(3))
        out[m.group(1)] = (lambda args, body: lambda *v: int(eval(body, CONST_GLOBALS, {**env, **dict(zip(args, v))})))(
            args, body)
    return out


def lp_values(t, over=None, base=None):
    """{name: value} of the localparams and parameters of a module; over: parameters given by an instance; base: the
    constants of the packages (RD-20). A value may be typed logic, bit, int, int unsigned or integer (R7 of the IP)."""
    over = over or {}
    d = dict(base or {})
    for m in re.finditer(r"(?:localparam|parameter)\s+(?:(?:int\s+unsigned|int|integer|logic|bit)\s*)?"
                         r"(?:\[[^\]]*\]\s*)?(\w+)\s*=\s*([^,;\n]+)", t):
        if m.group(1) in over:
            d[m.group(1)] = over[m.group(1)]
            continue
        try:
            d[m.group(1)] = const(m.group(2), d)
        except Exception:
            pass
    return d


def package_values(root):
    """{name: value} of the localparams of the packages that src/rtl/filelist.f of the root names in src/reuse/, in
    that order, with their constant functions as callables (sv_functions, P5.4). A unit written by the flow has no
    package (RD-6); the core of the IP, verified in place, takes its constants from two (RD-20)."""
    d, fl = {}, os.path.join(root or "", "src", "rtl", "filelist.f")
    if not root or not os.path.isfile(fl):
        return d
    for line in open(fl, encoding="utf-8"):
        p = os.path.join(root, line.strip())
        if line.strip().startswith("src/reuse/") and os.path.isfile(p):
            t = strip_comments(open(p, encoding="utf-8").read())
            if re.search(r"^\s*package\s+\w+\s*;", t, re.M):
                d.update(sv_functions(t, d))       # the functions read d, which the next line fills
                d.update(lp_values(t, base=d))
    return d


def typedef_widths(t, d, known=None):
    """{name: bits} of the typedef enum logic [..] {..} name; and typedef struct packed {..} name; of a text, in the
    order written: a member of a struct may be logic, bit or a type already known. A type whose size cannot be
    computed is left out (its ports are then reported unresolved)."""
    out = dict(known or {})
    for m in re.finditer(r"typedef\s+(?:enum\s+(?:logic|bit)\s*((?:\[[^\]]+\]\s*)*)\{[^}]*\}"
                         r"|struct\s+packed\s*\{([^}]*)\})\s*(\w+)\s*;", t):
        try:
            if m.group(2) is None:
                out[m.group(3)] = math.prod(width(x, d) for x in re.findall(r"\[[^\]]+\]", m.group(1) or ""))
            else:
                bits = 0
                for f in re.finditer(r"(?:(\w+)::)?(\w+)\s*((?:\[[^\]]+\]\s*)*)\w+\s*;", m.group(2)):
                    base = 1 if f.group(2) in ("logic", "bit") else out[f.group(2)]
                    bits += base * math.prod(width(x, d) for x in re.findall(r"\[[^\]]+\]", f.group(3)))
                out[m.group(3)] = bits
        except Exception:
            continue
    return out


def package_types(root, consts):
    """{type: bits} of the typedefs of the packages that src/rtl/filelist.f names in src/reuse/ (RD-20): the core
    of the IP types some of its ports with them (P5.4)."""
    types, fl = {}, os.path.join(root or "", "src", "rtl", "filelist.f")
    if not root or not os.path.isfile(fl):
        return types
    for line in open(fl, encoding="utf-8"):
        p = os.path.join(root, line.strip())
        if line.strip().startswith("src/reuse/") and os.path.isfile(p):
            types = typedef_widths(strip_comments(open(p, encoding="utf-8").read()), consts, types)
    return types


def width(rng, d):
    """Bits of a packed range [a:b] (1 without a range)."""
    if not rng:
        return 1
    a, b = rng.strip()[1:-1].split(":")
    return const(a, d) - const(b, d) + 1


def size(rng, d):
    """Elements of an unpacked dimension: [n] or [a:b]."""
    r = rng.strip()[1:-1]
    if ":" not in r:
        return const(r, d)
    a, b = r.split(":")
    return abs(const(a, d) - const(b, d)) + 1


def spec_ports(spec, root):
    """{port: (direction, bits)} of the table "Ports of the block" of the unit specification. A width written with the
    parameters of Table 3-1 (PARA_NUM_LANES x 2) is evaluated at the primary configuration, the first of
    verification_configurations of schemas/final_config.json, the parameters it does not name at their value there; a
    width that does not evaluate is None, so that ports_match_spec fails and names the port (P5.5, kit fix of RD-21)."""
    vals = {}
    fc = os.path.join(root, "schemas", "final_config.json")
    if os.path.isfile(fc):
        c = json.load(open(fc, encoding="utf-8"))
        vals = {k: int(v["value"]) for k, v in (c.get("parameters") or {}).items()
                if re.fullmatch(r"-?\d+", str(v.get("value", "")))}
        first = (c.get("verification_configurations") or [{}])[0]
        vals.update({k: v for k, v in first.items() if isinstance(v, int) and not isinstance(v, bool)})
    out = {}
    for m in re.finditer(r"^\| `(\w+)` \| (input|output) \| ([^|]+?) \|", spec, re.M):
        w = re.sub(r"\s+x\s+", " * ", m.group(3).strip().replace(chr(0xd7), "*"))
        try:
            out[m.group(1)] = (m.group(2), int(w) if w.isdigit() else const(w, vals))
        except Exception:                         # noqa: BLE001  (a width that does not evaluate fails the check)
            out[m.group(1)] = (m.group(2), None)
    return out


DECL = re.compile(r"^\s*(logic|\w+_t|t_\w+|\w+)\s*((?:\[[^\]]+\]\s*)*)(reg_\w+)\s*((?:\[[^\]]+\]\s*)*);", re.M)


def declarations(t, d, unresolved=None, known=None):
    """({register: bits of one element}, {register: (bits of one element, [unpacked sizes])}) of the reg_
    declarations of a module: the packed dimensions multiplied, times the width of the type when it is not logic or
    bit. The type is an enum of the module or a type of the packages (known: {type: bits}, package_types, P5.4); a
    type neither defines, or sizes that cannot be computed, leave the declaration out and name it in unresolved
    (before P5.4 such a register counted as one bit, the enum registers of the core among them)."""
    types = dict(known or {})
    for m in re.finditer(r"typedef\s+enum\s+logic\s*(\[[^\]]+\])\s*\{[^}]*\}\s*(\w+)\s*;", t):
        types[m.group(2)] = width(m.group(1), d)
    regs, shapes = {}, {}
    for m in DECL.finditer(t):
        try:
            w = math.prod(width(x, d) for x in re.findall(r"\[[^\]]+\]", m.group(2)))
            if m.group(1) not in ("logic", "bit"):
                w *= types[m.group(1)]
            dims = [size(x, d) for x in re.findall(r"\[[^\]]+\]", m.group(4))]
        except Exception:
            if unresolved is not None and m.group(3) not in unresolved:
                unresolved.append(m.group(3))
            continue
        regs[m.group(3)] = w
        shapes[m.group(3)] = (w, dims)
    return regs, shapes


def blocks(t, kind):
    """(name, sensitivity, body) of every always_ff or always_comb block."""
    out = []
    for m in re.finditer(rf"\b{kind}\b\s*(@\s*\(([^)]*)\))?\s*begin\s*:\s*(\w+)", t):
        i, depth = m.end(), 1
        for w in re.finditer(r"\b(begin|end)\b", t[i:]):
            depth += 1 if w.group(1) == "begin" else -1
            if depth == 0:
                out.append((m.group(3), (m.group(2) or "").strip(), t[i:i + w.start()]))
                break
    return out


def ff_bodies(t):
    """Bodies of every always_ff of a module text, labelled or not, or a single statement without begin: the
    registers that may drive a port (driver, P5.4). blocks() stays as it is for the other checks."""
    out = []
    for m in re.finditer(r"\balways_ff\b\s*@\s*\([^)]*\)\s*", t):
        i = m.end()
        b = re.match(r"begin\b(?:\s*:\s*\w+)?", t[i:])
        if not b:
            j = t.find(";", i)
            out.append(t[i:j + 1] if j >= 0 else "")
            continue
        i, depth = i + b.end(), 1
        for w in re.finditer(r"\b(begin|end)\b", t[i:]):
            depth += 1 if w.group(1) == "begin" else -1
            if depth == 0:
                out.append(t[i:i + w.start()])
                break
    return out


def reset_part(body, rst):
    m = re.search(rf"if\s*\(\s*!\s*{rst}\s*\)\s*", body)
    if not m:
        return None, body
    rest = body[m.end():]
    if rest.startswith("begin"):
        depth = 0
        for w in re.finditer(r"\b(begin|end)\b", rest):
            depth += 1 if w.group(1) == "begin" else -1
            if depth == 0:
                return rest[:w.end()], rest[w.end():]
    j = rest.index(";")
    return rest[:j + 1], rest[j + 1:]


IDX = r"\[(?:[^\[\]]|\[[^\[\]]*\])*\]"           # one index or range, one level of nesting
LHS = re.compile(rf"(?:^|[;:)]|\bbegin\b|\belse\b)\s*(\w+)\s*(?:{IDX}\s*)*<=", re.M)


def lhs_nb(text):
    """Names written by a non-blocking assignment: a name that starts a statement (line start, after ;, a case
    label, if (...), begin or else), any number of indexes or ranges, then <=. A <= in a condition is a comparison."""
    return set(LHS.findall(text))


def instances(t):
    """(module, instance, connections) of every instance of a module m_* in the text of a module."""
    return [(m.group(1), m.group(2), m.group(3))
            for m in re.finditer(r"^\s*(m_\w+)\s*(?:#\s*\(.*?\)\s*)?(u_\w+)\s*\((.*?)\);", t, re.M | re.S)]


def named_args(text):
    """[(name, expression)] of the named connections .NAME (expression) of a parameter list."""
    out = []
    for m in re.finditer(r"\.(\w+)\s*\(", text):
        depth = 1
        for j in range(m.end(), len(text)):
            depth += {"(": 1, ")": -1}.get(text[j], 0)
            if depth == 0:
                out.append((m.group(1), text[m.end():j].strip()))
                break
    return out


def generate_loops(t, d):
    """(start, end, trip count or None) of every loop for (genvar v = a; v < b; v++) begin : gen_* ... end."""
    out = []
    for m in re.finditer(r"\bfor\s*\(\s*genvar\s+(\w+)\s*=\s*([^;]+);\s*(\w+)\s*(<=?)\s*([^;]+);\s*([^)]*)\)\s*"
                         r"begin\s*:\s*gen_\w+", t):
        v, step = m.group(1), re.sub(r"\s+", "", m.group(6))
        try:
            n = const(m.group(5), d) - const(m.group(2), d) + (1 if m.group(4) == "<=" else 0)
        except Exception:
            n = None
        if m.group(3) != v or step not in (f"{v}++", f"++{v}", f"{v}+=1", f"{v}={v}+1"):
            n = None
        depth = 1
        for w in re.finditer(r"\b(begin|end)\b", t[m.end():]):
            depth += 1 if w.group(1) == "begin" else -1
            if depth == 0:
                out.append((m.end(), m.end() + w.start(), n))
                break
    return out


def instance_params(t, d, unresolved=None):
    """(module, instance, {parameter: value}, copies) of every instance of a module m_* in the text of a module: the
    parameters of #(...) computed with d, the copies from the generate loops around the instance."""
    loops = generate_loops(t, d)
    out = []
    for m in re.finditer(r"^\s*(m_\w+)\s*(?:#\s*\((.*?)\)\s*)?(u_\w+)\s*\(", t, re.M | re.S):
        params = {}
        for name, expr in named_args(m.group(2) or ""):
            try:
                params[name] = const(expr, d)
            except Exception:
                if unresolved is not None and f"{m.group(3)}.{name}" not in unresolved:
                    unresolved.append(f"{m.group(3)}.{name}")
        copies = 1
        for a, b, n in loops:
            if a <= m.start() < b:
                if n is None and unresolved is not None and f"{m.group(3)}: generate loop" not in unresolved:
                    unresolved.append(f"{m.group(3)}: generate loop")
                copies *= 1 if n is None else max(n, 0)
        out.append((m.group(1), m.group(3), params, copies))
    return out


def chk(name, ok, evidence):
    return {"check": name, "pass": bool(ok), "evidence": evidence}


class Design:
    """The facts of the RTL that the checks read, from the text of every module (comments removed)."""

    def __init__(self, root, u, raw):
        self.root, self.u, self.raw = root, u, raw
        self.top, self.clk, self.rst = u["rtl_top"], u["clock"], u["reset"]
        self.src = {k: strip_comments(v) for k, v in raw.items()}
        self.pkg = package_values(root)
        self.types = package_types(root, self.pkg)
        self.lp = {k: lp_values(v, base=self.pkg) for k, v in self.src.items()}
        # regs: bits of one element of each reg_ (as before arrays were read); shapes: with the unpacked sizes
        self.regs, self.shapes, self.ffs, self.unresolved = {}, {}, {}, []
        self.ports = {}       # wire or logic with packed ranges, or a typedef of the packages (P5.4, RD-20)
        for m in re.finditer(r"^\s*(input|output)\s+(?:(wire|logic)\s*|(?:\w+::)?(\w+)\s+)((?:\[[^\]]+\]\s*)*)(\w+)",
                             self.src.get(self.top, ""), re.M):
            try:
                dims = math.prod(width(x, self.lp[self.top]) for x in re.findall(r"\[[^\]]+\]", m.group(4)))
            except Exception:
                dims = None
            if dims is None:
                self.ports[m.group(5)] = (m.group(1), None)
                self.unresolved.append(f"port {m.group(5)}: range {m.group(4).strip()}")
            elif m.group(2):
                self.ports[m.group(5)] = (m.group(1), dims)
            elif m.group(3) in self.types:
                self.ports[m.group(5)] = (m.group(1), self.types[m.group(3)] * dims)
            else:
                self.ports[m.group(5)] = (m.group(1), None)
                self.unresolved.append(f"port {m.group(5)}: type {m.group(3)}")
        for mod, t in self.src.items():
            self.regs[mod], self.shapes[mod] = declarations(t, self.lp[mod], self.unresolved, self.types)
            self.ffs[mod] = blocks(t, "always_ff")
        self.flip_flops = self.count_flip_flops()
        sens_ok = (f"posedge {self.clk}, negedge {self.rst}", f"posedge {self.clk}")
        self.sens = [(mod, n, s) for mod in self.src for n, s, _ in self.ffs[mod]]
        # "posedge c or negedge r" (the IP, RD-20) reads as "posedge c, negedge r" (the flow)
        self.bad_sens = [f"{mod}.{n}: {s}" for mod, n, s in self.sens
                         if re.sub(r" or ", ", ", re.sub(r"\s+", " ", s)) not in sens_ok]

    def count_flip_flops(self):
        """{module: flip-flop bits of all its instances}: from the top down, each instance with the parameters it is
        given and times the trip count of the generate loops around it; a register written in always_ff counts its
        element bits times its unpacked sizes. A module that the top does not reach is counted once, by default."""
        per, reached = {mod: 0 for mod in self.src}, set()

        def bits(mod, env):
            _, shapes = declarations(self.src[mod], env, self.unresolved, self.types)
            written = set().union(*(lhs_nb(b) for _, _, b in self.ffs[mod]))
            return sum(shapes[r][0] * math.prod(shapes[r][1]) for r in written if r in shapes)

        def walk(mod, over, copies, depth):
            reached.add(mod)
            env = lp_values(self.src[mod], over, self.pkg)
            per[mod] += copies * bits(mod, env)
            for child, _, params, n in instance_params(self.src[mod], env, self.unresolved):
                if child in self.src and depth < 16:
                    walk(child, params, copies * n, depth + 1)

        if self.top in self.src:
            walk(self.top, {}, 1, 0)
        for mod in self.src:
            if mod not in reached:
                per[mod] = bits(mod, self.lp[mod])
        return per

    def constant_selects(self, sel, mod):
        """True when every bit or part select [a], [a:b], [a+:w] of a text is constant in the module."""
        try:
            for s in re.findall(r"\[([^\[\]]+)\]", sel):
                for part in re.split(r"\+:|-:|:", s):
                    const(part, self.lp.get(mod, {}))
            return True
        except Exception:
            return False

    def driver(self, mod, port, seen=0):
        """(evidence, ok) for the driver of a port of a module (RD-20 0.8, P5.4): the port written by a non-blocking
        assignment in an always_ff of the module (labelled or not); or assigned from a bare name, with constant
        selects only, that is written that way; or connected by name to an output of a child that passes the same
        rule. Anything else fails, with the expression quoted. The name of the register is not read."""
        t = self.src.get(mod, "")
        written = set().union(*(lhs_nb(b) for b in ff_bodies(t)))
        m = re.search(rf"\bassign\s+{port}\s*=\s*([^;]+);", t)
        if m:
            e = m.group(1).strip()
            n = re.fullmatch(r"(\w+)\s*((?:\[[^\[\]]+\]\s*)*)", e)
            return f"{mod}.{port} <- {e}", bool(n) and n.group(1) in written and self.constant_selects(n.group(2), mod)
        if port in written:
            return f"{mod}.{port} <- always_ff", True
        for child, inst, conn in instances(t):
            c = re.search(rf"\.(\w+)\s*\(\s*{port}\s*\)", conn)
            if c and child in self.src and seen < 8:
                ev, ok = self.driver(child, c.group(1), seen + 1)
                return f"{mod}.{port} <- {inst}: {ev}", ok
        return f"{mod}.{port}: no driver found", False


# ---- the checks: each takes the design and the context, returns a list of check rows ----
CHECKS = {}


def check(name):
    def reg(fn):
        CHECKS[name] = fn
        return fn
    return reg


@check("clock_edges")
def _(d, ctx):
    return [chk(f"every flip-flop on the rising edge of {d.clk}, reset {d.rst} active low and asynchronous",
                not d.bad_sens, f"{len(d.sens)} always_ff blocks; other sensitivities: {d.bad_sens or 'none'}")]


@check("no_other_process")
def _(d, ctx):
    other = [mod for mod, t in d.src.items() if re.search(r"\balways\s*@|\balways_latch\b|\binitial\b", t)]
    return [chk("no other process (always @, always_latch, initial)", not other, f"modules with one: {other or 'none'}")]


@check("clock_reset_ports")
def _(d, ctx):
    cr = [p for p in d.ports if re.match(r"i_(clk|rst)", p)]
    return [chk("one clock port and one reset port", sorted(cr) == sorted([d.clk, d.rst]), f"{cr}")]


@check("no_reset_sync")
def _(d, ctx):
    return [chk("no reset synchronizer inside the block (the reset is released synchronously outside)",
                not re.search(r"\b\w*rst_sync\w*\b", " ".join(d.src.values())), "no instance or signal named *rst_sync*")]


@check("lint_clean")
def _(d, ctx):
    lint = {os.path.basename(f): open(f).read().strip() for f in sorted(glob.glob(f"{d.root}/work/rtl/lint_*.rc"))}
    missing = [m for m in d.u["rtl_modules"] if f"lint_{m}.rc" not in lint]
    return [chk("lint of every module clean (VCS +lint=all, RTL branch)",
                lint and not missing and all(v == "0" for v in lint.values()),
                f"{lint}; modules without a lint result: {missing or 'none'}")]


@check("outputs_registered")
def _(d, ctx):
    ins = d.u["inspection"]
    scoped = ins.get("registered_ports") or {}
    outs = [p for p, (direction, _) in d.ports.items() if direction == "output"]
    rows = []
    for p in scoped.get(ctx.get("req"), outs):      # the ports of this requirement (RD-20 0.8), else every output
        if p not in outs:
            rows.append(chk(f"{p} driven by a register", False, f"{p} is not an output of {d.top}: registered_ports "
                                                               "names a port that does not exist"))
            continue
        ev, ok = d.driver(d.top, p)
        rows.append(chk(f"{p} driven by a register", ok, ev))
    if ctx.get("req") in scoped:                    # every output left out of the lists has its reason
        named = {p for ps in scoped.values() for p in ps}
        notes = " ".join(t for r, names in ins["checks"].items() if "outputs_registered" in names
                         for t in ins["not_verified"].get(r, []))
        left = [p for p in outs if p not in named]
        bare = [p for p in left if not re.search(rf"\b{p}\b", notes)]
        rows.append(chk("every output outside registered_ports is named with its reason in not_verified", not bare,
                        f"left out: {left or 'none'}; without a reason: {bare or 'none'}"))
    return rows or [chk("the top has outputs", False, "no output port found")]


@check("top_structural")
def _(d, ctx):
    return [chk("the top has no logic (no assign, no always)",
                not re.search(r"\b(assign|always\w*)\b", d.src.get(d.top, "")), "top text")]


@check("module_files")
def _(d, ctx):
    mods = {k: (re.search(r"\bmodule\s+(\w+)", v) or [None, None])[1] for k, v in d.src.items()}
    return [chk(f"{len(d.u['rtl_modules'])} files, file name = module name",
                sorted(d.raw) == sorted(d.u["rtl_modules"]) and all(k == v for k, v in mods.items()),
                f"{sorted(d.raw)}")]


def generate_spans(t):
    """(start, end) of the body of every generate block begin : gen_<name> ... end in the text of a module."""
    spans = []
    for m in re.finditer(r"begin\s*:\s*gen_\w+", t):
        depth = 1
        for tok in re.finditer(r"\b(begin|end)\b", t[m.end():]):
            depth += 1 if tok.group(1) == "begin" else -1
            if depth == 0:
                spans.append((m.end(), m.end() + tok.start()))
                break
    return spans


@check("instances")
def _(d, ctx):
    # Naming table and HIE-04 of the RTL design rules: one explicit instance of a module is u_<module without m_>;
    # repeated explicit instances in one parent get zero-based suffixes u_<module without m_>_<index>; an instance
    # replicated by a generate block keeps u_<module without m_>, the hierarchy carrying the index.
    rows = []
    for parent, children in d.u["hierarchy"].items():
        t = d.src.get(parent, "")
        spans = generate_spans(t)
        found = [(m.group(1), m.group(2), any(a <= m.start() < b for a, b in spans))
                 for m in re.finditer(r"^\s*(m_\w+)\s*(?:#\s*\(.*?\)\s*)?(u_\w+)\s*\((.*?)\);", t, re.M | re.S)]
        got = sorted((m, i) for m, i, _ in found)
        want = []
        for c in children:
            n_exp = sum(1 for m, _, g in found if m == c and not g)
            n_gen = sum(1 for m, _, g in found if m == c and g)
            want += [(c, "u_" + c[2:])] * n_gen
            want += [(c, "u_" + c[2:])] if n_exp == 1 else []           # one explicit instance (a generate one is above)
            want += [(c, f"u_{c[2:]}_{k}") for k in range(n_exp)] if n_exp > 1 else []
            want += [(c, "u_" + c[2:] + " (missing)")] if n_gen + n_exp == 0 else []
        rows.append(chk(f"{parent} instantiates its {len(children)} modules as u_<module without m_>", got == sorted(want),
                        f"{got}"))
    return rows


@check("ports_match_spec")
def _(d, ctx):
    spec_ports = ctx["spec_ports"]
    return [chk("ports equal the port table of the specification (name, direction, width)",
                bool(spec_ports) and d.ports == spec_ports,
                f"{len(d.ports)} ports; differences: {sorted(set(d.ports.items()) ^ set(spec_ports.items())) or 'none'}")]


@check("port_names")
def _(d, ctx):
    long_names = [p for p in d.ports if len(p) > 30]
    return [chk("port names start with i_ or o_ and have at most 30 characters",
                all(re.match(r"[io]_", p) for p in d.ports) and not long_names, f"too long: {long_names or 'none'}")]


@check("internal_names")
def _(d, ctx):
    bad = [f"{mod}.{m.group(2)}" for mod, t in d.src.items()
           for m in re.finditer(r"^\s*logic\s*(\[[^\]]+\])?\s*(\w+)\s*(\[[^\]]+\])?\s*;", t, re.M)
           if not re.match(r"(reg_|w_)", m.group(2))]
    return [chk("internal signals named reg_ (flip-flop) or w_ (wire)", not bad, f"{bad or 'none'}")]


@check("localparam_names")
def _(d, ctx):
    bad = [f"{mod}.{n}" for mod, t in d.src.items()
           for n in re.findall(r"localparam\s+(?:logic\s*)?(?:\[[^\]]*\]\s*)?(\w+)\s*=", t) if not n.startswith("LPARA_")]
    return [chk("constants named LPARA_", not bad, f"{bad or 'none'}")]


@check("block_names")
def _(d, ctx):
    bad = [f"{mod}.{n}" for mod in d.src for kind in ("always_ff", "always_comb") for n, _, _ in blocks(d.src[mod], kind)
           if not re.match(r"p_(ff|com)_", n)]
    return [chk("named blocks p_ff_ and p_com_", not bad, f"{bad or 'none'}")]


@check("rule_check")
def _(d, ctx):
    out = ctx["rule_check"](d.root)
    return [chk("shared rule check verification/flow/rule_check.py (prohibited constructs, header, one module per file, names, "
                "case defaults and the other rules VCS lint does not check): 0 findings", out.endswith(" 0 findings"), out)]


@check("no_parameter")
def _(d, ctx):
    return [chk("no overridable parameter (only localparam)", not re.search(r"\bparameter\b", " ".join(d.src.values())),
                "no 'parameter'")]


@check("no_signed")
def _(d, ctx):
    return [chk("no signed value", not re.search(r"\bsigned\b|\$signed", " ".join(d.src.values())), "no 'signed'")]


@check("no_foreign_instance")
def _(d, ctx):
    # sets of modules: a module instantiated once explicitly and once in a generate block of one parent is one entry
    # of the hierarchy, as the check instances reads it
    got = sorted({m for t in d.src.values() for m, _, _ in instances(t)})
    want = sorted({c for cs in d.u["hierarchy"].values() for c in cs})
    return [chk("no instance but the modules of the unit (no memory macro)", got == want, f"instances: {got}")]


@check("one_clock_domain")
def _(d, ctx):
    return [chk("one clock domain", not d.bad_sens, "every always_ff on the one clock (see clock_edges)")]


@check("vectors_from_model")
def _(d, ctx):
    path = f"{d.root}/work/vectors/manifest.json"
    if not os.path.isfile(path):
        return [chk("vectors from the model", False, "work/vectors/manifest.json not found: run make vectors")]
    man = json.load(open(path))
    model = f"{ctx['model_repo']}/{man['golden_source']}"
    msha = hashlib.sha256(open(model, "rb").read()).hexdigest() if os.path.isfile(model) else None
    want = d.u["inspection"].get("golden_source")
    return [chk(f"vectors from the model {want}, sha256 of the model file equal to the manifest",
                man["golden_source"] == want and msha == man["sha256"],
                f"{man['golden_source']} commit {man['commit']} sha256 {man['sha256'][:16]}, file {str(msha)[:16]}")]


@check("generator_reads_no_rtl")
def _(d, ctx):
    path = f"{d.root}/src/tb/gen_vectors.py"
    gen = open(path, encoding="utf-8").read() if os.path.isfile(path) else None
    return [chk("the generator reads no RTL", gen is not None and not re.search(r"src/rtl|m_ftel_dphy_rx", gen),
                "gen_vectors.py" if gen is not None else "src/tb/gen_vectors.py not found")]


@check("bench_names_no_rtl")
def _(d, ctx):
    files = glob.glob(f"{d.root}/src/tb/*.sv") + glob.glob(f"{d.root}/src/tb/tests/*.svh") + \
        [f"{d.root}/{f}" for f in d.u["sva_files"]]
    refs = [os.path.basename(f) for f in files if re.search(r"m_ftel_dphy_rx|src/rtl", open(f, encoding="utf-8").read())]
    return [chk("bench and checker name no RTL module (the DUT is reached through the adapter)", files and not refs,
                f"{len(files)} files; naming the RTL: {refs or 'none'}")]


@check("reset_all")
def _(d, ctx):
    keep = set(d.u["inspection"].get("no_reset_regs", []))
    bad = []
    for mod in d.src:
        for n, s, b in d.ffs[mod]:
            r, rest = reset_part(b, d.rst)
            assigned = lhs_nb(b)
            if r is None:
                if not assigned <= keep:
                    bad.append(f"{mod}.{n}: no reset for {sorted(assigned - keep)}")
            elif lhs_nb(rest) - lhs_nb(r):
                bad.append(f"{mod}.{n}: {sorted(lhs_nb(rest) - lhs_nb(r))} not in the reset branch")
    return [chk(f"every register but {sorted(keep) or 'none'} has a value in the reset branch", not bad,
                f"{bad or 'none'}")]


# ---- positive control: one planted defect per family, each must make its check fail ----
def through_logic(text, port):
    """The text of a module whose output port is driven through logic, whatever the style of its RTL (P5.4): every
    use of the port after the port list (not a .name( of a connection) renamed w_pc_<port>, declared with the type of
    the port, and the port assigned its inverse. None when the port list or a use of the port is not found."""
    hdr = re.search(r"^\);[ \t]*$", text, re.M)
    if not hdr:
        return None
    use = rf"(?<![.\w]){port}\b"
    body = text[hdr.end():]
    decl = re.search(rf"^\s*output\s+(.*?)(?<!\w){port}\b", text[:hdr.start()], re.M)
    if not decl or not re.search(use, body):
        return None
    typ = re.sub(r"(?:\w+\s*,\s*)+$", "", decl.group(1).strip())
    typ = re.sub(r"^wire\b", "logic", typ) or "logic"
    return (text[:hdr.end()] + f"\n  {typ} w_pc_{port};\n  assign {port} = ~w_pc_{port};"
            + re.sub(use, f"w_pc_{port}", body))


def plant(raw, u, root=None):
    """(defect, check that must fail, planted copy of raw or None when it cannot be planted, port or None) for the
    families of checks; control() keeps those the unit uses. root: the design root, for the constants of its packages
    (RD-20)."""
    top, leaves = u["rtl_top"], [m for m in u["rtl_modules"] if m != u["rtl_top"]] or [u["rtl_top"]]
    leaf = leaves[0]
    out = []

    def sub(mod, pat, rep, defect, name):
        new, n = re.subn(pat, rep, raw[mod], count=1, flags=re.M)
        if n:
            out.append((defect, name, dict(raw, **{mod: new}), None))

    endhdr = r"^\);[ \t]*$"                   # end of the port list
    sub(leaf, endhdr, ");\n  initial begin end", "initial block in " + leaf, "no_other_process")
    sub(leaf, r"posedge\s+" + u["clock"], "negedge " + u["clock"], "falling edge in " + leaf, "clock_edges")
    sub(leaf, endhdr, ");\n  parameter int unsigned PARA_PLANTED = 1;", "parameter in " + leaf, "no_parameter")
    sub(leaf, endhdr, ");\n  logic planted_sig;", "signal without reg_ or w_ in " + leaf, "internal_names")
    sub(leaf, endhdr, ");\n  logic signed [1:0] w_planted;", "signed value in " + leaf, "no_signed")
    sub(leaf, r"begin\s*:\s*p_ff_", "begin : ff_", "block label without p_ff_ in " + leaf, "block_names")
    sub(leaf, endhdr, f");\n  logic [1:0] reg_planted_2d [2][4];\n  always_ff @(posedge {u['clock']}) begin : "
        "p_ff_planted_2d\n    reg_planted_2d[1'b1][2'd3] <= 2'd1;\n  end",
        "register of two indexes without reset (reg_planted_2d[i][j], not in no_reset_regs) in " + leaf, "reset_all")
    # an output of the top driven through logic (P5.4): the first port of registered_ports, else of the outputs, that
    # passes before the plant (so that its failure after it is the plant's); none is a control row not caught
    d = Design(root, u, raw)
    outs = [p for p, (direction, _) in d.ports.items() if direction == "output"]
    cands = [p for ps in (u["inspection"].get("registered_ports") or {}).values() for p in ps if p in outs] or outs
    target = next((p for p in cands if d.driver(top, p)[1]), None)
    new = through_logic(raw[top], target) if target and top in raw else None
    out.append((f"output {target} through logic in {top}" if new else
                f"no output of {top} among {cands or 'none'} is driven by a register before the plant, or it cannot be "
                "driven through logic: the control of outputs_registered has no port", "outputs_registered",
                dict(raw, **{top: new}) if new else None, target))
    inst = re.search(r"^(\s*m_\w+\s*(?:#\s*\(.*?\)\s*)?)u_(\w+\s*\()", raw[top], re.M | re.S)
    if inst:
        sub(top, re.escape(inst.group(0)), inst.group(1) + "u_x_" + inst.group(2), "instance renamed in " + top,
            "instances")
    first = re.search(r"^(\s*(?:input|output)\s+(?:wire|logic)\s*(?:\[[^\]]+\])?\s*)([io]_\w+)", raw[top], re.M)
    if first:
        sub(top, re.escape(first.group(0)), first.group(1) + first.group(2) + "_x", "port renamed in " + top,
            "ports_match_spec")
    for mod in u["rtl_modules"]:                  # the reset value of one register removed (a begin-end reset
        regs = [r for _, _, b in d.ffs[mod]       # branch of two or more registers, so that the code stays valid)
                for rp, rest in [reset_part(b, u["reset"])] if rp and rp.startswith("begin") and len(lhs_nb(rp)) > 1
                for r in sorted(lhs_nb(rp) & lhs_nb(rest))]
        if regs:
            sub(mod, rf"^[ \t]*{regs[0]}\s*(?:\[[^\]]*\])?\s*<=\s*[^;]+;[^\n]*\n", "",
                f"reset value of {regs[0]} removed in {mod}", "reset_all")
            break
    return out


def control(root, u, raw, ctx):
    rows = []
    used = {n for names in u["inspection"]["checks"].values() for n in names}   # only the families the unit uses
    scoped = u["inspection"].get("registered_ports") or {}
    for defect, name, planted, port in plant(raw, u, root):
        if name not in CHECKS or name not in used:
            continue
        if planted is None:                       # a family the unit uses that could not be planted fails loudly
            rows.append({"defect": defect, "check": name, "caught": False})
            continue
        d = Design(root, u, planted)
        if port:                                  # caught only by the row of the planted port, not by another one
            req = next((r for r, ps in scoped.items() if port in ps), None)
            caught = any(not c["pass"] and c["check"].startswith(f"{port} ")
                         for c in CHECKS[name](d, dict(ctx, req=req)))
        else:
            caught = not all(c["pass"] for c in CHECKS[name](d, ctx))
        rows.append({"defect": defect, "check": name, "caught": caught})
    if "rule_check" not in used:
        return rows
    with tempfile.TemporaryDirectory() as tmp:      # the rule check reads files: plant a casex, an initial and
        os.makedirs(f"{tmp}/src/rtl")               # three cases of ENM-06 (two findings, one block that is not)
        for k, v in raw.items():
            open(f"{tmp}/src/rtl/{k}.sv", "w").write(v)
        open(f"{tmp}/src/rtl/filelist.f", "w").write("".join(f"src/rtl/{k}.sv\n" for k in u["rtl_modules"]))
        leaf = [m for m in u["rtl_modules"] if m != u["rtl_top"]][:1] or [u["rtl_top"]]
        ff = f"always_ff @(posedge {u['clock']}) begin : "
        t = re.sub(r"^\);\s*$", ");\n  initial begin end\n  always_comb begin : p_com_planted\n    casex (1'b0)\n"
                   "      default: ;\n    endcase\n  end\n"
                   "  logic [1:0] reg_fsm_planted_a_current_state;\n  logic [1:0] reg_fsm_planted_b_current_state;\n"
                   "  logic [1:0] reg_fsm_planted_c_current_state;\n  logic reg_planted_x;\n  logic reg_planted_y;\n"
                   "  logic reg_planted_z [2][2];\n"
                   f"  {ff}p_ff_planted_fsm\n    reg_fsm_planted_a_current_state <= 2'd1;\n"
                   "    reg_planted_x <= 1'b1;\n  end\n"
                   f"  {ff}p_ff_planted_state\n    reg_fsm_planted_b_current_state <= 2'd1;\n  end\n"
                   f"  {ff}p_ff_planted_read\n    if (reg_fsm_planted_b_current_state <= 2'd1) begin\n"
                   "      reg_planted_y <= 1'b1;\n      reg_planted_z[1'b0][1'b1] <= 1'b1;\n    end\n  end\n"
                   f"  {ff}p_ff_planted_c1\n    reg_fsm_planted_c_current_state <= 2'd1;\n  end\n"
                   f"  {ff}p_ff_planted_c2\n    reg_fsm_planted_c_current_state <= 2'd2;\n  end",
                   raw[leaf[0]], count=1, flags=re.M)
        open(f"{tmp}/src/rtl/{leaf[0]}.sv", "w").write(t)
        out = ctx["rule_check"](tmp, full=True)
        for rule in ("P2 initial", "P3 casex"):
            rows.append({"defect": f"{rule} planted in {leaf[0]}", "check": "rule_check", "caught": f": {rule}:" in out})
        enm = [x for x in out.splitlines() if ": ENM-06: " in x]
        rows.append({"defect": f"ENM-06 planted in {leaf[0]}: the FSM state written with another register "
                               "(p_ff_planted_fsm)", "check": "rule_check",
                     "caught": any(": ENM-06: p_ff_planted_fsm " in x for x in enm)})
        rows.append({"defect": f"ENM-06 planted in {leaf[0]}: one FSM state written in two blocks "
                               "(p_ff_planted_c1, p_ff_planted_c2)", "check": "rule_check",
                     "caught": any(": ENM-06: reg_fsm_planted_c_current_state written in 2 blocks" in x for x in enm)})
        rows.append({"defect": f"block that only reads the FSM state planted in {leaf[0]} (p_ff_planted_read, a <= "
                               "comparison on the state and a write of two indexes): not ENM-06",
                     "check": "rule_check", "expect": "no finding",
                     "caught": not any("p_ff_planted_read" in x or "reg_fsm_planted_b" in x for x in enm)})
    return rows


def registered_ports_problems(ins):
    """Problems of the optional key inspection.registered_ports {REQ: [ports]} (RD-20 0.8): a dict of non-empty lists
    of port names, each requirement using outputs_registered."""
    rp = ins.get("registered_ports")
    if rp is None:
        return []
    if not isinstance(rp, dict):
        return ["not a dict {REQ: [ports]}"]
    bad = [f"{r}: not a non-empty list of port names" for r, ps in rp.items()
           if not (isinstance(ps, list) and ps and all(isinstance(p, str) and re.fullmatch(r"\w+", p) for p in ps))]
    return bad + [f"{r}: does not use outputs_registered" for r in rp
                  if "outputs_registered" not in ins["checks"].get(r, [])]


def run_rule_check(root, full=False):
    p = subprocess.run([sys.executable, "-I", RULE_CHECK, root], capture_output=True, text=True)
    lines = (p.stdout.strip().splitlines() or [p.stderr.strip() or "rule check printed nothing"])
    return p.stdout if full else lines[-1]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", required=True)
    ap.add_argument("--unit", required=True)
    ap.add_argument("--model-repo", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    R = os.path.abspath(a.root)
    u = unit_json.load(a.unit)
    ins = u["inspection"]
    raw = {os.path.basename(f)[:-3]: open(f, encoding="utf-8").read() for f in sorted(glob.glob(f"{R}/src/rtl/*.sv"))}
    spec_path = f"{R}/spec/ftel_dphy_rx_{u['unit']}_spec.md"
    spec = open(spec_path, encoding="utf-8").read() if os.path.isfile(spec_path) else ""
    ctx = {"model_repo": a.model_repo, "rule_check": run_rule_check,
           "spec_ports": spec_ports(spec, R)}
    unknown = sorted({n for names in ins["checks"].values() for n in names} - set(CHECKS))
    if unknown:
        print(f"FAIL unit.json names checks that do not exist: {unknown}; known: {sorted(CHECKS)}")
        sys.exit(2)
    bad = registered_ports_problems(ins)
    if bad:
        print(f"FAIL unit.json inspection.registered_ports: {'; '.join(bad)}")
        sys.exit(2)
    d = Design(R, u, raw)
    res = {}
    for req, names in ins["checks"].items():
        rows = [row for n in names for row in CHECKS[n](d, dict(ctx, req=req))]
        res[req] = {"method": "mechanical checks of verification/flow/inspect_rtl.py: " + ", ".join(names), "checks": rows,
                    "not_verified": ins["not_verified"].get(req, [])}
    facts = {"flip_flops_per_module": d.flip_flops, "flip_flops_total": sum(d.flip_flops.values())}
    if d.unresolved:                  # sizes, parameters or loop counts the parser could not compute: not counted
        facts["flip_flops_unresolved"] = d.unresolved
    us = ins.get("unit_script")
    if us:
        uout = f"{R}/work/inspection_unit.json"
        p = subprocess.run([sys.executable, "-I", f"{R}/{us['path']}", "--root", R, "--model-repo", a.model_repo,
                            "--out", uout], capture_output=True, text=True)
        got = json.load(open(uout)) if p.returncode == 0 and os.path.isfile(uout) else {}
        for req in us["reqs"]:
            if req in got:
                res[req] = dict(got[req], method=f"{got[req]['method']} (script of the unit, {us['path']})")
                res[req]["not_verified"] = res[req].get("not_verified", []) + ins["not_verified"].get(req, [])
            else:
                res[req] = {"method": f"script of the unit, {us['path']}", "not_verified": [], "checks": [
                    chk(f"{req} from the script of the unit", False, (p.stderr or p.stdout).strip()[-500:])]}
        facts["unit_script"] = uf = got.get("_design_facts", {})
        if "flip_flops_total" in uf:      # the unit counts its own flip-flops (given files, shapes this parser misses)
            facts["shared_parser"] = {k: facts[k] for k in ("flip_flops_per_module", "flip_flops_total")}
            facts.update(flip_flops_per_module=uf["flip_flops_per_module"], flip_flops_total=uf["flip_flops_total"])
        unit_pc = [dict(x, check=f"{x['check']} (script of the unit)") for x in got.get("_positive_control", [])]
    for v in res.values():
        v["pass"] = all(c["pass"] for c in v["checks"])
    pc = control(R, u, raw, ctx) + (unit_pc if us else [])
    res["_design_facts"] = facts
    res["_positive_control"] = pc
    json.dump(res, open(a.out, "w"), indent=2)
    for k, v in res.items():
        if k.startswith("REQ"):
            bad = [c["check"] for c in v["checks"] if not c["pass"]]
            print(f"{k} {'PASS' if v['pass'] else 'FAIL'} ({len(v['checks'])} checks){'  failed: ' + str(bad) if bad else ''}"
                  f"{'  not verified: ' + '; '.join(v['not_verified']) if v['not_verified'] else ''}")
    print(f"flip-flops: {facts['flip_flops_total']} {facts['flip_flops_per_module']}")
    missed = [x for x in pc if not x["caught"]]
    print(f"positive control: {len(pc) - len(missed)}/{len(pc)} planted defects caught"
          + (f"; NOT caught: {[x['defect'] for x in missed]}" if missed else ""))
    sys.exit(1 if missed else 0)


# ---- selftest (P5.4): modules written here, none of the IP ----
ST_PKG = """package ftel_st_pkg;
  localparam int unsigned LPARA_W = 5;
  typedef enum logic [3:0] {ST_A = 4'd0, ST_B = 4'd1} st_t;
  typedef struct packed {
    logic       a;
    logic [1:0] b;
  } pair_t;
  function automatic int f_st_w(input int n);
    return (n > 1) ? $clog2(n) : 1;
  endfunction
  localparam int unsigned LPARA_FW = f_st_w(LPARA_W);
  function automatic int f_st_two(input int n);
    int r;
    r = n;
    return r;
  endfunction
endpackage
"""

ST_PORTS = """module m_st_ports
  import ftel_st_pkg::*;
(
  input  logic               i_clk,
  input  st_t                i_st,
  input  ftel_st_pkg::pair_t i_pair,
  input  logic [LPARA_W-1:0] i_w,
  input  st_t [1:0]          i_st2,
  input  other_t             i_other,
  input  logic [LPARA_W-1:0][f_st_w(4)-1:0] i_fn,
  input  logic [LPARA_FW-1:0] i_fw,
  input  logic [f_st_two(4)-1:0] i_two,
  output logic               o_y
);
  assign o_y = i_clk;
endmodule
"""

ST_DRV = """module m_st_drv
  import ftel_st_pkg::*;
(
  input  logic       i_clk,
  input  logic       i_rst_n,
  input  logic       i_en,
  input  logic       i_ev,
  input  logic       i_x,
  input  logic [1:0] i_sel,
  output logic       o_lab,
  output logic       o_direct,
  output logic       o_nolab,
  output logic       o_one,
  output logic       o_csel,
  output st_t        o_st,
  output logic       o_child,
  output logic       o_dec,
  output logic       o_and,
  output logic       o_xor,
  output logic       o_comb,
  output logic       o_regcomb,
  output logic       o_vsel
);
  localparam int unsigned LPARA_IDX = 1;
  logic       reg_a;
  logic       reg_b;
  logic       reg_c;
  logic [3:0] reg_v;
  logic       reg_n;

  always_ff @(posedge i_clk or negedge i_rst_n) begin : p_ff_a
    if (!i_rst_n) begin
      reg_a <= 1'b0;
      reg_v <= 4'd0;
      o_st  <= ST_A;
    end else begin
      reg_a <= i_x;
      reg_v <= {reg_v[2:0], i_x};
      o_st  <= ST_B;
    end
  end

  always_ff @(posedge i_clk or negedge i_rst_n) begin
    if (!i_rst_n) begin
      reg_b    <= 1'b0;
      o_direct <= 1'b0;
    end else begin
      reg_b    <= i_x;
      o_direct <= i_x;
    end
  end

  always_ff @(posedge i_clk) reg_c <= i_x;

  always_comb begin : p_com_n
    reg_n  = i_x;
    o_comb = reg_a;
  end

  assign o_lab     = reg_a;
  assign o_nolab   = reg_b;
  assign o_one     = reg_c;
  assign o_csel    = reg_v[LPARA_IDX];
  assign o_dec     = reg_a & reg_b;
  assign o_and     = reg_a & i_en;
  assign o_xor     = reg_a ^ i_ev;
  assign o_regcomb = reg_n;
  assign o_vsel    = reg_v[i_sel];

  m_st_leaf u_leaf (
    .i_clk   (i_clk),
    .i_rst_n (i_rst_n),
    .i_x     (i_x),
    .o_q     (o_child)
  );
endmodule
"""

ST_LEAF = """module m_st_leaf (
  input  logic i_clk,
  input  logic i_rst_n,
  input  logic i_x,
  output logic o_q
);
  always_ff @(posedge i_clk or negedge i_rst_n) begin : p_ff_q
    if (!i_rst_n) o_q <= 1'b0;
    else          o_q <= i_x;
  end
endmodule
"""

ST_NOOUT = """module m_st_noout (
  input  logic i_clk,
  input  logic i_rst_n,
  input  logic i_x
);
endmodule
"""

ST_DEC = """module m_st_dec (
  input  logic i_clk,
  input  logic i_rst_n,
  input  logic i_x,
  output logic o_dec
);
  logic reg_a;
  logic reg_b;
  always_ff @(posedge i_clk or negedge i_rst_n) begin : p_ff_ab
    if (!i_rst_n) begin
      reg_a <= 1'b0;
      reg_b <= 1'b0;
    end else begin
      reg_a <= i_x;
      reg_b <= reg_a;
    end
  end
  assign o_dec = reg_a & reg_b;
endmodule
"""

ST_FF = """module m_st_ff
  import ftel_st_pkg::*;
(
  input  logic i_clk,
  input  logic i_rst_n,
  output logic o_y
);
  st_t                reg_st;
  pair_t              reg_pair;
  logic [LPARA_W-1:0] reg_w;
  other_t             reg_o;
  always_ff @(posedge i_clk or negedge i_rst_n) begin : p_ff
    if (!i_rst_n) begin
      reg_st   <= ST_A;
      reg_pair <= '0;
      reg_w    <= '0;
    end else begin
      reg_st   <= ST_B;
      reg_pair <= '1;
      reg_w    <= reg_w + 1'b1;
    end
  end
  assign o_y = reg_st[0] ^ reg_pair[0] ^ reg_w[0];
endmodule
"""

ST_DRIVERS = (   # (port, passes, why, expression quoted in the evidence of a failure or None)
    ("o_lab", True, "assign from a register of a labelled always_ff", None),
    ("o_direct", True, "written in an always_ff without a label", None),
    ("o_nolab", True, "assign from a register of an always_ff without a label", None),
    ("o_one", True, "assign from a register of an always_ff of one statement without begin", None),
    ("o_csel", True, "assign from a constant bit select of a register", None),
    ("o_st", True, "typed port written in an always_ff", None),
    ("o_child", True, "connected to an output of a child written in an always_ff", None),
    ("o_dec", False, "decode of two flip-flops", "reg_a & reg_b"),
    ("o_and", False, "flip-flop AND an input", "reg_a & i_en"),
    ("o_xor", False, "flip-flop XOR an event", "reg_a ^ i_ev"),
    ("o_comb", False, "written in an always_comb", None),
    ("o_regcomb", False, "assign from a reg_ name written only in an always_comb", "reg_n"),
    ("o_vsel", False, "assign from a variable bit select", "reg_v[i_sel]"),
)
ST_LEFT_OUT = ("o_lab, o_direct, o_nolab, o_one, o_csel, o_dec, o_and, o_xor, o_comb, o_regcomb, o_vsel: the HAS "
               "demands no register for them")


def selftest():
    """Cases of P5.4 on modules written here (no RTL of the IP): typed ports, the driver rule of outputs_registered,
    the scope of registered_ports with its reasons, the malformed key (exit 2) and the positive control of the check.
    A case that raises an exception fails."""
    results = []

    def case(what, fn):
        try:
            ok = bool(fn())
        except Exception as exc:                  # noqa: BLE001  (a selftest case reports, never stops the others)
            ok, what = False, f"{what} (exception {type(exc).__name__}: {exc})"
        results.append(ok)
        print(f"  {'ok  ' if ok else 'FAIL'} {what}")

    def unit(top, modules, checks, not_verified=None, registered=None):
        ins = {"checks": checks, "not_verified": not_verified or {}}
        if registered is not None:
            ins["registered_ports"] = registered
        return {"rtl_top": top, "rtl_modules": modules, "clock": "i_clk", "reset": "i_rst_n", "inspection": ins,
                "hierarchy": {}}

    def rows(d, req):
        return CHECKS["outputs_registered"](d, {"req": req})

    def failed(rs):
        return sorted(r["check"].split(" ")[0] for r in rs if not r["pass"])

    def or_row(rs):                               # the control row of outputs_registered
        return [r for r in rs if r["check"] == "outputs_registered"]

    drv = {"m_st_drv": ST_DRV, "m_st_leaf": ST_LEAF}
    mods = ["m_st_drv", "m_st_leaf"]
    one = {"REQ-001": ["outputs_registered"]}
    two = {"REQ-001": ["outputs_registered"], "REQ-002": ["outputs_registered"]}
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(f"{root}/src/rtl")
        os.makedirs(f"{root}/src/reuse")
        open(f"{root}/src/reuse/ftel_st_pkg.sv", "w").write(ST_PKG)
        open(f"{root}/src/rtl/filelist.f", "w").write("src/reuse/ftel_st_pkg.sv\n")

        # typed ports (G1)
        dp = Design(root, unit("m_st_ports", ["m_st_ports"], {}), {"m_st_ports": ST_PORTS})
        case("port of an enum logic [3:0] of the package: 4 bits", lambda: dp.ports.get("i_st") == ("input", 4))
        case("port of a struct packed {logic; logic [1:0]} named pkg::type: 3 bits",
             lambda: dp.ports.get("i_pair") == ("input", 3))
        case("port logic [LPARA_W-1:0], LPARA_W of the package: 5 bits", lambda: dp.ports.get("i_w") == ("input", 5))
        case("port of a packed array of the enum, st_t [1:0]: 8 bits", lambda: dp.ports.get("i_st2") == ("input", 8))
        case("port of a type the packages do not define: width None, named in unresolved",
             lambda: dp.ports.get("i_other") == ("input", None) and "port i_other: type other_t" in dp.unresolved)
        case("port logic [LPARA_W-1:0][f_st_w(4)-1:0], a function of the package with one return ?: 10 bits",
             lambda: dp.ports.get("i_fn") == ("input", 10))
        case("port logic [LPARA_FW-1:0], LPARA_FW = f_st_w(LPARA_W) a localparam of the package: 3 bits",
             lambda: dp.ports.get("i_fw") == ("input", 3))
        case("port sized by a function of another form (three statements): width None, named in unresolved",
             lambda: dp.ports.get("i_two") == ("input", None) and "port i_two: range [f_st_two(4)-1:0]" in dp.unresolved)
        case("every port of the top read (10)", lambda: len(dp.ports) == 10)

        def bad_conditional():
            try:
                const("(N > 1) ? 4", {"N": 2})
            except ValueError:
                return True
            return False
        case("the conditional operator, in parentheses, nested and right associative, and ? without :",
             lambda: const("(N > 2) ? ((N > 4) ? 3 : 2) : 1", {"N": 3}) == 2
             and [const("N == 1 ? 7 : N == 2 ? 8 : 9", {"N": n}) for n in (1, 2, 5)] == [7, 8, 9]
             and const("A + (N > 1 ? 4 : 1)", {"N": 2, "A": 1}) == 5 and bad_conditional())

        # widths of the port table of the specification written with the parameters of Table 3-1 (P5.5)
        os.makedirs(f"{root}/schemas", exist_ok=True)
        open(f"{root}/schemas/final_config.json", "w").write(json.dumps(
            {"parameters": {"PARA_NUM_LANES": {"value": "4"}, "PARA_DESER_RATIO": {"value": "8"}},
             "verification_configurations": [{"PARA_NUM_LANES": 2, "role": "primary"}, {"PARA_NUM_LANES": 1}]}))
        st_spec = ("| `i_a` | input | 1 | a |\n| `i_b` | input | PARA_NUM_LANES \u00d7 2 | b |\n"
                   "| `o_c` | output | PARA_NUM_LANES | c |\n| `o_d` | output | PARA_DESER_RATIO x PARA_NUM_LANES | d |\n"
                   "| `o_e` | output | PARA_UNKNOWN | e |\n")
        case("port table of the specification: widths with the parameters of Table 3-1 evaluated at the primary "
             "configuration of final_config.json (the parameters it does not name at their value), an unknown name None",
             lambda: spec_ports(st_spec, root) == {"i_a": ("input", 1), "i_b": ("input", 4), "o_c": ("output", 2),
                                                   "o_d": ("output", 16), "o_e": ("output", None)})

        # registers typed by the packages: their width in the count of flip-flops (P5.4)
        dff = Design(root, unit("m_st_ff", ["m_st_ff"], {}), {"m_st_ff": ST_FF})
        case("registers of an enum (4 bits) and a struct (3 bits) of the package and logic [LPARA_W-1:0] (5 bits): "
             "12 flip-flops; a register of a type nobody defines is named in unresolved",
             lambda: dff.regs["m_st_ff"] == {"reg_st": 4, "reg_pair": 3, "reg_w": 5}
             and dff.flip_flops == {"m_st_ff": 12} and "reg_o" in dff.unresolved)

        # the driver rule (G2)
        d = Design(root, unit("m_st_drv", mods, one), drv)
        for port, want, why, expr in ST_DRIVERS:
            def one_driver(port=port, want=want, expr=expr):
                ev, ok = d.driver("m_st_drv", port)
                return ok == want and (expr is None or expr in ev)
            case(f"driver of {port} {'passes' if want else 'fails'}: {why}", one_driver)

        # the scope of registered_ports
        want_fail = sorted(p for p, w, _, _ in ST_DRIVERS if not w)
        case("without registered_ports every output is checked (13 rows, the 6 without a register fail, no reason row)",
             lambda: len(rows(d, "REQ-001")) == 13 and failed(rows(d, "REQ-001")) == want_fail)
        ds = Design(root, unit("m_st_drv", mods, two, {"REQ-002": [ST_LEFT_OUT]},
                               {"REQ-001": ["o_child"], "REQ-002": ["o_st"]}), drv)
        case("with registered_ports only the named ports are reported, each in its requirement, and pass",
             lambda: [r["check"].split(" ")[0] for r in rows(ds, "REQ-001")][:1] == ["o_child"]
             and [r["check"].split(" ")[0] for r in rows(ds, "REQ-002")][:1] == ["o_st"]
             and len(rows(ds, "REQ-001")) == 2 and not failed(rows(ds, "REQ-001") + rows(ds, "REQ-002")))
        case("the outputs left out, named with a reason in not_verified of another requirement, pass",
             lambda: rows(ds, "REQ-001")[-1]["pass"]
             and rows(ds, "REQ-001")[-1]["check"].startswith("every output outside registered_ports"))
        dn = Design(root, unit("m_st_drv", mods, two, {}, {"REQ-001": ["o_child"], "REQ-002": ["o_st"]}), drv)
        case("an output left out without a reason fails, the bare ports named",
             lambda: not rows(dn, "REQ-001")[-1]["pass"] and "o_dec" in rows(dn, "REQ-001")[-1]["evidence"])
        dw = Design(root, unit("m_st_drv", mods, one, {"REQ-001": [ST_LEFT_OUT]},
                               {"REQ-001": ["o_child", "o_st", "o_zz", "i_x"]}), drv)
        case("a named port that is no output (o_zz absent, i_x an input) fails",
             lambda: failed(rows(dw, "REQ-001")) == ["i_x", "o_zz"])
        dd = Design(root, unit("m_st_drv", mods, one, {"REQ-001": [ST_LEFT_OUT + "; o_child, o_st: not named"]},
                               {"REQ-001": ["o_dec"]}), drv)
        case("a named output without a register still fails (the scope hides no failure)",
             lambda: failed(rows(dd, "REQ-001")) == ["o_dec"])
        for what, rp, n in (("a list instead of a dict", ["o_lab"], 1), ("an empty list", {"REQ-001": []}, 1),
                            ("a port name with a space", {"REQ-001": ["o lab"]}, 1),
                            ("a requirement that does not use outputs_registered", {"REQ-009": ["o_lab"]}, 1),
                            ("a well-formed key", {"REQ-001": ["o_lab"]}, 0)):
            case(f"registered_ports {what}: {n} problem(s)",
                 lambda rp=rp, n=n: len(registered_ports_problems({"checks": one, "registered_ports": rp})) == n)
        full = dict(unit("m_st_drv", mods, one, {}, {"REQ-001": []}), unit="st", title="st", blocks="st",
                    tb_top="tb_st", dut_instance="u_dut", sva_files=[], contract_tops=[], vectors=False, tests=[],
                    mutation={"test_order": [], "timeout_s": 1, "max_per_site": 1, "threshold": 0.5},
                    coverage={"seeds": [], "baseline_pct": None, "metric": "toggle", "instance": "u_dut",
                              "scope": "st", "exclusions": {}, "history": "st"},
                    report={"delegation": "st", "gate_3a_at": "st", "gate_3b_at": "st", "last_updated": "st"})
        json.dump(full, open(f"{root}/unit.json", "w"))

        def exit_2():
            p = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--root", root, "--unit",
                                f"{root}/unit.json", "--model-repo", root, "--out", f"{root}/out.json"],
                               capture_output=True, text=True)
            return p.returncode == 2 and "inspection.registered_ports" in p.stdout
        case("a run with a malformed registered_ports exits 2 before any check", exit_2)

        # the positive control of outputs_registered (G3, E12)
        def control_row(u, raw):
            r = or_row(control(root, u, raw, {}))
            return r[0] if len(r) == 1 else {"defect": f"{len(r)} rows", "caught": None}

        uk = unit("m_st_drv", mods, one, {"REQ-001": [ST_LEFT_OUT + "; o_st: not named"]}, {"REQ-001": ["o_child"]})
        case("planted on the named port (o_child, driven through a child) and caught by its row",
             lambda: control_row(uk, drv) == {"defect": "output o_child through logic in m_st_drv",
                                              "check": "outputs_registered", "caught": True})
        ut = unit("m_st_drv", mods, one, {"REQ-001": [ST_LEFT_OUT + "; o_child: not named"]}, {"REQ-001": ["o_st"]})
        case("planted on a typed port (o_st, enum) and caught",
             lambda: control_row(ut, drv)["caught"] is True and "o_st" in control_row(ut, drv)["defect"])
        case("without the key, planted on the first output with a register (o_lab) and caught",
             lambda: control_row(unit("m_st_drv", mods, one), drv) == {
                 "defect": "output o_lab through logic in m_st_drv", "check": "outputs_registered", "caught": True})
        def no_op_plant():                        # a plant that changes nothing: the 6 failing rows must not count
            g = globals()
            keep = g["through_logic"]
            g["through_logic"] = lambda text, port: text
            try:
                return control_row(unit("m_st_drv", mods, one), drv)["caught"] is False
            finally:
                g["through_logic"] = keep
        case("a plant that changes nothing is not caught, though 6 other outputs fail (the planted port's row decides)",
             no_op_plant)
        case("a top without an output: one control row, not caught",
             lambda: control_row(unit("m_st_noout", ["m_st_noout"], one), {"m_st_noout": ST_NOOUT})["caught"]
             is False)
        case("a top whose outputs have no register before the plant: one control row, not caught",
             lambda: control_row(unit("m_st_dec", ["m_st_dec"], one), {"m_st_dec": ST_DEC})["caught"] is False)
    ok = all(results)
    print(f"SELFTEST: {'PASS' if ok else 'FAIL'} ({sum(results)}/{len(results)} cases)")
    return ok


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        sys.exit(0 if selftest() else 1)
    main()
