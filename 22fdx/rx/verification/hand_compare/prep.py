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
# Created Date    : 2026-12-01
# Description     : Builders of the differential comparison of S5 (verification/PLAN_CFG_STATUS.md section 9):
#                   the renamed hand side with the proof that the rename is mechanical (rule Q6), the package
#                   copy, the mutant copies of the unit (rule Q5) and the manifest (rule Q7).
#-------------------------------------------------------------------------------
"""Builders of the differential comparison of S5 (verification/PLAN_CFG_STATUS.md section 9).

  prep.py hand --src F --out F       copy of the hand-written Block No. 8 with the module names of RENAME; proof:
                                     no new name is in the source, the reverse rename gives the source back byte
                                     for byte, every changed line differs by the names only; the proof is
                                     written beside the copy (<out>.proof.txt)
  prep.py pkg --patch F --pkg F --out F
                                     the hunks of the patch for ftel_dphy_rx_pkg.sv only, applied with patch -F0
                                     (no fuzz) to a copy of the package
  prep.py mutants --results F --flow-src D --out D UNIT_FILE...
                                     one folder per killed mutant of the records: copies of the unit files with
                                     the module prefix m_mut_ and the one line of the mutant replaced; the line of
                                     a record (a line of the file of the flow, --flow-src) maps to the line of the
                                     repository file through an equal block only; proof: the copy differs from the
                                     renamed unit in that line only; D/ids.txt lists them
  prep.py manifest --out F --step S --status P [--set K=V]... FILE...
                                     add a step and the sha256 of FILE... to the manifest
  prep.py selftest
Exit status: 0 = done, 1 = a proof or a check fails.
"""
import argparse
import datetime
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RX = os.path.dirname(os.path.dirname(HERE))
# names of the hand-written file (outside the repository, kept as written on 2026-11-26) -> names of this compile
RENAME = {"m_fpt_dphy_rx_cfg_status": "m_hand_dphy_rx_cfg_status",
          "m_fpt_dphy_rx_sync": "m_ftel_dphy_rx_sync",
          "m_fpt_dphy_rx_rst_sync": "m_ftel_dphy_rx_rst_sync"}
UNIT_PREFIX, MUT_PREFIX = "m_ftel_dphy_rx_cfg_status", "m_mut_dphy_rx_cfg_status"
PKG = "22fdx/rx/digital/logical/ftel_dphy_rx_pkg.sv"


class Fail(Exception):
    pass


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def rename(text, mapping):
    """Whole-token rename."""
    rx = re.compile(r"\b(" + "|".join(sorted(map(re.escape, mapping), key=len, reverse=True)) + r")\b")
    return rx.sub(lambda m: mapping[m.group(1)], text)


# ---------------------------------------------------------------- hand side
def hand(src_text):
    """(renamed text, proof lines) or Fail."""
    for new in RENAME.values():
        if re.search(rf"\b{re.escape(new)}\b", src_text):
            raise Fail(f"the source already names {new}: the reverse rename would not be unique")
    out = rename(src_text, RENAME)
    back = rename(out, {v: k for k, v in RENAME.items()})
    if back != src_text:
        raise Fail("the reverse rename does not give the source back")
    a, b = src_text.split("\n"), out.split("\n")
    if len(a) != len(b):
        raise Fail("the line count changed")
    proof = [f"source sha256 {hashlib.sha256(src_text.encode()).hexdigest()}",
             f"copy   sha256 {hashlib.sha256(out.encode()).hexdigest()}",
             "rename (whole tokens): " + ", ".join(f"{k} -> {v}" for k, v in RENAME.items()),
             "reverse rename of the copy == source, byte for byte: yes", f"lines: {len(a)}, changed:"]
    n = 0
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            n += 1
            names = sorted({k for k in RENAME if re.search(rf"\b{re.escape(k)}\b", x)})
            if rename(x, RENAME) != y:
                raise Fail(f"line {i} differs by more than the names")
            proof.append(f"  {i}: {', '.join(names)}")
    left = sorted(set(re.findall(r"\bm_fpt_\w+", out)))
    proof.append(f"{n} lines changed, by the names only")
    proof.append("old-prefix names left (not module instances of this compile): " + (", ".join(left) or "none"))
    return out, proof


