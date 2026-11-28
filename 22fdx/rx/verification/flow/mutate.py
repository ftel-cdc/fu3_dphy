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
"""Mutant schema of the RTL for the mutation analysis of Phase 5 (also fault injection, VER-11).

Shared tool of verification/flow/ for every unit, copied from the kit of the reference IP of the flow (LOCK.json);
called by verification/flow/verif.mk with the values of unit.json.

Reads src/rtl/*.sv (allowed in Phase 5 for mutation analysis) and writes a copy into <out>/rtl/ in which every
mutant is present and selected at run time by +MUT=<id>; +MUT=0 (or none) is the original design. So one compile
serves every mutant; the original RTL is not touched.

Mutation sites: one-statement assignments (continuous, procedural, case items, function bodies) and the conditions
of if / else if / case. Operators per site, one change per mutant:
  relational and equality (== != < <= > >=), logical (&& ||), bitwise and reduction (& | ^), arithmetic (+ -),
  removal of ! and ~, literal values (+1, last bit flipped, '0 and '1 swapped),
  negated condition, and a register that keeps its value (stuck) for nonblocking assignments.
Each mutant is mapped to the requirement ids of the comments of its block (REQ-a to REQ-b expanded); a block
without its own ids takes the ids of the module header. A line that holds several statements (a table of case
items) is not a site, since a site takes one statement: it is listed in mutants.json
(lines_without_mutant) and in the printed summary, and the unit checks those constants another way (inspection).
A mutant that makes the count of a replication {(n){...}} negative, as computed from the localparams of its
module, is dropped and listed (dropped): VCS stops on such a count, and one compile holds every mutant.

Files named by --skip (unit.json mutation.skip_files: files given to the design root and not written by the RTL
branch, such as a generated register file) are copied unchanged and get no mutant. A file the
filelist names outside --rtl (src/reuse/: copies of reused modules that a unit instantiates) is read at that
path from the design root and must be named by --skip.

Usage: mutate.py --rtl src/rtl --out work/mutation [--max-per-site 8] [--skip a.sv,b.sv]
       -> <out>/rtl/*.sv, <out>/rtl/filelist.f, <out>/mutants.json
"""
import argparse
import json
import os
import re

MAX_PER_SITE = 8
KW = {"if", "else", "begin", "end", "case", "endcase", "unique", "priority", "default", "for", "assign", "always_ff",
      "always_comb", "function", "endfunction", "return", "module", "endmodule", "localparam", "parameter", "logic",
      "wire", "input", "output", "typedef", "enum", "int", "automatic", "initial"}


def reqs_in(text):
    out = set()
    for a, b in re.findall(r"REQ-(\d{3})\s+to\s+REQ-(\d{3})", text):
        out.update(f"REQ-{n:03d}" for n in range(int(a), int(b) + 1))
    out.update(re.findall(r"REQ-\d{3}", text))
    return out


def split_comment(line):
    i = line.find("//")
    return (line, "") if i < 0 else (line[:i], line[i:])


def depth0_positions(expr):
    """Indices of expr outside [] brackets and outside literal prefixes."""
    pos, d = [], 0
    for i, c in enumerate(expr):
        if c == "[":
            d += 1
        elif c == "]":
            d -= 1
        elif d == 0:
            pos.append(i)
    return set(pos)


