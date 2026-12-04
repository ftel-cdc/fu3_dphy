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
# Description     : Probe of the Phase 5 tools of the flow kit on the RTL of the receiver core kept as it is
#                   (step P5.1 of verification/PLAN_P5_CORE.md, RULE_DELTA RD-20). It measures; it is not
#                   evidence of a gate.
#-------------------------------------------------------------------------------
"""Probe: can the Phase 5 tools of verification/flow/ run on the core RTL (Block No. 1 to 7) left byte for byte?

For each unit of PLAN_P5_CORE.md section 3, a scratch root $FTEL_RTL_WORK/_probe_p5/<unit> is made with
src/rtl/ (the files of the unit) and src/reuse/ (the two packages and the cells), copied from digital/logical/
and checked by sha256. Then, per unit:
  lint        VCS +lint=all,noVCDE with each module of the unit as top (as sim/vcs_lint.sh and the rtl-lint
              recipe of a root): exit code and the Error, Warning and Lint lines;
  mutation    mutate.py on src/rtl (the packages and cells named by --skip), then one VCS compile of the
              mutated copy with the top of the unit: mutants per file, dropped sites, compile exit code;
  inspection  every check of inspect_rtl.py that reads the RTL (not the bench), each on its own, and the positive
              control of the tool: pass or fail with the detail, or the exception the check raised.
The probe writes nothing in the repository. It fails only when it cannot measure (no VCS, a copy that differs
from digital/logical/); a check that fails on the core is a measured row, the input of RD-20 and P5.2.

--patched also runs the inspection with the change that P5.2 would make to inspect_rtl.py, held in memory only
(patch() below), and writes probe_patched.{json,md}.

Usage: core_probe.py [--patched] [unit ...]   (writes $FTEL_RTL_WORK/_probe_p5/{probe,probe_patched}.{json,md};
       exit 0 measured, 1 not measured, 2 input)
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
FLOW = os.path.dirname(HERE)
RX = os.path.abspath(os.path.join(FLOW, "..", ".."))                    # 22fdx/rx
LOGICAL = os.path.join(RX, "digital", "logical")
sys.path.insert(0, FLOW)
VCS_HOME = os.environ.get("VCS_HOME", "/opt/synopsys/vcs/X-2025.06")
MARK = ".core_probe"                                                     # a folder this probe made
PKGS = ["ftel_dphy_rx_config_pkg", "ftel_dphy_rx_pkg"]
PRE = "m_ftel_dphy_rx_"

# Units of PLAN_P5_CORE.md section 3: modules of the unit (top first), cells it instantiates, clock and reset of
# its registers as the inspection reads them (the unit with no register has none).
UNITS = {
    "cl_ctrl":     {"rtl": ["cl_ctrl"], "cells": [], "clock": "i_core_clk", "reset": "i_core_rst_n"},
    "timing_init": {"rtl": ["timing_init"], "cells": ["sync", "rst_sync"], "clock": "i_core_clk",
                    "reset": "i_phy_core_rst"},
    "dl_ctrl":     {"rtl": ["dl_ctrl", "esc_decoder"], "cells": ["sync"], "clock": "i_core_clk",
                    "reset": "i_core_rst_n"},
    "ppi_out":     {"rtl": ["ppi_out"], "cells": [], "clock": "i_rxbyteclkhs", "reset": "none"},
    "hs_datapath": {"rtl": ["hs_datapath", "sync_search", "eot"], "cells": ["sync"], "clock": "i_byte_clk",
                    "reset": "i_byte_rst_n"},
    "afe_adapter": {"rtl": ["afe_adapter", "byte_clk", "clk_act", "hs_deser", "lp_filter"],
                    "cells": ["sync", "rst_sync", "cg", "clk_inv"], "clock": "i_core_clk", "reset": "i_core_rst_n"},
}
BENCH_CHECKS = {"vectors_from_model", "generator_reads_no_rtl", "bench_names_no_rtl"}


def env_value(name):
    if os.environ.get(name):
        return os.environ[name]
    p = os.path.join(RX, "verification", ".env")
    for line in open(p, encoding="utf-8") if os.path.isfile(p) else []:
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    return None


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def run(args, cwd, log):
    env = dict(os.environ, PATH=os.path.join(VCS_HOME, "bin") + os.pathsep + os.environ.get("PATH", ""),
               VCS_HOME=VCS_HOME)
    with open(log, "w") as fh:
        return subprocess.run(args, cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT).returncode


def counts(log):
    text = open(log, errors="replace").read()
    return {"errors": len(re.findall(r"^Error-\[", text, re.M)), "warnings": len(re.findall(r"^Warning-\[", text, re.M)),
            "lint": len(re.findall(r"^Lint-\[", text, re.M)),
            "ids": sorted(set(re.findall(r"^(?:Error|Warning|Lint)-\[([^\]]+)\]", text, re.M)))}


def make_root(root, unit):
    """Scratch root with byte copies; returns (filelist entries, files of src/rtl, files of src/reuse)."""
    if os.path.isdir(root):
        if not os.path.isfile(os.path.join(root, MARK)):
            sys.exit(f"core_probe: {root} exists and was not made by this probe; not touched")
        shutil.rmtree(root)
    for d in ("src/rtl", "src/reuse", "work/rtl"):
        os.makedirs(os.path.join(root, d))
    open(os.path.join(root, MARK), "w").write("scratch root of verification/flow/probe/core_probe.py\n")
    reuse = PKGS + [PRE + c for c in unit["cells"]]
    rtl = [PRE + m for m in unit["rtl"]]
    for names, sub in ((reuse, "src/reuse"), (rtl, "src/rtl")):
        for n in names:
            src, dst = os.path.join(LOGICAL, n + ".sv"), os.path.join(root, sub, n + ".sv")
            shutil.copyfile(src, dst)
            if sha(src) != sha(dst):
                sys.exit(f"core_probe: copy of {n}.sv differs from digital/logical/")
    entries = [f"src/reuse/{n}.sv" for n in reuse] + [f"src/rtl/{n}.sv" for n in reversed(rtl)]
    open(os.path.join(root, "src/rtl/filelist.f"), "w").write("".join(e + "\n" for e in entries))
    return entries, rtl, reuse


def lint(root, entries, rtl):
    rows = {}
    for m in rtl:
        d = os.path.join(root, "work/rtl", f"lint_{m}.csrc")
        log = os.path.join(root, "work/rtl", f"lint_{m}.log")
        rc = run(["vcs", "-full64", "-sverilog", "-q", "-noIncrComp", "+lint=all,noVCDE", "-timescale=1ns/1ps",
                  "-top", m, *entries, f"-Mdir={d}", "-o", os.path.join(root, "work/rtl", f"lint_{m}.simv")], root, log)
        open(os.path.join(root, "work/rtl", f"lint_{m}.rc"), "w").write(f"{rc}\n")
        rows[m] = dict(rc=rc, **counts(log))
    return rows


def mutation(root, rtl, reuse, top):
    out = os.path.join(root, "work/mutation")
    p = subprocess.run([sys.executable, "-I", os.path.join(FLOW, "mutate.py"), "--rtl", "src/rtl", "--out", out,
                        "--skip", ",".join(n + ".sv" for n in reuse)], cwd=root, capture_output=True, text=True)
    open(os.path.join(root, "work/mutate.log"), "w").write(p.stdout + p.stderr)
    res = {"mutate_rc": p.returncode, "summary": (p.stdout.strip().splitlines() or [p.stderr.strip()[-300:]])[-1]}
    mj = os.path.join(out, "mutants.json")
    if p.returncode == 0 and os.path.isfile(mj):
        mm = json.load(open(mj))
        muts = mm.get("mutants", mm) if isinstance(mm, dict) else mm
        per = {}
        for x in muts if isinstance(muts, list) else []:
            per[x.get("file", "?")] = per.get(x.get("file", "?"), 0) + 1
        res["per_file"] = per
        res["total"] = sum(per.values())
        res["dropped"] = len(mm.get("dropped", [])) if isinstance(mm, dict) else 0
        res["lines_without_mutant"] = len(mm.get("lines_without_mutant", [])) if isinstance(mm, dict) else 0
        untagged = [x for x in muts if isinstance(x, dict) and not x.get("req_ids")]
        res["mutants_without_req"] = len(untagged)
        log = os.path.join(root, "work/mutation_compile.log")
        res["compile_rc"] = run(["vcs", "-full64", "-sverilog", "-q", "-noIncrComp", "-timescale=1ns/1ps",
                                 "-f", os.path.join(out, "rtl", "filelist.f"), "-top", top,
                                 f"-Mdir={out}/csrc", "-o", f"{out}/simv"], root, log)
        res["compile"] = counts(log)
    return res


TYPED = re.compile(r"(?:localparam|parameter)\s+(?:(?:int\s+unsigned|int|integer|logic|bit)\s*)?"
                   r"(?:\[[^\]]*\]\s*)?(\w+)\s*=\s*([^,;\n]+)")


def patch(inspect_rtl, root):
    """--patched: what P5.2 would change in inspect_rtl.py, held in memory only (the file is not touched).
    The parser reads parameters typed int (R7 of the IP; the flow writes logic [31:0], RD-8), strips a package
    scope pkg::NAME, and starts each module from the localparams of the two packages of src/reuse/."""
    orig_const = inspect_rtl.const

    def const(expr, d):
        return orig_const(re.sub(r"\b\w+::", "", expr), d)

    def values(t, start, over=None):
        over, d = over or {}, dict(start)
        for m in TYPED.finditer(t):
            if m.group(1) in over:
                d[m.group(1)] = over[m.group(1)]
                continue
            try:
                d[m.group(1)] = const(m.group(2), d)
            except Exception:                                     # noqa: BLE001 (same as the tool: not a number)
                pass
        return d
    pkg = {}
    for p in PKGS:
        pkg = values(open(os.path.join(root, "src/reuse", p + ".sv"), encoding="utf-8").read(), pkg)
    inspect_rtl.const = const
    inspect_rtl.lp_values = lambda t, over=None: values(t, pkg, over)


def inspection(root, unit, rtl, patched=False):
    import importlib
    import inspect_rtl                                            # noqa: E402  (verification/flow/inspect_rtl.py)
    inspect_rtl = importlib.reload(inspect_rtl)                   # the file as it is, before any patch
    if patched:
        patch(inspect_rtl, root)
    tmpl = json.load(open(os.path.join(RX, "verification", "cfg_status", "flow", "unit.json")))
    names = [n for n in inspect_rtl.CHECKS if n not in BENCH_CHECKS]
    u = dict(tmpl, unit=unit["name"], rtl_top=rtl[0], rtl_modules=rtl, clock=unit["clock"], reset=unit["reset"],
             hierarchy={}, inspection={"checks": {f"REQ-{900 + i}": [n] for i, n in enumerate(names)},
                                       "not_verified": {}})
    raw = {os.path.basename(f)[:-3]: open(f, encoding="utf-8").read()
           for f in sorted(os.path.join(root, "src/rtl", x) for x in os.listdir(os.path.join(root, "src/rtl"))
                           if x.endswith(".sv"))}
    ctx = {"model_repo": RX, "rule_check": inspect_rtl.run_rule_check, "spec_ports": {}}
    rows, design_error = {}, None
    try:
        d = inspect_rtl.Design(root, u, raw)
    except Exception:                                             # noqa: BLE001 (measured, not hidden)
        design_error = traceback.format_exc().strip().splitlines()[-1]
        return {"design_error": design_error, "checks": {}, "control": []}
    for n in names:
        try:
            got = inspect_rtl.CHECKS[n](d, ctx)
            rows[n] = {"pass": all(c["pass"] for c in got),
                       "detail": "; ".join(f"{c['check']}: {str(c.get('evidence', ''))[:220]}" for c in got if not c["pass"])}
        except Exception:                                         # noqa: BLE001
            rows[n] = {"pass": None, "detail": "exception: " + traceback.format_exc().strip().splitlines()[-1][:200]}
    try:
        ctl = inspect_rtl.control(root, u, raw, ctx)
    except Exception:                                             # noqa: BLE001
        ctl = [{"defect": "control raised", "check": "-", "caught": None,
                "detail": traceback.format_exc().strip().splitlines()[-1][:200]}]
    return {"design_error": None, "checks": rows, "control": ctl,
            "flip_flops": getattr(d, "flip_flops", {})}


def report(results, out):
    L = ["# Probe of the Phase 5 tools on the core RTL kept as it is (P5.1)", "",
         "Measured by `verification/flow/probe/core_probe.py`. Not evidence of a gate.", "",
         "| Unit | Lint per module: rc, Error/Warning/Lint | Mutants (per file), dropped, no REQ, compile rc |"
         " Inspection: checks failing or raising | Positive control: not caught |", "|---|---|---|---|---|"]
    for name, r in results.items():
        li = "; ".join(f"{m[len(PRE):]} {v['rc']}, {v['errors']}/{v['warnings']}/{v['lint']}"
                       + (f" {v['ids']}" if v["ids"] else "") for m, v in r["lint"].items())
        mu = r["mutation"]
        mtxt = (f"{mu.get('total', '?')} ({', '.join(f'{k[len(PRE):-3]} {v}' for k, v in mu.get('per_file', {}).items())}),"
                f" {mu.get('dropped', '?')}, {mu.get('mutants_without_req', '?')}, {mu.get('compile_rc', '?')}"
                if mu.get("mutate_rc") == 0 else f"mutate.py rc {mu.get('mutate_rc')}: {mu.get('summary')}")
        ins = r["inspection"]
        if ins.get("design_error"):
            itxt, ctxt = "Design raised: " + ins["design_error"], "-"
        else:
            bad = [f"{n} ({'raised' if v['pass'] is None else 'fail'})" for n, v in ins["checks"].items() if not v["pass"]]
            itxt = ", ".join(bad) or "none"
            miss = [f"{c['check']}: {c['defect']}" for c in ins["control"] if not c.get("caught")]
            ctxt = "; ".join(miss) or f"none ({len(ins['control'])} rows)"
        L.append(f"| {name} | {li} | {mtxt} | {itxt} | {ctxt} |")
    L += ["", "Details per check: `probe.json` (key inspection.checks, detail of each failing check)."]
    open(out, "w").write("\n".join(L) + "\n")


def main():
    work = env_value("FTEL_RTL_WORK")
    if not work or not os.path.isdir(work):
        print("core_probe: FTEL_RTL_WORK is not set or not a folder")
        return 2
    if not shutil.which("vcs", path=os.path.join(VCS_HOME, "bin")):
        print(f"core_probe: no vcs under {VCS_HOME}/bin")
        return 1
    args = sys.argv[1:]
    patched = "--patched" in args
    pick = [a for a in args if a != "--patched"] or list(UNITS)
    unknown = [p for p in pick if p not in UNITS]
    if unknown:
        print(f"core_probe: unknown unit(s) {unknown}; known: {list(UNITS)}")
        return 2
    base = os.path.join(work, "_probe_p5")
    os.makedirs(base, exist_ok=True)
    open(os.path.join(base, MARK), "w").write("scratch folder of verification/flow/probe/core_probe.py\n")
    results = {}
    for name in pick:
        unit = dict(UNITS[name], name=name)
        root = os.path.join(base, name)
        entries, rtl, reuse = make_root(root, unit)
        r = {"files": {e: sha(os.path.join(root, e)) for e in entries}}
        r["lint"] = lint(root, entries, rtl)
        r["mutation"] = mutation(root, rtl, reuse, rtl[0])
        r["inspection"] = inspection(root, unit, rtl)
        if patched:
            r["inspection_as_tool"] = r["inspection"]
            r["inspection"] = inspection(root, unit, rtl, patched=True)
        after = {e: sha(os.path.join(LOGICAL, os.path.basename(e))) for e in entries}
        r["rtl_unchanged"] = after == r["files"]
        results[name] = r
        ins = r["inspection"]
        nfail = sum(1 for v in ins.get("checks", {}).values() if not v["pass"])
        itxt = (f"inspection NOT RUN (Design raised: {ins['design_error']})" if ins.get("design_error") else
                f"inspection {nfail}/{len(ins['checks'])} failing or raising, control not caught "
                f"{sum(1 for c in ins['control'] if not c.get('caught'))}/{len(ins['control'])}")
        print(f"{name}: lint rc {[v['rc'] for v in r['lint'].values()]}, mutants {r['mutation'].get('total')},"
              f" mutation compile rc {r['mutation'].get('compile_rc')}, {itxt}, logical unchanged {r['rtl_unchanged']}")
    stem = "probe_patched" if patched else "probe"
    json.dump(results, open(os.path.join(base, stem + ".json"), "w"), indent=2)
    report(results, os.path.join(base, stem + ".md"))
    print(f"core_probe: wrote _probe_p5/{stem}.json and {stem}.md under $FTEL_RTL_WORK"
          + (" (inspection with the P5.2 change simulated in memory; inspection_as_tool: the tool as it is)"
             if patched else ""))
    return 0 if all(r["rtl_unchanged"] for r in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