# ---------------------------------------------------------------- package copy
def pkg(patch_text, pkg_path, out_path):
    blocks, cur = [], None
    for line in patch_text.splitlines(keepends=True):
        if line.startswith("diff --git "):
            cur = [line]
            blocks.append(cur)
        elif cur is not None:
            cur.append(line)
    sel = [b for b in blocks if b[0].rstrip().endswith(f" b/{PKG}")]
    if len(sel) != 1:
        raise Fail(f"the patch has {len(sel)} sections for {PKG}")
    hunk = "".join(sel[0])
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    shutil.copyfile(pkg_path, out_path)
    with tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False) as fh:
        fh.write(hunk)
    try:
        r = subprocess.run(["patch", "-F0", "--no-backup-if-mismatch", "-r", "-", out_path, fh.name],
                           capture_output=True, text=True)
    finally:
        os.unlink(fh.name)
    if r.returncode:
        raise Fail(f"patch failed: {r.stdout.strip()} {r.stderr.strip()}")
    return [f"package {os.path.basename(pkg_path)} sha256 {sha256(pkg_path)}",
            f"hunks of {PKG}: {hunk.count(chr(10) + '@@')}", f"copy sha256 {sha256(out_path)}"] + \
        [f"patch: {x}" for x in r.stdout.strip().splitlines()]


# ---------------------------------------------------------------- mutants
def mutant_rename(text):
    return re.sub(rf"\b{UNIT_PREFIX}(\w*)\b", lambda m: MUT_PREFIX + m.group(1), text)


def line_map(flow_lines, repo_lines):
    """Line index of the flow file -> line index of the repository file, for the lines in blocks that are equal
    in both (the import adds a header and rewrites header lines; the code lines stay as they are)."""
    sm = difflib.SequenceMatcher(None, flow_lines, repo_lines, autojunk=False)
    return {b.a + k: b.b + k for b in sm.get_matching_blocks() for k in range(b.size)}


def find_statement(lines, j, original):
    """(number of lines L, collapsed text) of the statement that starts on line j and holds the original text
    once, white space collapsed as the mutation tool of the flow compares it; at most 6 lines."""
    want = " ".join(original.split())
    for n in range(1, 7):
        seg = lines[j:j + n]
        if len(seg) < n:
            break
        flat = " ".join(" ".join(seg).split())
        c = flat.count(want)
        if c > 1:
            raise Fail(f"line {j + 1}: the original text occurs {c} times")
        if c == 1:
            if n > 1 and any("//" in x for x in seg):
                raise Fail(f"lines {j + 1} to {j + n}: a comment inside the statement")
            return n, flat
        if ";" in flat:                     # the statement that starts on line j ends here without the text
            break
    raise Fail(f"line {j + 1}: the original text is not on the line or the statement that starts there")


def mutants(records, unit_files, out, flow_src):
    """One folder per killed mutant; returns the ids. The line of a record is a line of the file of the flow
    (flow_src); its statement maps to lines of the repository file only through an equal block. A one-line
    statement that holds the original text verbatim keeps its layout; any other is written on one line, white
    space collapsed."""
    texts = {os.path.basename(f): open(f).read() for f in unit_files}
    ids = []
    for m in records:
        if m.get("status") != "killed":
            continue
        f = m["file"]
        if f not in texts:
            raise Fail(f"mutant {m['id']}: {f} is not a unit file")
        flow = open(os.path.join(flow_src, f)).read().split("\n")
        lines = texts[f].split("\n")
        j = m["line"] - 1
        if not 0 <= j < len(flow):
            raise Fail(f"mutant {m['id']}: line {m['line']} is not in {f} of the flow")
        try:
            n, flat = find_statement(flow, j, m["original"])
        except Fail as e:
            raise Fail(f"mutant {m['id']}: {f} of the flow, {e}")
        lm = line_map(flow, lines)
        i = lm.get(j)
        if i is None or any(lm.get(j + k) != i + k for k in range(n)):
            raise Fail(f"mutant {m['id']}: lines {m['line']} to {m['line'] + n - 1} of {f} of the flow have no equal "
                       f"lines in the repository")
        mut = list(lines)
        if n == 1 and lines[i].count(m["original"]) == 1:
            new_seg = [lines[i].replace(m["original"], m["mutated"])]
        else:
            indent = lines[i][:len(lines[i]) - len(lines[i].lstrip())]
            new_seg = [indent + flat.replace(" ".join(m["original"].split()), " ".join(m["mutated"].split()))]
        mut[i:i + n] = new_seg
        d = os.path.join(out, str(m["id"]))
        os.makedirs(d, exist_ok=True)
        for g, t in texts.items():
            ref = mutant_rename(t)
            new = mutant_rename("\n".join(mut)) if g == f else ref
            diff = [x for x in difflib.unified_diff(ref.split("\n"), new.split("\n"), lineterm="", n=0)
                    if x.startswith(("+", "-")) and not x.startswith(("+++", "---"))]
            want = (n, 1) if g == f else (0, 0)
            got = (sum(x.startswith("-") for x in diff), sum(x.startswith("+") for x in diff))
            if got != want:
                raise Fail(f"mutant {m['id']}: {g} differs from the renamed unit in {got[0]} removed and {got[1]} "
                           f"added lines, not {want[0]} and {want[1]}")
            open(os.path.join(d, mutant_rename(g)), "w").write(new)
        rec = {k: m.get(k) for k in ("id", "kind", "file", "line", "original", "mutated", "req_ids", "killed_by")}
        rec["repo_lines"] = f"{i + 1} to {i + n}" if n > 1 else str(i + 1)
        json.dump(rec, open(os.path.join(d, "mutant.json"), "w"), indent=1)
        ids.append(m["id"])
    open(os.path.join(out, "ids.txt"), "w").write("".join(f"{i}\n" for i in ids))
    return ids