def expr_mutants(expr):
    """(kind, mutated expr) for one expression, one change each."""
    out = []
    ok = depth0_positions(expr)
    i = 0
    n = len(expr)
    while i < n:
        if i not in ok:
            i += 1
            continue
        two = expr[i:i + 2]
        prev = expr[:i].rstrip()[-1:] if expr[:i].strip() else ""
        nxt = expr[i + 1:i + 2]
        if two in ("==", "!=", "&&", "||", "<=", ">="):
            rep = {"==": "!=", "!=": "==", "&&": "||", "||": "&&", "<=": "<", ">=": ">"}[two]
            out.append((f"op {two}->{rep}", expr[:i] + rep + expr[i + 2:]))
            i += 2
            continue
        c = expr[i]
        if c in "<>" and nxt not in "<>=" and prev not in "<>":
            out.append((f"op {c}->{c}=", expr[:i] + c + "=" + expr[i + 1:]))
        elif c == "^" and nxt != "~" and prev != "~":
            out.append(("op ^->|", expr[:i] + "|" + expr[i + 1:]))
        elif c == "&" and nxt != "&" and prev != "&" and prev != "~":
            out.append(("op &->|", expr[:i] + "|" + expr[i + 1:]))
        elif c == "|" and nxt != "|" and prev != "|" and prev != "~":
            out.append(("op |->&", expr[:i] + "&" + expr[i + 1:]))
        elif c in "+-" and re.match(r"[\w)\]']", prev or " ") and nxt not in ":+-":
            rep = "-" if c == "+" else "+"
            out.append((f"op {c}->{rep}", expr[:i] + rep + expr[i + 1:]))
        elif c == "!" and nxt != "=":
            out.append(("remove !", expr[:i] + expr[i + 1:]))
        elif c == "~" and nxt not in "^&|":
            out.append(("remove ~", expr[:i] + expr[i + 1:]))
        i += 1
    for m in re.finditer(r"(\d+)'([bdh])([0-9a-fA-F_]+)|'([01])\b|(?<![\w'.])(\d+)(?![\w'.])", expr):
        if m.start() not in ok:
            continue
        if m.group(1):
            w, base, val = int(m.group(1)), m.group(2), m.group(3).replace("_", "")
            if base == "b":
                newv = val[:-1] + ("0" if val[-1] == "1" else "1")
            else:
                v = int(val, 16 if base == "h" else 10)
                v2 = v + 1 if v + 1 < (1 << w) else v - 1
                newv = format(v2, "x" if base == "h" else "d")
            rep = f"{w}'{base}{newv}"
        elif m.group(4):
            rep = "'1" if m.group(4) == "0" else "'0"
        else:
            rep = str(int(m.group(5)) + 1)
        out.append((f"const {m.group(0)}->{rep}", expr[:m.start()] + rep + expr[m.end():]))
    return out


def const_value(expr, params, depth=0):
    """Integer value of a constant expression of literals and localparams, or None when it cannot be evaluated."""
    if depth > 8:
        return None
    lit = re.compile(r"(\d+)?'[sS]?([bdhBDH])([0-9a-fA-F_]+)")
    e = lit.sub(lambda m: str(int(m.group(3).replace("_", ""), {"b": 2, "d": 10, "h": 16}[m.group(2).lower()])), expr)
    for name in set(re.findall(r"[A-Za-z_]\w*", e)):
        if name not in params:
            return None
        v = const_value(params[name], params, depth + 1)
        if v is None:
            return None
        e = re.sub(rf"\b{name}\b", f"({v})", e)
    if not re.fullmatch(r"[\d\s+\-*/%()]*", e) or not e.strip():
        return None
    try:
        return int(eval(e.replace("/", "//"), {"__builtins__": {}}))
    except (SyntaxError, ZeroDivisionError, TypeError, ValueError):
        return None


def negative_replication(expr, params):
    """True when a replication {(n){...}} of expr has a count that evaluates below 0 (VCS stops on it, and one
    such mutant would stop the compile of the whole schema)."""
    for m in re.finditer(r"\{\s*\(", expr):
        end = match_paren(expr, m.end() - 1)
        if end > 0 and re.match(r"\s*\{", expr[end + 1:]):
            v = const_value(expr[m.end():end], params)
            if v is not None and v < 0:
                return True
    return False


def module_params(text):
    """localparam name -> value text (parameters are left out: an instance may change them)."""
    return {m.group(1): m.group(2).strip() for m in re.finditer(
        r"\blocalparam\b(?:\s+(?:logic|int|integer|bit|unsigned|signed)\b)*(?:\s*\[[^\]]*\])?\s*(\w+)\s*=\s*([^,;\n]+)",
        text)}


def match_paren(s, i):
    """Index of the parenthesis that closes the one at s[i]."""
    d = 0
    for j in range(i, len(s)):
        if s[j] == "(":
            d += 1
        elif s[j] == ")":
            d -= 1
            if d == 0:
                return j
    return -1


