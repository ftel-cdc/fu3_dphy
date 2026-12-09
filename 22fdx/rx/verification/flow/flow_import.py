#!/usr/bin/env python3
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Origin          : the import tool of the flow kit of the reference IP of the in-house RTL flow, adapted on
#                   2026-11-28 by Ho Khanh Linh (linhhk26@fpt.com) to 22fdx/rx (LOCK.json, kind adapted, with
#                   the reasons).
#-------------------------------------------------------------------------------
"""Import of one unit from the design root of the RTL flow into 22fdx/rx.

The flow runs outside this repository (verification/flow/RUNBOOK.md). After Gate 5, signed by the HW owner, this
script copies:
  src/rtl/m_ftel_dphy_rx_<unit>*.sv        -> digital/logical/ or top/logical/, the HAS of the block file deciding
                                              (+ logical/filelist_<unit>.f; the filelists of the IP are not touched)
  src/rtl/*.sv of a unit verified in place -> not copied: the manifest of its block file names that RTL under
                                              rtl_in_place, and it stays in <target>/logical/ as it is (RULE_DELTA
                                              RD-20); each file must equal its copy in the root byte for byte; the record
                                              keeps its sha256 under "rtl_in_place"; no filelist_<unit>.f is written
  src/reuse/*.sv named by src/rtl/filelist.f -> not copied: each is a cell of the IP (REUSE), or for a unit verified in
                                              place one of its two packages (PACKAGES), byte for byte its file in
                                              digital/logical/; the record keeps its sha256 under "reuse"
  src/reuse/ generated files (GIVEN)       -> digital/logical/ byte for byte, once each equals a fresh generation of
                                              verification/flow/csr_gen.py; first in filelist_<unit>.f; the record
                                              keeps its sha256 under "given"
  src/tb, src/sva, src/verification sources -> verification/<unit>/ (its Makefile is kept here, never imported)
  the sources of the flow itself           -> verification/<unit>/flow/ (build scripts, records of gates)
With --sources-only only the last line, before the last gate, so that a unit can be resumed from the repository;
a full import without Gate 5 approved in schemas/rtm.json stops and writes nothing (PLAN_VERIF_FLOW.md, rule 5).
On the way:
  - the values of the header lines "AI Flow" and "AI Flow Page" name the flow of this repository, a suffix
    " (user)" after the Author is removed (RULE_DELTA RD-11), and the repository copyright is put above the header
    of every RTL file;
  - the simulation macro of the flow becomes FTEL_SIGNOFF, the define of the PD flow;
  - every written file is scanned with the private token list of verification/token_scan.py (case-insensitive,
    with the values of the .env files), given by --tokens or $FTEL_PRIVATE_TOKENS; a hit stops the import and
    writes nothing; without the list the scan is skipped and said so, and L0-tokens scans before any commit;
  - in the sources of the flow, its design root becomes $FTEL_RTL_ROOT and its rule files $FTEL_RTL_RULE and
    $FTEL_VER_RULE (os.environ in Python), so that the copies name no private path.
verification/flow/import.json records the commit of the flow, the gates, the results and the sha256 of every file.

Usage:
  flow_import.py <unit> --flow-root DIR [--tokens FILE]    import
  flow_import.py <unit> --flow-root DIR --sources-only     sources of the flow only, before the last gate
  flow_import.py <unit> --check                            the files in the repository match the record
  flow_import.py <unit> --rules                            verification/flow/rule_check.py on its imported RTL, as
                                                           the repository holds it, generated files aside: the
                                                           rules of the flow stand in for check_rtl_rules.py of the
                                                           IP, which skips imported files (RULE_DELTA section 4);
                                                           a unit verified in place passes it with a note: the
                                                           rules of the IP apply to its RTL (RD-20)
  flow_import.py <unit> --rewrite [--tokens FILE]          the rewrites applied again to its imported RTL
  flow_import.py selftest                                  planted cases on a scratch repository and root
  --repo DIR: another copy of 22fdx/rx (default: this one), for the selftest and the toy unit of L1-flow-kit.
Exit status: 0 = done and every check passes, 1 = a check fails, 2 = an input is missing.
"""
import argparse
import ast
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import token_scan                                     # noqa: E402  (verification/token_scan.py)

REPO = os.path.dirname(os.path.dirname(HERE))         # 22fdx/rx; --repo replaces it
PREFIX = "ftel_dphy_rx"
FLOW_NAME = "in-house specification-driven RTL flow"
FLOW_PAGE = "verification/flow/RUNBOOK.md of 22fdx/rx"
COPYRIGHT = """//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This RTL source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
"""
VERIF = {"src/tb": ["*.sv", "*.py", "tests/*.svh"], "src/sva": ["*.sv"], "src/verification": ["dut_adapter.sv"]}
FLOW_SRC = ["Makefile", "rtl.mk", "verif.mk", "work/*.py", "work/gate5_signoff.json", "work/gate5_dashboard.md",
            "work/gate5_evidence.md", "work/decisions.md", "src/rtl/README.md", "src/verification/*", "schemas/*.json",
            "work/explore/*.sh", "work/explore/*.log"]
FLOW_SKIP = {"src/verification/dut_adapter.sv"}
# Generated outside the flow by verification/flow/csr_gen.py from digital/config/ftel_dphy_rx_regmap.yaml (the
# register file of Block No. 8): given read-only to src/reuse/ of the design root by make_root.py (a fresh
# generation, or the file of digital/logical/ once imported), so that the rule check, the inspection and the
# mutation of the flow, which read src/rtl/, leave it out (RULE_DELTA RD-16). The import copies it byte for byte
# into digital/logical/ once it equals a fresh generation, and lists it first in filelist_<unit>.f.
GIVEN = (f"m_{PREFIX}_csr_sync.sv", f"m_{PREFIX}_csr.sv")
# Cells of the IP that a unit instantiates (rtl_rule K10): given read-only to src/reuse/ of the root by make_root.py,
# byte for byte the file of digital/logical/, never copied back.
REUSE_DIR = "src/reuse"
REUSE = tuple(f"m_{PREFIX}_{c}.sv" for c in ("sync", "tsync", "rst_sync", "cg", "clk_inv"))
# The two packages of the IP: given like a cell, and only to a unit whose RTL is verified in place (RULE_DELTA RD-20;
# the flow writes no package, RD-6).
PACKAGES = (f"{PREFIX}_config_pkg.sv", f"{PREFIX}_pkg.sv")
WIP_SRC = ["src/rtl/*.sv", "src/rtl/filelist.f", "src/sva/*.sv", "src/tb/*.sv", "src/tb/*.py", "src/tb/tests/*.svh",
           "src/verification/dut_adapter.sv", "work/rtl/PROGRESS.md"]
