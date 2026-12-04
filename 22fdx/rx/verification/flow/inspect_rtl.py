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

The parser reads a non-blocking write with any number of indexes (reg_buf[sel][idx] <= ...), declarations with
several packed dimensions and with unpacked dimensions (arrays), and counts the flip-flops of every instance under
the top with the parameters it is given, times the trip count of the generate loops around it.

Positive control: every run plants one defect per family of checks into a copy of the RTL held in memory (and on
disk for the rule check) and records in _positive_control whether the checks catch it; one defect not caught makes
the run fail. One row is a control the other way ("expect": "no finding"): a block that only reads the FSM state
must not be reported by ENM-06; its "caught" is true when the rule check stays silent on it.

Usage: inspect_rtl.py --root DESIGN_ROOT --unit unit.json --model-repo DPHY_RX_ROOT --out work/inspection.json
Exit status: 0 = written (a requirement may still fail: see its "pass"), 1 = a planted defect was not caught.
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


def const(expr, d):
    """Integer of a constant expression of the RTL: sized literals, $clog2, names of d (localparams, parameters)."""
    v = re.sub(r"\b\w+::", "", expr.strip())           # a package scope pkg::NAME (RD-20): NAME of d
    v = re.sub(r"\d+'d(\d+)", r"\1", v)
    v = re.sub(r"\d+'b([01_]+)", lambda x: str(int(x.group(1).replace("_", ""), 2)), v)
    v = re.sub(r"\d+'h([0-9a-fA-F_]+)", lambda x: str(int(x.group(1).replace("_", ""), 16)), v)
    v = v.replace("$clog2", "clog2")
    return int(eval(v, {"clog2": lambda x: max(1, math.ceil(math.log2(x)))}, dict(d)))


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
    that order. A unit written by the flow has no package (RD-6); the core of the IP, verified in place, takes its
    constants from two (RD-20)."""
    d, fl = {}, os.path.join(root or "", "src", "rtl", "filelist.f")
    if not root or not os.path.isfile(fl):
        return d
    for line in open(fl, encoding="utf-8"):
        p = os.path.join(root, line.strip())
        if line.strip().startswith("src/reuse/") and os.path.isfile(p):
            t = strip_comments(open(p, encoding="utf-8").read())
            if re.search(r"^\s*package\s+\w+\s*;", t, re.M):
                d = lp_values(t, base=d)
    return d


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


DECL = re.compile(r"^\s*(logic|\w+_t|t_\w+|\w+)\s*((?:\[[^\]]+\]\s*)*)(reg_\w+)\s*((?:\[[^\]]+\]\s*)*);", re.M)


def declarations(t, d, unresolved=None):
    """({register: bits of one element}, {register: (bits of one element, [unpacked sizes])}) of the reg_
    declarations of a module: the packed dimensions multiplied, an enum type by its width. A declaration whose sizes
    cannot be computed is left out and named in unresolved."""
    types = {}
    for m in re.finditer(r"typedef\s+enum\s+logic\s*(\[[^\]]+\])\s*\{[^}]*\}\s*(\w+)\s*;", t):
        types[m.group(2)] = width(m.group(1), d)
    regs, shapes = {}, {}
    for m in DECL.finditer(t):
        try:
            w = types.get(m.group(1)) if m.group(1) != "logic" else None
            if w is None:
                w = math.prod(width(x, d) for x in re.findall(r"\[[^\]]+\]", m.group(2)))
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
        self.lp = {k: lp_values(v, base=self.pkg) for k, v in self.src.items()}
        self.ports = {}
        for m in re.finditer(r"^\s*(input|output)\s+(?:wire|logic)\s*(\[[^\]]+\])?\s*(\w+)", self.src.get(self.top, ""),
                             re.M):
            self.ports[m.group(3)] = (m.group(1), width(m.group(2), self.lp[self.top]))
        # regs: bits of one element of each reg_ (as before arrays were read); shapes: with the unpacked sizes
        self.regs, self.shapes, self.ffs, self.unresolved = {}, {}, {}, []
        for mod, t in self.src.items():
            self.regs[mod], self.shapes[mod] = declarations(t, self.lp[mod], self.unresolved)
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
            _, shapes = declarations(self.src[mod], env, self.unresolved)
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

    def driver(self, mod, port, seen=0):
        """(evidence, ok) for the driver of a port of a module: a register of that module, or of a child."""
        t = self.src.get(mod, "")
        m = re.search(rf"\bassign\s+{port}\s*=\s*([^;]+);", t)
        if m:
            d = m.group(1).strip()
            return f"{mod}.{port} <- {d}", re.fullmatch(r"reg_\w+", d) is not None and d in self.regs[mod]
        if any(port in lhs_nb(b) for _, _, b in self.ffs.get(mod, [])):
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
    rows = []
    for p, (direction, _) in d.ports.items():
        if direction == "output":
            ev, ok = d.driver(d.top, p)
            rows.append(chk(f"{p} driven by a register", ok, ev))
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
def plant(raw, u, root=None):
    """(defect, check that must fail, planted copy of raw) for the families of checks; control() keeps those the
    unit uses. root: the design root, for the constants of its packages (RD-20)."""
    top, leaves = u["rtl_top"], [m for m in u["rtl_modules"] if m != u["rtl_top"]] or [u["rtl_top"]]
    leaf = leaves[0]
    out = []

    def sub(mod, pat, rep, defect, name):
        new, n = re.subn(pat, rep, raw[mod], count=1, flags=re.M)
        if n:
            out.append((defect, name, dict(raw, **{mod: new})))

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
    d = Design(root, u, raw)                      # an output of the top through logic: the end of its driver chain
    for p, (direction, _) in d.ports.items():
        last = d.driver(top, p)[0].split(": ")[-1]
        m = re.fullmatch(r"(\w+)\.(\w+) <- (reg_\w+)", last)
        if direction == "output" and m and m.group(1) in raw:
            sub(m.group(1), rf"\bassign\s+{m.group(2)}\s*=\s*{m.group(3)}\s*;", f"assign {m.group(2)} = ~{m.group(3)};",
                f"output {p} through logic in {m.group(1)}", "outputs_registered")
            break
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
    for defect, name, planted in plant(raw, u, root):
        if name not in CHECKS or name not in used:
            continue
        d = Design(root, u, planted)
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
           "spec_ports": {m.group(1): (m.group(2), int(m.group(3)))
                          for m in re.finditer(r"^\| `(\w+)` \| (input|output) \| (\d+) \|", spec, re.M)}}
    unknown = sorted({n for names in ins["checks"].values() for n in names} - set(CHECKS))
    if unknown:
        print(f"FAIL unit.json names checks that do not exist: {unknown}; known: {sorted(CHECKS)}")
        sys.exit(2)
    d = Design(R, u, raw)
    res = {}
    for req, names in ins["checks"].items():
        rows = [row for n in names for row in CHECKS[n](d, ctx)]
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


if __name__ == "__main__":
    main()