class Schema:
    def __init__(self, max_per_site=MAX_PER_SITE):
        self.mutants = []
        self.max = max_per_site
        self.multi = []
        self.params = {}
        self.dropped = []

    def valid(self, muts, file, line):
        """Mutants of one site without those whose replication count becomes negative (listed as dropped)."""
        out = []
        for kind, mut in muts:
            if negative_replication(mut, self.params):
                self.dropped.append(f"{file}:{line} {kind}")
            else:
                out.append((kind, mut))
        return out

    def new(self, kind, file, line, orig, mut, reqs):
        mid = len(self.mutants) + 1
        self.mutants.append({"id": mid, "kind": kind, "file": file, "line": line, "original": orig.strip(),
                             "mutated": mut.strip(), "req_ids": sorted(reqs)})
        return mid

    def wrap(self, orig, variants):
        """Expression that selects the mutated variants by +MUT."""
        e = f"({orig})"
        for mid, v in reversed(variants):
            e = f"((mut_sel == 32'd{mid}) ? ({v}) : {e})"
        return e

    def stmt(self, text, file, line, reqs, procedural):
        """text: 'lhs = rhs;' or 'lhs <= rhs;' (no comment). Returns the schema text."""
        m = re.match(r"^(\s*)(assign\s+)?([\w.\[\]:+\-' ]+?)\s*(<=|=)\s*(.*);\s*$", text, re.S)
        if not m or m.group(3).split("[")[0].strip() in KW:
            return text
        ind, asg, lhs, op, rhs = m.groups()
        variants = []
        for kind, mut in self.valid(expr_mutants(rhs), file, line)[:self.max]:
            mid = self.new(kind, file, line, f"{lhs} {op} {rhs};", f"{lhs} {op} {mut};", reqs)
            variants.append((mid, mut))
        if op == "<=" and procedural and re.match(r"^reg_\w+$", lhs.strip()):
            mid = self.new("stuck register", file, line, f"{lhs} {op} {rhs};", f"{lhs} {op} {lhs};", reqs)
            variants.append((mid, lhs.strip()))
        if not variants:
            return text
        return f"{ind}{asg or ''}{lhs} {op} {self.wrap(rhs, variants)};"

    def cond(self, text, file, line, reqs, start):
        """Condition in parentheses at text[start]; returns (new text, index after the condition)."""
        end = match_paren(text, start)
        if end < 0:
            return text, len(text)
        c = text[start + 1:end]
        variants = []
        for kind, mut in self.valid(expr_mutants(c), file, line)[:self.max - 1]:
            mid = self.new("cond " + kind, file, line, c, mut, reqs)
            variants.append((mid, mut))
        if not re.match(r"^\s*!\s*[\w.\[\]:]+\s*$", c):   # !x: the removal of ! is already the negation
            mid = self.new("cond negated", file, line, c, f"!({c})", reqs)
            variants.append((mid, f"!({c})"))
        new = self.wrap(c, variants)
        return text[:start] + "(" + new + ")" + text[end + 1:], start + len(new) + 2