RULES = {r"spec_template/[A-Za-z0-9]+_RTL_Design_Rule\.md": "FTEL_RTL_RULE",
         r"spec_template/[A-Za-z0-9]+_Verification_Rule\.md": "FTEL_VER_RULE"}
TARGET_VAR = {"digital": "$DPHY_RX_PATH", "top": "$DPHY_RX_TOP_PATH"}


def record_path():
    return os.path.join(REPO, "verification", "flow", "import.json")


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


class Stop(Exception):
    def __init__(self, msg, code=1):
        super().__init__(msg)
        self.code = code


def fail(msg, code=1):
    raise Stop(msg, code)


def target_of(unit):
    """digital or top: the HAS whose blocks/ folder holds the block file of the unit."""
    hits = [k for k in ("digital", "top") if os.path.isfile(os.path.join(REPO, k, "doc", "blocks", f"{PREFIX}_{unit}.md"))]
    if len(hits) != 1:
        fail(f"unit {unit}: {len(hits)} block files {PREFIX}_{unit}.md under digital/doc/blocks and top/doc/blocks", 2)
    return hits[0]


def in_place(unit):
    """Module names of the RTL that a unit verifies in place (RULE_DELTA RD-20): the key rtl_in_place of the manifest
    of its block file. Empty for a unit whose RTL the flow writes. That RTL stays in <target>/logical/ as it is: the
    root gets a read-only copy, the import writes none and records its sha256."""
    import yaml
    path = os.path.join(REPO, target_of(unit), "doc", "blocks", f"{PREFIX}_{unit}.md")
    m = re.match(r"---\n(.*?)\n---\n", open(path, encoding="utf-8").read(), re.S)
    names = ((yaml.safe_load(m.group(1)) if m else None) or {}).get("rtl_in_place") or []
    if not isinstance(names, list) or not all(isinstance(n, str) and re.fullmatch(r"m_\w+", n) for n in names):
        fail(f"{os.path.relpath(path, REPO)}: rtl_in_place takes a list of module names (m_..., without .sv)", 2)
    return names


def rewrite(text, rtl):
    """Header values and simulation macro of the flow replaced; copyright on top of the RTL files."""
    text = re.sub(r"(?m)^(\s*\*\s*AI Flow\s*:).*$", rf"\1 {FLOW_NAME}", text)
    text = re.sub(r"(?m)^(\s*\*\s*AI Flow Page\s*:).*$", rf"\1 {FLOW_PAGE}", text)
    # the Author is the name of the person (RULE_DELTA RD-11); the RTL agent of the flow adds a suffix " (user)"
    text = re.sub(r"(?m)^(\s*\*\s*Author\s*:.*?\S)\s*\(user\)[ \t]*$", r"\1", text)
    text = re.sub(r"\b[A-Z][A-Z0-9]*_SYNTHESIS\b", "FTEL_SIGNOFF", text)
    for pat, var in RULES.items():
        text = re.sub(pat, f"${var}", text)
    if rtl and not text.startswith(COPYRIGHT):
        text = COPYRIGHT + text
    return text


def portable(text, rel, root):
    """Design root and rule files of the flow replaced by variables in a source of the flow."""
    subs = [(re.escape(os.path.abspath(root)), "FTEL_RTL_ROOT")] + list(RULES.items())
    if rel.endswith(".py"):
        for pat, var in subs:
            text = re.sub(f'"{pat}"', f'os.environ["{var}"]', text)
        if any(re.search(pat, text) for pat, _ in subs):
            fail(f"{rel}: a path of the flow is left inside a longer string; build it from ROOT in the flow first")
        text = import_os_first(text)
        compile(text, rel, "exec")
    else:
        for pat, var in subs:
            text = re.sub(pat, f"${var}", text)
    return text


def import_os_first(text):
    """`import os` before the first use of os: the rewrite adds os.environ, and an import further down is too late."""
    tree = ast.parse(text)
    uses = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "os"]
    imps = [n.lineno for n in tree.body if isinstance(n, ast.Import)
            and any(a.name == "os" and a.asname is None for a in n.names)]
    if not uses or (imps and min(imps) < min(uses)):
        return text
    body = tree.body
    at = next((n.lineno for n in body if isinstance(n, ast.Import)
               or (isinstance(n, ast.ImportFrom) and n.module != "__future__")), None)
    if at is None:
        doc = body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
        at = body[0].end_lineno + 1 if doc else 1
    lines = text.splitlines(keepends=True)
    return "".join(lines[:at - 1] + ["import os\n"] + lines[at - 1:])


def flow_sources(unit, root, sources_only):
    out = {}
    held_in_place = bool(in_place(unit))        # its RTL and filelist come from <target>/logical/ (RD-20)
    for pat in FLOW_SRC + (WIP_SRC if sources_only else []):
        for p in sorted(glob.glob(os.path.join(root, pat))):
            rel = os.path.relpath(p, root)
            if (rel in FLOW_SKIP and not sources_only) or not os.path.isfile(p):
                continue
            if rel.startswith("src/rtl/") and (os.path.basename(rel) in GIVEN or held_in_place):
                continue
            out[f"verification/{unit}/flow/{rel}"] = portable(rewrite(open(p, encoding="utf-8").read(), False), rel, root)
    return out


def load_tokens(path):
    if not path:
        print("NOTE no token list: the private scan is skipped; L0-tokens scans before any commit")
        return [], 0
    if not os.path.isfile(path):
        fail(f"token list {path} not found", 2)
    pats = token_scan.load_tokens(path, REPO)
    return pats, sum(k.startswith("list:") for k, _ in pats)