# ---------------------------------------------------------------- manifest
def show(path):
    path = os.path.abspath(path)
    work = os.environ.get("FTEL_RTL_WORK")
    if path.startswith(RX + os.sep):
        return os.path.relpath(path, RX)
    if work and path.startswith(os.path.abspath(work) + os.sep):
        return "$FTEL_RTL_WORK/" + os.path.relpath(path, work)
    return path


def manifest(out, step, status, sets, files):
    m = json.load(open(out)) if os.path.isfile(out) else {"about": "Manifest of the differential comparison of S5 "
                                                                     "(rule Q7): inputs, steps, versions"}
    head = subprocess.run(["git", "-C", RX, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", RX, "status", "--porcelain", "--", "."], capture_output=True,
                           text=True).stdout.splitlines()
    m.setdefault("steps", {})[step] = {"status": status, "time": datetime.datetime.now().isoformat(timespec="seconds"),
                                       "git_head": head, "uncommitted_in_22fdx_rx": len(dirty)}
    for kv in sets:
        k, _, v = kv.partition("=")
        m.setdefault("settings", {})[k] = v
    for f in files:
        if os.path.isfile(f):
            m.setdefault("files", {})[show(f)] = sha256(f)
    json.dump(m, open(out, "w"), indent=1, sort_keys=True)


# ---------------------------------------------------------------- selftest
def selftest():
    res = []

    def ok(name, cond):
        res.append(bool(cond))
        print(f"selftest: {'PASS' if cond else 'FAIL'} {name}")

    old = list(RENAME)
    src = (f"module {old[0]} (\n  input logic a\n);\n  {old[1]} #(.W(1)) u_s ();\n  {old[2]} u_r ();\n"
           f"  // {old[0]}_x stays, {old[0]} in a comment goes\nendmodule\n")
    out, proof = hand(src)
    ok("hand: the names change, a longer token does not", f"{old[0]}_x" in out and old[1] not in out
       and RENAME[old[0]] in out)
    ok("hand: the proof lists the changed lines", any(x.strip().startswith("1:") for x in proof)
       and "4 lines changed, by the names only" in proof)
    try:
        hand(src + f"// {RENAME[old[1]]}\n")
        ok("hand: a source that already holds a new name is refused", False)
    except Fail:
        ok("hand: a source that already holds a new name is refused", True)
    t = tempfile.mkdtemp(prefix="prep_selftest_")
    try:
        fl, rp = os.path.join(t, "flow"), os.path.join(t, "repo")
        os.makedirs(fl)
        os.makedirs(rp)
        body1 = f"/* Author : x (user) */\nmodule {UNIT_PREFIX};\n  {UNIT_PREFIX}_evt u_e ();\n  assign a = b ^ c;\n" \
                "  assign q  = (r &\n               s);\n  assign v = (w &   // note\n              z);\nendmodule\n"
        body2 = f"module {UNIT_PREFIX}_evt;\n  assign d = e & f;\nendmodule\n"
        open(os.path.join(fl, f"{UNIT_PREFIX}.sv"), "w").write(body1)
        open(os.path.join(fl, f"{UNIT_PREFIX}_evt.sv"), "w").write(body2)
        u1 = os.path.join(rp, f"{UNIT_PREFIX}.sv")
        u2 = os.path.join(rp, f"{UNIT_PREFIX}_evt.sv")
        open(u1, "w").write("// header\n// added\n" + body1.replace("x (user)", "x"))
        open(u2, "w").write("// header\n// added\n" + body2)
        recs = [{"id": 1, "status": "killed", "file": os.path.basename(u1), "line": 4, "original": "b ^ c",
                 "mutated": "b | c"},
                {"id": 2, "status": "survived", "file": os.path.basename(u2), "line": 2, "original": "e & f",
                 "mutated": "e | f"},
                {"id": 3, "status": "killed", "file": os.path.basename(u2), "line": 2, "original": "e & f",
                 "mutated": "e | f"},
                {"id": 4, "status": "killed", "file": os.path.basename(u1), "line": 5, "original": "q = (r & s);",
                 "mutated": "q = (r | s);"}]
        o = os.path.join(t, "mut")
        ids = mutants(recs, [u1, u2], o, fl)
        ok("mutants: the killed ones only", ids == [1, 3, 4])
        m4 = open(os.path.join(o, "4", f"{MUT_PREFIX}.sv")).read()
        ok("mutants: a statement over two lines, compared with white space collapsed, becomes one line",
           "\n  assign q = (r | s);\n  assign v" in m4
           and json.load(open(os.path.join(o, "4", "mutant.json")))["repo_lines"] == "7 to 8")
        try:
            mutants([dict(recs[3], line=7, original="v = (w & z);", mutated="v = (w | z);")], [u1, u2],
                    os.path.join(t, "b3"), fl)
            ok("mutants: a statement over two lines with a comment inside is refused", False)
        except Fail:
            ok("mutants: a statement over two lines with a comment inside is refused", True)
        m1 = open(os.path.join(o, "1", f"{MUT_PREFIX}.sv")).read()
        ok("mutants: the line is replaced and the modules renamed", "b | c" in m1 and f"{MUT_PREFIX}_evt u_e" in m1
           and UNIT_PREFIX not in m1)
        ok("mutants: a flow line maps to the repository line past an added header",
           json.load(open(os.path.join(o, "1", "mutant.json")))["repo_lines"] == "6")
        try:
            mutants([dict(recs[0], line=3)], [u1, u2], os.path.join(t, "bad"), fl)
            ok("mutants: an original text not on its line is refused", False)
        except Fail:
            ok("mutants: an original text not on its line is refused", True)
        try:
            mutants([dict(recs[0], line=1, original="x (user)", mutated="y")], [u1, u2], os.path.join(t, "b2"), fl)
            ok("mutants: a flow line that the import rewrote is refused", False)
        except Fail:
            ok("mutants: a flow line that the import rewrote is refused", True)
        p = os.path.join(t, "pkg.sv")
        open(p, "w").write("package p;\n  localparam int A = 1;\nendpackage\n")
        patch_text = ("diff --git a/x/other.md b/x/other.md\n--- a/x/other.md\n+++ b/x/other.md\n@@ -1 +1 @@\n-a\n+b\n"
                      f"diff --git a/{PKG} b/{PKG}\n--- a/{PKG}\n+++ b/{PKG}\n@@ -1,3 +1,4 @@\n package p;\n"
                      "   localparam int A = 1;\n+  localparam int B = 2;\n endpackage\n")
        pkg(patch_text, p, os.path.join(t, "copy", "pkg.sv"))
        ok("pkg: only the package hunks, applied to the copy", "int B = 2" in open(os.path.join(t, "copy", "pkg.sv"))
           .read() and "int B" not in open(p).read())
        try:
            pkg(patch_text.replace("localparam int A = 1;\n+", "localparam int A = 9;\n+"), p, os.path.join(t, "c2.sv"))
            ok("pkg: a hunk that does not apply without fuzz is refused", False)
        except Fail:
            ok("pkg: a hunk that does not apply without fuzz is refused", True)
    finally:
        shutil.rmtree(t, ignore_errors=True)
    print(f"selftest: {sum(res)}/{len(res)} PASS")
    return 0 if all(res) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("hand")
    a.add_argument("--src", required=True)
    a.add_argument("--out", required=True)
    a = sub.add_parser("pkg")
    a.add_argument("--patch", required=True)
    a.add_argument("--pkg", required=True)
    a.add_argument("--out", required=True)
    a = sub.add_parser("mutants")
    a.add_argument("--results", required=True)
    a.add_argument("--flow-src", required=True, help="folder of the unit files of the flow (the lines of the records)")
    a.add_argument("--out", required=True)
    a.add_argument("unit", nargs="+")
    a = sub.add_parser("manifest")
    a.add_argument("--out", required=True)
    a.add_argument("--step", required=True)
    a.add_argument("--status", required=True)
    a.add_argument("--set", action="append", default=[])
    a.add_argument("files", nargs="*")
    sub.add_parser("selftest")
    args = ap.parse_args()
    try:
        if args.cmd == "selftest":
            sys.exit(selftest())
        if args.cmd == "hand":
            out, proof = hand(open(args.src).read())
            os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
            open(args.out, "w").write(out)
            open(args.out + ".proof.txt", "w").write("\n".join(proof) + "\n")
            print("\n".join(f"prep hand: {x}" for x in proof))
        elif args.cmd == "pkg":
            info = pkg(open(args.patch).read(), args.pkg, args.out)
            open(args.out + ".proof.txt", "w").write("\n".join(info) + "\n")
            print("\n".join(f"prep pkg: {x}" for x in info))
        elif args.cmd == "mutants":
            ids = mutants(json.load(open(args.results))["mutants"], args.unit, args.out, args.flow_src)
            print(f"prep mutants: {len(ids)} killed mutants built, each one line from the renamed unit: {ids}")
        else:
            manifest(args.out, args.step, args.status, args.set, args.files)
    except Fail as e:
        print(f"prep {args.cmd}: FAIL {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