def process(path, sch):
    name = os.path.basename(path)
    src = open(path, encoding="utf-8").read().split("\n")
    header_reqs = reqs_in("\n".join(src[:20]))
    sch.params = module_params("\n".join(split_comment(s)[0] for s in src))
    out = list(src)
    pending, block_reqs, depth, in_block, in_header = set(), set(), 0, False, True
    inserted = False
    i = 0
    while i < len(src):
        code, com = split_comment(src[i])
        stripped = code.strip()
        if in_header:
            if re.match(r"^\);", stripped):
                in_header = False
                if not inserted:
                    out[i] = src[i] + ("\n  // Mutant selection of the mutation analysis (verification copy only)\n"
                                       "  int unsigned mut_sel;\n"
                                       "  initial begin\n"
                                       "    if (!$value$plusargs(\"MUT=%d\", mut_sel)) mut_sel = 0;\n"
                                       "  end")
                    inserted = True
            i += 1
            continue
        if not stripped:
            if com:
                pending |= reqs_in(com)
                if in_block:
                    block_reqs |= reqs_in(com)
            else:
                if not in_block:
                    pending = set()
            i += 1
            continue
        head = re.match(r"^(always_ff|always_comb|function)\b", stripped)
        if head and not in_block:
            in_block, depth = True, 0
            block_reqs = pending | reqs_in(com)
            pending = set()
        if in_block:
            block_reqs |= reqs_in(com)
        reqs = (block_reqs if in_block else pending | reqs_in(com)) or header_reqs
        # gather a statement that continues on the next lines
        j = i
        text = code
        if (re.match(r"^\s*(assign\b|[\w.\[\]:+\-' ]+\s*(<=|=)\s)", code) and ";" not in code
                and not re.match(r"^\s*(localparam|parameter|logic|wire|input|output|int)\b", code)):
            while j + 1 < len(src) and ";" not in split_comment(src[j])[0]:
                j += 1
                text = text.rstrip() + " " + split_comment(src[j])[0].strip()
        is_assign = stripped.startswith("assign ")
        procedural = in_block
        new = text
        if (in_block or is_assign) and not head and not re.match(r"^(localparam|logic|wire|int)\b", stripped):
            m = re.match(r"^(\s*)((?:else\s+)?if\s*)\(", text)
            mc = re.match(r"^(\s*)((?:unique\s+|priority\s+)?case\s*)\(", text)
            if m or mc:
                mm = m or mc
                new, after = sch.cond(text, name, i + 1, reqs, mm.end() - 1)
                rest = new[after:]
                if rest.strip() and rest.strip() not in ("begin",) and "=" in rest:
                    new = new[:after] + " " + sch.stmt(rest.strip(), name, i + 1, reqs, procedural).strip()
            elif re.match(r"^\s*(begin|end|else|endcase|endfunction|default\s*:\s*begin)\b", text):
                pass
            elif text.count(";") > 1 and not re.match(r"^\s*for\b", text):
                sch.multi.append(f"{name}:{i + 1}")
            else:
                lab = re.match(r"^(\s*[\w', ]+:\s*)(?=[\w.\[\]]+\s*(<=|=)[^=])", text)
                if lab and "?" not in text[:lab.end()] and "begin" not in text:
                    new = lab.group(1) + sch.stmt(text[lab.end():], name, i + 1, reqs, procedural).strip()
                elif "begin" not in text:
                    new = sch.stmt(text, name, i + 1, reqs, procedural)
        if new != text or j > i:
            out[i] = new + (" " + com if com and j == i else "")
            for k in range(i + 1, j + 1):
                out[k] = ""
        if in_block:
            depth += len(re.findall(r"\bbegin\b", code)) + (1 if head and head.group(1) == "function" else 0)
            for k in range(i + 1, j + 1):
                depth += len(re.findall(r"\bbegin\b", split_comment(src[k])[0]))
            depth -= len(re.findall(r"\bend\b", code)) + (1 if re.search(r"\bendfunction\b", code) else 0)
            if depth <= 0 and not head:
                in_block, block_reqs = False, set()
            elif depth <= 0 and head and "begin" not in code and head.group(1) != "function":
                pass
        if is_assign and ";" in text:
            pending = set()
        i = j + 1
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rtl", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-per-site", type=int, default=MAX_PER_SITE,
                    help="mutants per site at most (unit.json mutation.max_per_site)")
    ap.add_argument("--skip", default="", help="file names copied without mutant, comma separated (unit.json "
                    "mutation.skip_files)")
    a = ap.parse_args()
    skip = {s for s in a.skip.split(",") if s}
    os.makedirs(os.path.join(a.out, "rtl"), exist_ok=True)
    order = [ln.strip() for ln in open(os.path.join(a.rtl, "filelist.f")) if ln.strip()]
    sch = Schema(a.max_per_site)
    files = []
    for rel in order:
        name = os.path.basename(rel)
        src = os.path.join(a.rtl, name)
        if not os.path.isfile(src) and os.path.isfile(rel):      # given outside src/rtl (src/reuse/)
            if name not in skip:
                raise SystemExit(f"mutate.py: {rel} is outside {a.rtl} and not named by --skip")
            src = rel
        text = open(src, encoding="utf-8").read() if name in skip else process(src, sch)
        dst = os.path.join(a.out, "rtl", name)
        open(dst, "w", encoding="utf-8").write(text)
        files.append(dst)
    open(os.path.join(a.out, "rtl", "filelist.f"), "w").write("".join(f"{f}\n" for f in files))
    json.dump({"source": a.rtl, "mutants": sch.mutants, "lines_without_mutant": sch.multi, "dropped": sch.dropped},
              open(os.path.join(a.out, "mutants.json"), "w"), indent=1)
    open(os.path.join(a.out, "mutant_ids.txt"), "w").write("".join(f"{m['id']}\n" for m in sch.mutants))
    per = {}
    for m in sch.mutants:
        per[m["file"]] = per.get(m["file"], 0) + 1
    print(f"{len(sch.mutants)} mutants: {per}" + (f"; copied without mutant: {sorted(skip)}" if skip else "")
          + (f"; {len(sch.multi)} lines with several statements left without mutant" if sch.multi else "")
          + (f"; {len(sch.dropped)} mutants dropped (negative replication count)" if sch.dropped else ""))


if __name__ == "__main__":
    main()