def git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True).stdout.strip()


def not_written(unit, files):
    """Files of verification/<unit>/ that are not in files, except the two that the repository keeps by hand."""
    own = {f"verification/{unit}/Makefile", f"verification/{unit}/flow/unit.json"}
    held = glob.glob(os.path.join(REPO, "verification", unit, "**", "*"), recursive=True)
    return sorted(r for r in (os.path.relpath(p, REPO) for p in held if os.path.isfile(p))
                  if r not in files and r not in own and "__pycache__" not in r)


def rtl_files(unit, root, target):
    flist = os.path.join(root, "src", "rtl", "filelist.f")
    if not os.path.isfile(flist):
        fail(f"no src/rtl/filelist.f of {unit} in {root}", 2)
    lines = [ln.strip() for ln in open(flist, encoding="utf-8") if ln.strip() and not ln.startswith("//")]
    lines = [ln for ln in lines if not ln.startswith("+")]
    reused = [os.path.basename(ln) for ln in lines if os.path.dirname(os.path.normpath(ln)) == REUSE_DIR]
    names = [os.path.basename(ln) for ln in lines if os.path.dirname(os.path.normpath(ln)) != REUSE_DIR]
    held = sorted(os.path.basename(p) for p in glob.glob(os.path.join(root, "src", "rtl", "*.sv")))
    if not names or sorted(names) != held:
        fail(f"src/rtl/filelist.f lists {names}, the folder holds {held}")
    in_rtl = [n for n in names if n in GIVEN]
    if in_rtl:
        fail(f"src/rtl/ holds {in_rtl}: a generated file is given read-only in {REUSE_DIR}/ by make_root.py")
    kept = sorted(f"{m}.sv" for m in in_place(unit))
    if kept and sorted(names) != kept:
        fail(f"src/rtl/ holds {sorted(names)}, the manifest names rtl_in_place {kept}")
    reuse, given, fresh, rtl = {}, {}, None, {}
    out = {}
    for n in reused:
        p, ip = os.path.join(root, REUSE_DIR, n), os.path.join(REPO, "digital", "logical", n)
        if n in GIVEN:
            fresh = fresh or generated()
            if not os.path.isfile(p) or open(p, encoding="utf-8").read() != fresh.get(n):
                fail(f"{REUSE_DIR}/{n} is not the file that verification/flow/csr_gen.py generates from the register "
                     "map now (edited in the root, or the register map changed: make the root again with --update)")
            given[n[:-3]] = sha(fresh[n])
            out[f"{target}/logical/{n}"] = fresh[n]
            continue
        if n in PACKAGES and not kept:
            fail(f"{REUSE_DIR}/{n}: a package of the IP is given only to a unit verified in place (RULE_DELTA RD-6, "
                 "RD-20)")
        what = "package" if n in PACKAGES else "cell"
        if n not in REUSE + PACKAGES or not os.path.isfile(p) or not os.path.isfile(ip) or \
                open(p, "rb").read() != open(ip, "rb").read():
            fail(f"{REUSE_DIR}/{n} is not a {what} of the IP, byte for byte its file in digital/logical/")
        reuse[n[:-3]] = sha(open(ip, "rb").read())
    if kept:                                    # RTL verified in place: compared, recorded, never written (RD-20)
        for n in names:
            p, ip = os.path.join(root, "src", "rtl", n), os.path.join(REPO, target, "logical", n)
            if not os.path.isfile(ip) or open(p, "rb").read() != open(ip, "rb").read():
                fail(f"src/rtl/{n} is not {target}/logical/{n} byte for byte: the RTL of a unit verified in place is "
                     "never edited in the root (RULE_DELTA RD-20); nothing written")
            rtl[n[:-3]] = sha(open(ip, "rb").read())
    else:
        for n in names:
            out[f"{target}/logical/{n}"] = rewrite(open(os.path.join(root, "src", "rtl", n), encoding="utf-8").read(),
                                                   True)
        out[f"{target}/logical/filelist_{unit}.f"] = "".join(
            f"{TARGET_VAR[target]}/logical/{n}\n" for n in [g for g in reused if g in GIVEN] + names)
    for sub, pats in VERIF.items():
        for pat in pats:
            for p in sorted(glob.glob(os.path.join(root, sub, pat))):
                rel = os.path.relpath(p, os.path.join(root, sub))
                out[f"verification/{unit}/{rel}"] = rewrite(open(p, encoding="utf-8").read(), False)
    return out, reuse, given, rtl


def generated():
    """{file name: text} of the register file that verification/flow/csr_gen.py generates from the register map now
    (the pinned generator, run by $FTEL_PYTHON into a temporary folder)."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import csr_gen
    with tempfile.TemporaryDirectory() as t:
        try:
            bad, _, _, paths = csr_gen.generate(csr_gen.load_map(), t)
        except csr_gen.Fail as e:
            fail(f"the register file cannot be generated to compare the given files: {e}", 2)
        if bad:
            fail(f"the generated register file fails the checks of csr_gen.py: {bad}")
        return {os.path.basename(p): open(p, encoding="utf-8").read() for p in paths}


def record_gates(root):
    sch = os.path.join(root, "schemas")
    try:
        ss = json.load(open(os.path.join(sch, "structured_spec.json")))
        ct = json.load(open(os.path.join(sch, "verification_contract.json")))
        vr = json.load(open(os.path.join(sch, "verification_report.json")))
        rtm = json.load(open(os.path.join(sch, "rtm.json")))
    except OSError as exc:
        fail(f"a record of the flow is missing: {exc}", 2)
    return {"spec": ss["source_spec"],
            "gates": {"1": ss["metadata"]["gate_status"], "3a": ct["approval"]["status"],
                      "3b": rtm["metadata"]["gate_3b_approved"], "5": rtm["metadata"]["gate_5_approved"],
                      "note": rtm["metadata"].get("note", "")},
            "results": {"tests": f"{vr['sim_summary']['pass']}/{vr['sim_summary']['total_tc']} pass",
                        "sva_violations": vr["sim_summary"]["sva_violations"],
                        "mutation_global_score": vr["mutation_summary"].get("global_score"),
                        "mutation_killed": f"{vr['mutation_summary'].get('total_killed')}/{vr['mutation_summary'].get('total_mutations')}",
                        "code_coverage": {k: vr["code_coverage"].get(k) for k in ("status", "metric", "baseline_pct")},
                        "eligible_for_signoff": sum(r["eligible_for_signoff"] for r in rtm["requirements"]),
                        "requirements": len(rtm["requirements"]),
                        "signed_off": sum(r["signed_off"] for r in rtm["requirements"])}}


def do_import(unit, root, tokens, sources_only=False):
    target = target_of(unit)
    pats, n_tok = load_tokens(tokens)
    gates = None if sources_only else record_gates(root)
    if gates is not None and gates["gates"]["5"] is not True:
        fail(f"{unit}: Gate 5 is not approved in schemas/rtm.json: only --sources-only may run before it; "
             "nothing written")
    out, reuse, given, rtl = ({}, {}, [], {}) if sources_only else rtl_files(unit, root, target)
    out.update(flow_sources(unit, root, sources_only))
    stale = [] if sources_only else not_written(unit, out)
    if stale:
        fail(f"{unit}: verification/{unit}/ holds files that this import does not write (the work in progress of an "
             f"earlier --sources-only import, or files the root no longer has): {stale}; check that the import "
             "supersedes each one, remove it with git rm, then import again; nothing written")
    hits = [(k, lab) for k, t in out.items() for lab, rx in pats if rx.search(t)]
    if hits:
        fail("private tokens in " + ", ".join(f"{k} ({lab})" for k, lab in hits) + "; nothing written")
    dash = [k for k, t in out.items() if re.search("[\\u2013\\u2014]", t)]
    if dash:
        fail(f"em or en dash in {dash}; nothing written")
    rec = {"unit": unit, "target": target, "stage": "sources" if sources_only else "imported",
           "flow_commit": git(root, "rev-parse", "--short", "HEAD"),
           "flow_branch": git(root, "rev-parse", "--abbrev-ref", "HEAD"),
           "token_patterns_used": n_tok, "files": {}}
    if reuse:
        rec["reuse"] = reuse
    if given:
        rec["given"] = given
    if rtl:
        rec["rtl_in_place"] = rtl
    if gates:
        rec.update(gates)
    for k, t in sorted(out.items()):
        path = os.path.join(REPO, k)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(t)
        rec["files"][k] = sha(t)
    old = json.load(open(record_path())) if os.path.isfile(record_path()) else {}
    old[unit] = rec
    with open(record_path(), "w", encoding="utf-8") as fh:
        json.dump(old, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"wrote {len(out)} files of {unit} ({rec['stage']}, {target}) and verification/flow/import.json "
          f"(flow {rec['flow_commit']} on {rec['flow_branch']})"
          + (f"; RTL verified in place, not written: {len(rtl)} file(s) of {target}/logical/" if rtl else ""))


def do_check(unit):
    if not os.path.isfile(record_path()):
        fail("verification/flow/import.json not found", 2)
    rec = json.load(open(record_path())).get(unit)
    if not rec:
        fail(f"verification/flow/import.json has no record of {unit}", 2)
    bad = []
    for k, h in rec["files"].items():
        p = os.path.join(REPO, k)
        if not os.path.isfile(p) or sha(open(p, "rb").read()) != h:
            bad.append(k)
    extra = not_written(unit, rec["files"])
    for m, h in rec.get("reuse", {}).items():
        p = os.path.join(REPO, "digital", "logical", f"{m}.sv")
        what = "package" if f"{m}.sv" in PACKAGES else "cell"
        if not os.path.isfile(p) or sha(open(p, "rb").read()) != h:
            bad.append(f"digital/logical/{m}.sv ({what} of the IP, changed since the import: verify the unit again)")
    for m, h in rec.get("rtl_in_place", {}).items():
        p = os.path.join(REPO, rec["target"], "logical", f"{m}.sv")
        if not os.path.isfile(p) or sha(open(p, "rb").read()) != h:
            bad.append(f"{rec['target']}/logical/{m}.sv (RTL verified in place, changed since its Gate 5: verify the "
                       "unit again, RULE_DELTA RD-20)")
    if bad or extra:
        fail(f"changed since the import: {bad}; not imported: {extra}")
    print(f"PASS {len(rec['files'])} files of {unit} match verification/flow/import.json (flow {rec['flow_commit']})"
          + (f"; {len(rec['reuse'])} cell(s) or package(s) of the IP unchanged" if rec.get("reuse") else "")
          + (f"; {len(rec['rtl_in_place'])} RTL file(s) verified in place unchanged" if rec.get("rtl_in_place")
             else ""))


def imported(unit):
    """(every record, the imported record of unit) of verification/flow/import.json."""
    if not os.path.isfile(record_path()):
        fail("verification/flow/import.json not found", 2)
    allrec = json.load(open(record_path(), encoding="utf-8"))
    rec = allrec.get(unit)
    if not rec or rec.get("stage") != "imported":
        fail(f"verification/flow/import.json has no imported record of {unit}", 2)
    return allrec, rec


def rule_findings(unit):
    """(files, findings, total line) of verification/flow/rule_check.py on the imported RTL of unit, as it is in the
    repository now: the files of <target>/logical/filelist_<unit>.f but the generated ones (GIVEN, RULE_DELTA RD-16),
    copied into src/rtl/ of a temporary root in the order of the filelist, so that the top stays last."""
    _, rec = imported(unit)
    if rec.get("rtl_in_place"):
        fail(f"{unit} verifies its RTL in place (RULE_DELTA RD-20): no RTL written by the flow to check", 2)
    logical = os.path.join(REPO, rec["target"], "logical")
    fl = os.path.join(logical, f"filelist_{unit}.f")
    if not os.path.isfile(fl):
        fail(f"{rec['target']}/logical/filelist_{unit}.f not found", 2)
    names = [os.path.basename(ln.strip()) for ln in open(fl, encoding="utf-8") if ln.strip()]
    names = [n for n in names if n not in GIVEN]
    absent = [n for n in names if f"{rec['target']}/logical/{n}" not in rec["files"]]
    if not names or absent:
        fail(f"filelist_{unit}.f names {absent or 'no file'} outside the record of the import")
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(os.path.join(t, "src", "rtl"))
        for n in names:
            shutil.copy(os.path.join(logical, n), os.path.join(t, "src", "rtl", n))
        with open(os.path.join(t, "src", "rtl", "filelist.f"), "w", encoding="utf-8") as fh:
            fh.write("".join(f"src/rtl/{n}\n" for n in names))
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "rule_check.py"), t],
                           capture_output=True, text=True)
    lines = r.stdout.splitlines()
    if not lines or not lines[-1].startswith("rule_check:"):
        fail(f"rule_check.py gave no total: {(r.stderr or r.stdout).strip()[-400:]}", 2)
    return names, lines[:-1], lines[-1]


def do_rules(unit):
    """The rules of the flow on the imported RTL (RULE_DELTA section 4, item 1): check_rtl_rules.py of the IP skips the
    files of an imported record, and this check stands in for it. A unit that verifies its RTL in place has no such
    file: the rules of the IP apply to its RTL, and check_rtl_rules.py checks it (RULE_DELTA RD-20)."""
    _, rec = imported(unit)
    if rec.get("rtl_in_place"):
        print(f"PASS {unit}: RTL verified in place ({len(rec['rtl_in_place'])} file(s) of {rec['target']}/logical/, "
              "RULE_DELTA RD-20): the rules of the IP apply to it and check_rtl_rules.py checks it; the rules of the "
              "flow do not")
        return
    names, finds, total = rule_findings(unit)
    for x in finds:
        print(x)
    if finds:
        fail(f"{total} on the imported RTL of {unit} {names}")
    print(f"PASS {total} on the imported RTL of {unit} {names}")


def do_rewrite(unit, tokens):
    """The rewrites applied again, in place, to the RTL of the record, and the record updated."""
    allrec, rec = imported(unit)
    pats, _ = load_tokens(tokens)
    changed = []
    for k in sorted(rec["files"]):
        if not ("/logical/" in k and k.endswith(".sv")):
            continue
        raw = open(os.path.join(REPO, k), "rb").read()
        if sha(raw) != rec["files"][k]:
            fail(f"{k} differs from the record: run --check first; nothing written")
        old = raw.decode("utf-8")
        new = rewrite(old, True)
        if new != old:
            changed.append((k, new))
    bad = [k for k, t in changed if re.search("[\\u2013\\u2014]", t) or any(rx.search(t) for _, rx in pats)]
    if bad:
        fail(f"em or en dash, or a private token, in {bad}; nothing written")
    for k, t in changed:
        with open(os.path.join(REPO, k), "w", encoding="utf-8") as fh:
            fh.write(t)
        rec["files"][k] = sha(t)
    with open(record_path(), "w", encoding="utf-8") as fh:
        json.dump(allrec, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"rewrote {len(changed)} file(s) of {unit}: {[k for k, _ in changed]}; import.json updated")


def scratch(t, gate5=True):
    """A scratch copy of 22fdx/rx (block file, one IP cell) and a design root of the unit toy."""
    repo, root = os.path.join(t, "rx"), os.path.join(t, "root")
    os.makedirs(os.path.join(repo, "digital", "doc", "blocks"))
    os.makedirs(os.path.join(repo, "digital", "logical"))
    os.makedirs(os.path.join(repo, "verification", "flow"))
    open(os.path.join(repo, "digital", "doc", "blocks", f"{PREFIX}_toy.md"), "w").write("---\nblock: toy\n---\n")
    cell = "module m_ftel_dphy_rx_sync; endmodule\n"
    open(os.path.join(repo, "digital", "logical", "m_ftel_dphy_rx_sync.sv"), "w").write(cell)
    for d in ("src/rtl", "src/reuse", "src/tb/tests", "src/sva", "src/verification", "schemas", "work"):
        os.makedirs(os.path.join(root, d))
    w = lambda rel, s: open(os.path.join(root, rel), "w").write(s)
    w("src/rtl/m_ftel_dphy_rx_toy.sv", "/*\n * AI Flow      : x\n * AI Flow Page : y\n */\n"
      "module m_ftel_dphy_rx_toy;\n`ifndef FLOWX_SYNTHESIS\n`endif\nm_ftel_dphy_rx_sync u_sync ();\nendmodule\n")
    w("src/rtl/filelist.f", "src/reuse/m_ftel_dphy_rx_sync.sv\nsrc/rtl/m_ftel_dphy_rx_toy.sv\n")
    w("src/reuse/m_ftel_dphy_rx_sync.sv", cell)
    w("src/tb/tb_toy.sv", "module tb_toy; endmodule\n")
    w("src/tb/tests/tc_001.svh", "// test\n")
    w("src/sva/toy_sva.sv", "module toy_sva; endmodule\n")
    w("src/verification/dut_adapter.sv", "module dut_adapter; endmodule\n")
    w("Makefile", f"ROOT := {os.path.abspath(root)}\n")
    w("work/build_contract.py", f'import json\nROOT = "{os.path.abspath(root)}"\nprint(ROOT)\n')
    w("work/decisions.md", f"| D1 | Gate 3a | a decision under the delegation of RD-21, root {os.path.abspath(root)} |\n")
    j = lambda rel, d: json.dump(d, open(os.path.join(root, "schemas", rel), "w"))
    j("structured_spec.json", {"source_spec": {"file": "spec/x.md", "sha256": "0"}, "metadata": {"gate_status": "approved"}})
    j("verification_contract.json", {"approval": {"status": "approved"}})
    j("verification_report.json", {"sim_summary": {"pass": 1, "total_tc": 1, "sva_violations": 0},
                                   "mutation_summary": {"global_score": 1.0, "total_killed": 2, "total_mutations": 2},
                                   "code_coverage": {"status": "baseline", "metric": "toggle", "baseline_pct": 90}})
    j("rtm.json", {"metadata": {"gate_3b_approved": True, "gate_5_approved": gate5},
                   "requirements": [{"eligible_for_signoff": True, "signed_off": gate5}]})
    return repo, root


def selftest():
    global REPO
    ok = True

    def expect(what, cond):
        nonlocal ok
        print(f"  {'ok  ' if cond else 'FAIL'} {what}")
        ok &= bool(cond)

    def attempt(fn, *a):
        try:
            fn(*a)
            return None
        except Stop as e:
            return str(e)

    keep = REPO
    try:
        with tempfile.TemporaryDirectory() as t:
            REPO, root = scratch(t, gate5=False)
            tok = os.path.join(t, "tokens.txt")
            open(tok, "w").write("# planted\nzz_private_zz\n")
            r = attempt(do_import, "toy", root, tok)
            expect("a full import without Gate 5 is refused and writes nothing",
                   r and "Gate 5" in r and not os.path.exists(record_path()))
            r = attempt(do_import, "toy", root, tok, True)
            expect("--sources-only runs before Gate 5", r is None and json.load(open(record_path()))["toy"]["stage"] == "sources")
            os.remove(record_path())
            shutil.rmtree(os.path.join(REPO, "verification", "toy"))
        with tempfile.TemporaryDirectory() as t:
            REPO, root = scratch(t)
            tok = os.path.join(t, "tokens.txt")
            open(tok, "w").write("# planted\nzz_private_zz\n")
            r = attempt(do_import, "toy", root, tok)
            expect("a full import after Gate 5 runs", r is None)
            rtl = open(os.path.join(REPO, "digital", "logical", "m_ftel_dphy_rx_toy.sv")).read()
            expect("RTL: copyright on top, flow fields and simulation macro rewritten, cell not copied",
                   rtl.startswith(COPYRIGHT) and FLOW_NAME in rtl and "FTEL_SIGNOFF" in rtl and "FLOWX_" not in rtl
                   and not os.path.exists(os.path.join(REPO, "digital", "logical", "m_ftel_dphy_rx_sync.sv.new")))
            fl = open(os.path.join(REPO, "digital", "logical", "filelist_toy.f")).read()
            expect("filelist of the unit names its own file only", fl == "$DPHY_RX_PATH/logical/m_ftel_dphy_rx_toy.sv\n")
            src = open(os.path.join(REPO, "verification", "toy", "flow", "work", "build_contract.py")).read()
            expect("the design root in a flow source becomes $FTEL_RTL_ROOT", 'os.environ["FTEL_RTL_ROOT"]' in src
                   and os.path.abspath(root) not in src)
            dec = os.path.join(REPO, "verification", "toy", "flow", "work", "decisions.md")
            expect("the decision log of RD-21 is imported, its design root as $FTEL_RTL_ROOT", os.path.isfile(dec)
                   and "$FTEL_RTL_ROOT" in open(dec).read() and os.path.abspath(root) not in open(dec).read())
            expect("--check passes after the import", attempt(do_check, "toy") is None)
            p = os.path.join(REPO, "verification", "toy", "tb_toy.sv")
            open(p, "a").write("// edited\n")
            r = attempt(do_check, "toy")
            expect("an imported file edited afterwards is caught by --check", r and "tb_toy.sv" in r)
            open(p, "w").write(open(p).read().replace("// edited\n", ""))
            open(os.path.join(REPO, "verification", "toy", "stray.sv"), "w").write("x\n")
            r = attempt(do_check, "toy")
            expect("a file put by hand into verification/<unit>/ is caught", r and "stray.sv" in r)
            os.remove(os.path.join(REPO, "verification", "toy", "stray.sv"))
            open(os.path.join(REPO, "digital", "logical", "m_ftel_dphy_rx_sync.sv"), "a").write("// changed\n")
            r = attempt(do_check, "toy")
            expect("a cell of the IP changed after the import is caught", r and "cell of the IP" in r)
        with tempfile.TemporaryDirectory() as t:
            REPO, root = scratch(t)
            tok = os.path.join(t, "tokens.txt")
            open(tok, "w").write("# planted\nzz_private_zz\n")
            open(os.path.join(root, "src", "tb", "tb_toy.sv"), "a").write("// ZZ_PRIVATE_ZZ\n")
            r = attempt(do_import, "toy", root, tok)
            expect("a private token (other case) stops the import and nothing is written",
                   r and "private tokens" in r and not os.path.exists(record_path())
                   and not os.path.exists(os.path.join(REPO, "digital", "logical", "m_ftel_dphy_rx_toy.sv")))
        with tempfile.TemporaryDirectory() as t:
            REPO, root = scratch(t)
            r = attempt(do_import, "toy", root, None, True)
            wip = os.path.join(REPO, "verification", "toy", "flow", "src", "rtl", "m_ftel_dphy_rx_toy.sv")
            r = r or attempt(do_import, "toy", root, None)
            expect("a full import over the work in progress of --sources-only is refused, lists it, writes nothing",
                   r and "flow/src/rtl/m_ftel_dphy_rx_toy.sv" in r and "git rm" in r and os.path.isfile(wip)
                   and json.load(open(record_path()))["toy"]["stage"] == "sources"
                   and not os.path.exists(os.path.join(REPO, "digital", "logical", "m_ftel_dphy_rx_toy.sv")))
            for p in glob.glob(os.path.join(REPO, "verification", "toy", "flow", "src", "**", "*"), recursive=True):
                if os.path.isfile(p) and not p.startswith(os.path.join(REPO, "verification", "toy", "flow", "src",
                                                                       "verification", "")):
                    os.remove(p)
            os.remove(os.path.join(REPO, "verification", "toy", "flow", "src", "verification", "dut_adapter.sv"))
            r = attempt(do_import, "toy", root, None)
            expect("once those files are removed the full import runs and --check passes",
                   r is None and attempt(do_check, "toy") is None)
        with tempfile.TemporaryDirectory() as t:
            REPO, root = scratch(t)
            open(os.path.join(root, "src", "reuse", "m_ftel_dphy_rx_sync.sv"), "a").write("// edited in the root\n")
            r = attempt(do_import, "toy", root, None)
            expect("a cell of the IP edited in the root is refused", r and "cell of the IP" in r)
        try:
            fresh = generated()
        except Stop as e:
            fresh = None
            print(f"  N/A  given files (the register file): {e}")
        if fresh:
            def with_given(t):
                repo, root = scratch(t)
                for n in GIVEN:
                    open(os.path.join(root, REUSE_DIR, n), "w").write(fresh[n])
                open(os.path.join(root, "src", "rtl", "filelist.f"), "w").write(
                    "".join(f"{REUSE_DIR}/{n}\n" for n in GIVEN)
                    + "src/reuse/m_ftel_dphy_rx_sync.sv\nsrc/rtl/m_ftel_dphy_rx_toy.sv\n")
                return repo, root
            with tempfile.TemporaryDirectory() as t:
                REPO, root = with_given(t)
                r = attempt(do_import, "toy", root, None)
                fl = open(os.path.join(REPO, "digital", "logical", "filelist_toy.f")).read().split() if r is None else []
                rec = json.load(open(record_path()))["toy"] if r is None else {}
                expect("a generated file given in src/reuse/ is imported byte for byte, first in the filelist, its "
                       "sha256 in the record, and --check passes",
                       r is None and all(open(os.path.join(REPO, "digital", "logical", n)).read() == fresh[n]
                                         for n in GIVEN)
                       and fl[:2] == [f"$DPHY_RX_PATH/logical/{n}" for n in GIVEN]
                       and sorted(rec.get("given", {})) == sorted(n[:-3] for n in GIVEN)
                       and attempt(do_check, "toy") is None)
            with tempfile.TemporaryDirectory() as t:
                REPO, root = with_given(t)
                open(os.path.join(root, REUSE_DIR, GIVEN[1]), "a").write("// edited in the root\n")
                r = attempt(do_import, "toy", root, None)
                expect("a generated file edited in the root is refused and nothing is written",
                       r and "generates from the register map now" in r
                       and not os.path.exists(os.path.join(REPO, "digital", "logical", GIVEN[1])))
            with tempfile.TemporaryDirectory() as t:
                REPO, root = with_given(t)
                shutil.copy(os.path.join(root, REUSE_DIR, GIVEN[1]), os.path.join(root, "src", "rtl", GIVEN[1]))
                open(os.path.join(root, "src", "rtl", "filelist.f"), "a").write(f"src/rtl/{GIVEN[1]}\n")
                r = attempt(do_import, "toy", root, None)
                expect("a generated file in src/rtl/ is refused", r and "a generated file is given" in r)
        with tempfile.TemporaryDirectory() as t:
            REPO, root = scratch(t)
            toy = os.path.join(HERE, "selftest", "toy", "unit", "src", "rtl")   # RTL with 0 findings of rule_check
            os.remove(os.path.join(root, "src", "rtl", "m_ftel_dphy_rx_toy.sv"))
            for n in ("m_ftel_dphy_rx_toy_cnt.sv", "m_ftel_dphy_rx_toy.sv"):
                text = open(os.path.join(toy, n)).read()
                if n == "m_ftel_dphy_rx_toy.sv":
                    text = re.sub(r"(?m)^(\s*\*\s*Author\s*:.*\S)\s*$", r"\1 (user)", text, count=1)
                open(os.path.join(root, "src", "rtl", n), "w").write(text)
            shutil.copy(os.path.join(toy, "filelist.f"), os.path.join(root, "src", "rtl", "filelist.f"))
            src_author = re.search(r"(?m)^\s*\*\s*Author\s*:.*$",
                                   open(os.path.join(root, "src", "rtl", "m_ftel_dphy_rx_toy.sv")).read()).group(0)
            r = attempt(do_import, "toy", root, None)
            top = os.path.join(REPO, "digital", "logical", "m_ftel_dphy_rx_toy.sv")
            got = re.search(r"(?m)^\s*\*\s*Author\s*:.*$", open(top).read()).group(0) if r is None else ""
            expect(f"planted '{src_author.strip()}': the import writes the Author without the suffix",
                   r is None and src_author.endswith("(user)") and got and "(user)" not in got
                   and got == src_author[:-len(" (user)")])
            clean = attempt(rule_findings, "toy") if r is None else "no import"
            res = rule_findings("toy") if clean is None else ([], ["x"], "")
            expect("--rules on clean imported RTL: 0 findings, the top last, PASS",
                   clean is None and res[1] == [] and res[0][-1] == "m_ftel_dphy_rx_toy.sv"
                   and attempt(do_rules, "toy") is None)
            leaf = os.path.join(REPO, "digital", "logical", "m_ftel_dphy_rx_toy_cnt.sv")
            text = re.sub(r"^\);\s*$", ");\n  always_comb begin : p_com_planted\n    casex (1'b0)\n"
                          "      default: ;\n    endcase\n  end", open(leaf).read(), count=1, flags=re.M)
            open(leaf, "w").write(text)
            r = attempt(do_rules, "toy")
            expect("planted: a casex in an imported file makes --rules fail on P3 casex",
                   r and "on the imported RTL" in r and any(": P3 casex:" in x for x in rule_findings("toy")[1]))
        def with_in_place(t):                  # the toy verified in place (RULE_DELTA RD-20)
            repo, root = scratch(t)
            open(os.path.join(repo, "digital", "doc", "blocks", f"{PREFIX}_toy.md"), "w").write(
                "---\nblock: toy\nrtl_in_place: [m_ftel_dphy_rx_toy]\n---\n")
            shutil.copy(os.path.join(root, "src", "rtl", "m_ftel_dphy_rx_toy.sv"),
                        os.path.join(repo, "digital", "logical", "m_ftel_dphy_rx_toy.sv"))
            for n in PACKAGES:
                text = f"package {n[:-3]};\n  localparam int C_W = 8;\nendpackage\n"
                open(os.path.join(repo, "digital", "logical", n), "w").write(text)
                open(os.path.join(root, REUSE_DIR, n), "w").write(text)
            open(os.path.join(root, "src", "rtl", "filelist.f"), "w").write(
                "".join(f"{REUSE_DIR}/{n}\n" for n in PACKAGES)
                + "src/reuse/m_ftel_dphy_rx_sync.sv\nsrc/rtl/m_ftel_dphy_rx_toy.sv\n")
            return repo, root
        with tempfile.TemporaryDirectory() as t:
            REPO, root = with_in_place(t)
            ip = os.path.join(REPO, "digital", "logical", "m_ftel_dphy_rx_toy.sv")
            before = open(ip, "rb").read()
            r = attempt(do_import, "toy", root, None)
            rec = json.load(open(record_path()))["toy"] if r is None else {}
            expect("in place: the import writes no RTL and no filelist, records the sha256 of the RTL and of the "
                   "packages, and --check passes",
                   r is None and open(ip, "rb").read() == before
                   and not os.path.exists(os.path.join(REPO, "digital", "logical", "filelist_toy.f"))
                   and not any("/logical/" in k for k in rec.get("files", {}))
                   and rec.get("rtl_in_place") == {"m_ftel_dphy_rx_toy": sha(before)}
                   and sorted(rec.get("reuse", {})) == sorted([n[:-3] for n in PACKAGES] + ["m_ftel_dphy_rx_sync"])
                   and attempt(do_check, "toy") is None)
            expect("in place: --rules passes with the note that the rules of the IP apply (RD-20)",
                   attempt(do_rules, "toy") is None and "in place" in (attempt(rule_findings, "toy") or ""))
            open(ip, "ab").write(b"// changed after the Gate 5\n")
            r = attempt(do_check, "toy")
            expect("in place: the RTL changed in digital/logical/ after the import makes --check fail",
                   r and "verified in place, changed since its Gate 5" in r)
            open(ip, "wb").write(before)
            p = os.path.join(REPO, "digital", "logical", PACKAGES[1])
            keep_pkg = open(p).read()
            open(p, "a").write("// changed\n")
            r = attempt(do_check, "toy")
            expect("in place: a package of the IP changed after the import makes --check fail",
                   r and "package of the IP, changed since the import" in r)
            open(p, "w").write(keep_pkg)
        with tempfile.TemporaryDirectory() as t:
            REPO, root = with_in_place(t)
            p = os.path.join(root, "src", "rtl", "m_ftel_dphy_rx_toy.sv")
            open(p, "a").write("// edited in the root\n")
            r = attempt(do_import, "toy", root, None)
            expect("in place: the RTL edited in the root is refused and nothing is written",
                   r and "never edited in the root" in r and not os.path.exists(record_path()))
        with tempfile.TemporaryDirectory() as t:
            REPO, root = with_in_place(t)
            open(os.path.join(root, "src", "rtl", "m_ftel_dphy_rx_extra.sv"), "w").write("module m_ftel_dphy_rx_extra;"
                                                                                       " endmodule\n")
            open(os.path.join(root, "src", "rtl", "filelist.f"), "a").write("src/rtl/m_ftel_dphy_rx_extra.sv\n")
            r = attempt(do_import, "toy", root, None)
            expect("in place: a file in src/rtl/ that rtl_in_place does not name is refused",
                   r and "rtl_in_place" in r and not os.path.exists(record_path()))
        with tempfile.TemporaryDirectory() as t:
            REPO, root = with_in_place(t)
            r = attempt(do_import, "toy", root, None, True)
            wip = glob.glob(os.path.join(REPO, "verification", "toy", "flow", "src", "rtl", "*"))
            expect("in place: --sources-only saves no copy of the RTL and no filelist", r is None and not wip)
        with tempfile.TemporaryDirectory() as t:
            REPO, root = scratch(t)                 # a unit whose RTL the flow writes, given a package
            text = f"package {PACKAGES[0][:-3]};\nendpackage\n"
            open(os.path.join(REPO, "digital", "logical", PACKAGES[0]), "w").write(text)
            open(os.path.join(root, REUSE_DIR, PACKAGES[0]), "w").write(text)
            fl = os.path.join(root, "src", "rtl", "filelist.f")
            old = open(fl).read()
            open(fl, "w").write(f"{REUSE_DIR}/{PACKAGES[0]}\n" + old)
            r = attempt(do_import, "toy", root, None)
            expect("a package of the IP given to a unit whose RTL the flow writes is refused (RD-6)",
                   r and "only to a unit verified in place" in r and not os.path.exists(record_path()))
        with tempfile.TemporaryDirectory() as t:
            REPO, root = scratch(t)
            open(os.path.join(root, "work", "build_contract.py"), "w").write(
                f'ROOT = "{os.path.abspath(root)}/schemas"\n')
            r = attempt(do_import, "toy", root, None)
            expect("a path of the root inside a longer string is refused", r and "longer string" in r)
    finally:
        REPO = keep
    print(f"SELFTEST: {'PASS' if ok else 'FAIL'}")
    return ok


def main():
    global REPO
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("unit")
    ap.add_argument("--flow-root")
    ap.add_argument("--repo", help="another copy of 22fdx/rx")
    ap.add_argument("--tokens", default=os.environ.get("FTEL_PRIVATE_TOKENS"))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--sources-only", action="store_true", help="sources of the flow only, before the last gate")
    ap.add_argument("--rewrite", action="store_true", help="the rewrites applied again to the imported RTL, in place")
    ap.add_argument("--rules", action="store_true", help="rule_check.py of the flow on the imported RTL")
    a = ap.parse_args()
    if a.unit == "selftest":
        sys.exit(0 if selftest() else 1)
    if a.repo:
        REPO = os.path.abspath(a.repo)
    try:
        if a.check:
            do_check(a.unit)
        elif a.rules:
            do_rules(a.unit)
        elif a.rewrite:
            do_rewrite(a.unit, a.tokens)
        elif a.flow_root:
            do_import(a.unit, a.flow_root, a.tokens, a.sources_only)
        else:
            ap.error("give --flow-root DIR, --check, --rules or --rewrite")
    except Stop as e:
        print(f"FAIL {e}")
        sys.exit(e.code)


if __name__ == "__main__":
    main()
