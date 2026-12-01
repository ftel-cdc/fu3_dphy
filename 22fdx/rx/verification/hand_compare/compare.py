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
# Description     : Classifier of the differential comparison of S5 (verification/PLAN_CFG_STATUS.md section 9):
#                   the pre-registered list expected_diff.json, its form check, and the classification of the
#                   "HC" lines of tb_hand_compare.sv.
#-------------------------------------------------------------------------------
"""Classifier of the differential comparison of S5 (verification/PLAN_CFG_STATUS.md section 9).

Subcommands:
  inputs --out DIR        rebuild from git the three inputs of the blind classification (HAS v0.19 at d442f8c,
                          HAS v0.21 at 68fc518, the requirements of Block No. 8 in both) and print their sha256
  check-expected          form check of expected_diff.json against the inputs (rule Q2, before Gate S5-A):
                          every quote a substring of its HAS, the 59 requirements once each, one category each,
                          every C or U entry with observables that exist at their configurations
  freeze                  after Gate S5-A only: check-expected, then write expected_diff.sha256
  classify --mode M LOG.. classify the runs: control (unit against itself: 0 differences, every coverage bin hit),
                          mutant (unit against mutants: every listed mutant gives a difference), hand (unit against
                          the hand version: every difference explained by a C or U entry, every C observable seen,
                          every coverage bin hit; refuses to run unless expected_diff.sha256 matches, rule Q2)
  selftest                planted cases of every rule above, including a planted difference on an S requirement
Exit status: 0 = PASS (or CLEAN), 1 = FAIL (or findings), 2 = cannot run (input missing, list not frozen).
"""
import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EXPECTED = os.path.join(HERE, "expected_diff.json")
SPEC = "22fdx/rx/digital/doc/spec.md"
STRUCT = "22fdx/rx/digital/req/structured_spec.json"
RTM = "22fdx/rx/verification/cfg_status/flow/schemas/rtm.json"
V019, V021 = "d442f8c", "68fc518"
INPUTS = ("has_v0.19.md", "has_v0.21.md", "reqs_v019_v021.json")
CONFIGS = ("4,8", "2,3", "1,1")
CATS = "SCUTX"
CONTEXTS = ("any", "reset_value", "written", "after_presetn", "presetn_toggle_high")
REGS = ("CFG_HS_SETTLE", "CFG_CLK_SETTLE", "CFG_TINIT", "CFG_HS_RX_TIMEOUT", "CFG_ESC_TIMEOUT", "CFG_EOT_SKIP",
        "CFG_LANE", "STS_STATE", "STS_STICKY", "CNT_ERRSOTHS", "CNT_ERRSOTSYNCHS", "CNT_ERREOTSYNC",
        "CNT_HS_RX_TIMEOUT", "CNT_ERRESC", "CNT_ESC_TIMEOUT", "CNT_CL_ABORT")
PORTS = {"cfg_hs_settle_cyc": 8, "cfg_clk_settle_cyc": 8, "cfg_tinit_cyc": 16, "cfg_hs_rx_timeout_cyc": 20,
         "cfg_esc_timeout_cyc": 20, "cfg_eot_skip_bytes": 6, "cfg_lane_map": None, "cfg_lane_pol": None}

RE_CFG = re.compile(r"HC CONFIG N=(\d+) W=(\d+) SEED=(\d+) OPS=(\d+) SETTLE=(\d+) TAG=(\S+)")
RE_MIS = re.compile(r"HC MISMATCH op=(\d+) kind=(\S+) target=(\S+) xor=(\S+) a=(\S+) b=(\S+) ctx=(\S+) addr=(\S+)")
RE_COV = re.compile(r"HC COV (\S+) (\d+)")
RE_DONE = re.compile(r"HC DONE ops=(\d+) mismatches=(\d+) errors=(\d+)")
RE_SIMERR = re.compile(r"HC ERROR|Error-\[|^\s*Fatal|\$fatal|^Error")


class Stop(Exception):
    """An input is missing or the list is not frozen: exit status 2."""


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


# ---------------------------------------------------------------- targets and bits
def sel_w(n):
    return 2 if n > 2 else 1


def known_targets(n):
    """Every observation name of the testbench at n lanes, with its width in bits."""
    t = {f"REG:{r}": 32 for r in REGS}
    t.update({f"REG:UNMAPPED@0x{4 * w:02X}": 32 for w in range(16, 32)})
    t["APB:pslverr"] = 1
    for p, w in PORTS.items():
        t[f"PORT:{p}"] = w if w else (n * sel_w(n) if p == "cfg_lane_map" else n)
    return t


def norm_target(t):
    m = re.fullmatch(r"REG:UNMAPPED@0[xX]([0-9a-fA-F]+)", t)
    return f"REG:UNMAPPED@0x{int(m.group(1), 16):02X}" if m else t


def parse_bits(spec):
    """'7:4', '3', '7:4,1:0' -> set of bit positions."""
    out = set()
    for part in str(spec).replace(" ", "").split(","):
        m = re.fullmatch(r"(\d+)(?::(\d+))?", part)
        if not m:
            raise ValueError(f"bits {spec!r}: not msb:lsb or n")
        hi = int(m.group(1))
        lo = int(m.group(2)) if m.group(2) is not None else hi
        if lo > hi:
            raise ValueError(f"bits {spec!r}: lsb above msb")
        out |= set(range(lo, hi + 1))
    return out


def hex_bits(s):
    """Set bits of a %h value; an x or z digit counts its four bits. Returns (bits, has_x)."""
    bits, has_x = set(), False
    for i, ch in enumerate(reversed(s.lower())):
        if ch in "xz":
            has_x = True
            bits |= {4 * i + k for k in range(4)}
        else:
            v = int(ch, 16)
            bits |= {4 * i + k for k in range(4) if v >> k & 1}
    return bits, has_x


def bits_text(bits):
    """{9, 8, 3} -> '9:8,3'."""
    out, b = [], sorted(bits, reverse=True)
    while b:
        hi = lo = b.pop(0)
        while b and b[0] == lo - 1:
            lo = b.pop(0)
        out.append(f"{hi}:{lo}" if hi != lo else f"{hi}")
    return ",".join(out)


# ---------------------------------------------------------------- inputs of the blind classification
def git_top():
    return subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                          check=True).stdout.strip()


def build_inputs(out):
    top = git_top()

    def show(c, p):
        r = subprocess.run(["git", "-C", top, "show", f"{c}:{p}"], capture_output=True)
        if r.returncode:
            raise Stop(f"git show {c}:{p} failed")
        return r.stdout

    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, INPUTS[0]), "wb").write(show(V019, SPEC))
    open(os.path.join(out, INPUTS[1]), "wb").write(show(V021, SPEC))
    old = {r["req_id"]: r for r in json.loads(show(V019, STRUCT))["requirements"]}
    new = {r["req_id"]: r for r in json.loads(show(V021, STRUCT))["requirements"]}
    unit = [r["req_id"] for r in json.loads(show(V021, RTM))["requirements"]]
    ids = sorted(set(unit) | {"REQ-404", "REQ-405"}, key=lambda s: int(s[4:]))
    keep = ("text", "category", "source_section", "source_quote")
    rows = [{"req_id": r,
             "v0.19": {k: old[r].get(k) for k in keep} if r in old else None,
             "v0.21": {k: new[r].get(k) for k in keep} if r in new else None} for r in ids]
    json.dump({"about": "The requirements of Block No. 8 (unit cfg_status) in the req flow of HAS v0.19 (commit "
                        "d442f8c) and v0.21 (HEAD); null = not in that version",
               "requirements": rows}, open(os.path.join(out, INPUTS[2]), "w"), indent=1, ensure_ascii=False)
    return {f: sha256(os.path.join(out, f)) for f in INPUTS}


# ---------------------------------------------------------------- form check of the pre-registration
def check_expected(exp_path, inputs_dir):
    """(problems, warnings, counts) of expected_diff.json against the three inputs."""
    probs, warns = [], []
    if not os.path.isfile(exp_path):
        raise Stop(f"no {exp_path}")
    for f in INPUTS:
        if not os.path.isfile(os.path.join(inputs_dir, f)):
            raise Stop(f"no input {f} in {inputs_dir} (compare.py inputs --out {inputs_dir})")
    try:
        d = json.load(open(exp_path))
    except ValueError as e:
        return [f"not JSON: {e}"], [], {}
    for f in INPUTS:
        got, rec = sha256(os.path.join(inputs_dir, f)), (d.get("inputs") or {}).get(f)
        if got != rec:
            probs.append(f"inputs: sha256 of {f} is {got[:16]}, the list records {str(rec)[:16]}")
    if sorted(d.get("configs") or []) != sorted(CONFIGS):
        probs.append(f"configs {d.get('configs')} are not {list(CONFIGS)}")
    has = {"v0.19": open(os.path.join(inputs_dir, INPUTS[0])).read(),
           "v0.21": open(os.path.join(inputs_dir, INPUTS[1])).read()}
    reqs = {r["req_id"]: r for r in json.load(open(os.path.join(inputs_dir, INPUTS[2])))["requirements"]}
    entries = d.get("entries") or []
    ids = [e.get("req_id") for e in entries]
    for i in sorted({i for i in ids if ids.count(i) > 1}, key=str):
        probs.append(f"{i}: {ids.count(i)} entries")
    for i in sorted(set(reqs) - set(ids)):
        probs.append(f"{i}: no entry")
    for i in sorted(set(ids) - set(reqs), key=str):
        probs.append(f"{i}: not a requirement of the inputs")
    counts = {c: 0 for c in CATS}
    for e in entries:
        rid, cat = e.get("req_id"), e.get("category")
        if cat not in CATS:
            probs.append(f"{rid}: category {cat!r}")
            continue
        counts[cat] += 1
        for ver, key in (("v0.19", "quote_v019"), ("v0.21", "quote_v021")):
            q = e.get(key)
            if q is None:
                if (reqs.get(rid) or {}).get(ver) is not None:
                    probs.append(f"{rid}: {key} is null, the requirement has {ver} text")
            elif not isinstance(q, str) or not q.strip():
                probs.append(f"{rid}: {key} is empty")
            elif q not in has[ver]:
                ws = " ".join(q.split()) in " ".join(has[ver].split())
                probs.append(f"{rid}: {key} is not a substring of has_{ver}.md"
                             + (" (it is once white space is collapsed)" if ws else ""))
        if not e.get("rationale"):
            probs.append(f"{rid}: no rationale")
        obs = e.get("observables") or []
        if cat in "CU":
            if not obs:
                probs.append(f"{rid}: category {cat} without observables")
            if not (e.get("v019_outcome") and e.get("v021_outcome")):
                probs.append(f"{rid}: category {cat} without both outcomes")
            for o in obs:
                probs += check_observable(rid, o, warns)
        elif obs:
            probs.append(f"{rid}: category {cat} with observables")
        if cat == "X" and not e.get("reason_not_observable"):
            probs.append(f"{rid}: category X without reason_not_observable")
    return probs, warns, counts


def check_observable(rid, o, warns):
    probs = []
    for k in ("target", "bits", "context", "configs"):
        if k not in o:
            return [f"{rid}: observable without {k}: {o}"]
    if o["context"] not in CONTEXTS:
        probs.append(f"{rid}: context {o['context']!r}")
    cfgs = o["configs"] if isinstance(o["configs"], list) else []
    if not cfgs or set(cfgs) - set(CONFIGS):
        probs.append(f"{rid}: configs {o['configs']!r}")
    try:
        bits = parse_bits(o["bits"])
    except ValueError as e:
        return probs + [f"{rid}: {e}"]
    t = norm_target(o["target"])
    for c in cfgs:
        if c not in CONFIGS:
            continue
        kt = known_targets(int(c.split(",")[0]))
        hit = [k for k in kt if fnmatch.fnmatchcase(k, t)]
        if not hit:
            probs.append(f"{rid}: target {o['target']!r} is not an observation at {c}")
        elif max(bits) >= min(kt[k] for k in hit):
            probs.append(f"{rid}: bits {o['bits']} of {o['target']} beyond its width at {c}")
        elif len(hit) > 1 or len(bits) >= 16:
            warns.append(f"{rid}: wide observable {o['target']} bits {o['bits']} ({o['context']}) at {c}: "
                         f"{len(hit)} target(s), {len(bits)} bit(s), a real bug there would be hidden")
    return probs


# ---------------------------------------------------------------- logs
def parse_log(path):
    run = {"log": os.path.basename(path), "cfg": None, "seed": None, "ops": None, "tag": None, "mism": [],
           "cov": {}, "done": None, "problems": []}
    for line in open(path, errors="replace"):
        line = line.rstrip("\n")
        m = RE_CFG.search(line)
        if m:
            run.update(cfg=f"{m.group(1)},{m.group(2)}", seed=int(m.group(3)), ops=int(m.group(4)), tag=m.group(6))
            continue
        m = RE_MIS.search(line)
        if m:
            bits, has_x = hex_bits(m.group(4))
            run["mism"].append({"op": int(m.group(1)), "kind": m.group(2), "target": norm_target(m.group(3)),
                                "xor": m.group(4), "a": m.group(5), "b": m.group(6), "ctx": m.group(7),
                                "addr": m.group(8), "bits": bits, "x": has_x})
            continue
        m = RE_COV.search(line)
        if m:
            run["cov"][m.group(1)] = run["cov"].get(m.group(1), 0) + int(m.group(2))
            continue
        m = RE_DONE.search(line)
        if m:
            run["done"] = tuple(int(g) for g in m.groups())
            continue
        if RE_SIMERR.search(line):
            run["problems"].append(f"error line: {line.strip()[:120]}")
    if run["cfg"] is None:
        run["problems"].append("no HC CONFIG line")
    if run["done"] is None:
        run["problems"].append("no HC DONE line (the run did not finish)")
    else:
        ops, nm, ne = run["done"]
        if run["ops"] is not None and ops != run["ops"]:
            run["problems"].append(f"HC DONE ops={ops}, HC CONFIG OPS={run['ops']}")
        if nm != len(run["mism"]):
            run["problems"].append(f"HC DONE mismatches={nm}, {len(run['mism'])} HC MISMATCH lines")
        if ne:
            run["problems"].append(f"HC DONE errors={ne}")
    return run


def required_bins(n):
    """(bins every configuration of n lanes must hit, bins that do not apply)."""
    b = [f"op_{k}" for k in ("write", "read", "toggle", "state", "enable", "core_rst", "presetn", "snapshot")]
    b += [f"read_{r}" for r in REGS] + ["read_unmapped", "read_unaligned"]
    b += [f"write_{r}" for r in REGS] + ["write_unmapped", "write_unaligned"]
    b += [f"toggle_k{k}_lane{x}" for k in range(6) for x in range(n)] + ["toggle_cl_abort"]
    b += [f"sat_{r}" for r in REGS[9:]]
    b += [f"sticky_k{k}" for k in range(6)] + ["sticky_cl_abort", "w1c_on_set_flag"]
    b += [f"cfg_lane_b{k}_set_read" for k in range(12)]       # a 1 written to bit k of CFG_LANE, then read
    b += ["cl_disable", "dl_disable", "enable_rise", "lane_disable_clears_toggle", "core_rst",
          "core_rst_clears_toggle", "presetn_with_core_rst_high", "presetn_with_toggle_high"]
    if n < 4:
        return b + ["lane_dead_bits_written"], []
    return b, ["lane_dead_bits_written"]


def coverage(runs):
    """{config: {"hit": n, "required": n, "gaps": [...], "na": [...]}} over the valid runs of each config."""
    out = {}
    for c in sorted({r["cfg"] for r in runs if r["cfg"]}, key=lambda c: (CONFIGS.index(c) if c in CONFIGS else 9, c)):
        agg = {}
        for r in runs:
            if r["cfg"] == c:
                for k, v in r["cov"].items():
                    agg[k] = agg.get(k, 0) + v
        req, na = required_bins(int(c.split(",")[0]))
        gaps = [b for b in req if not agg.get(b)]
        out[c] = {"required": len(req), "hit": len(req) - len(gaps), "gaps": gaps, "na": na}
    return out


# ---------------------------------------------------------------- classification
def load_observables(exp_path):
    d = json.load(open(exp_path))
    obs = []
    for e in d["entries"]:
        if e["category"] in ("C", "U"):
            for i, o in enumerate(e["observables"]):
                obs.append({"req": e["req_id"], "cat": e["category"], "idx": i, "target": norm_target(o["target"]),
                            "text": f"{o['target']} {o['bits']} {o['context']}", "bits": parse_bits(o["bits"]),
                            "context": o["context"], "configs": set(o["configs"])})
    return obs


def explain(m, cfg, obs):
    """{bit: [observables that explain it]} of one difference."""
    tags = set(m["ctx"].split("+")) | {"any"}
    return {b: [o for o in obs if cfg in o["configs"] and o["context"] in tags and b in o["bits"]
                and fnmatch.fnmatchcase(m["target"], o["target"])] for b in m["bits"]}


def check_frozen(exp_path):
    frozen = os.path.join(os.path.dirname(os.path.abspath(exp_path)), "expected_diff.sha256")
    if not os.path.isfile(frozen):
        raise Stop("expected_diff.json is not frozen (no expected_diff.sha256): Gate S5-A first (rule Q2)")
    rec = open(frozen).read().split()[0]
    if rec != sha256(exp_path):
        raise Stop("expected_diff.json differs from expected_diff.sha256: a change needs approval and a revision "
                   "row (rule Q2)")
    return rec


def classify(mode, runs, exp_path=None, mutant_ids=None):
    s = {"mode": mode, "runs": len(runs), "invalid": [], "configs": sorted({r["cfg"] for r in runs if r["cfg"]}),
         "mismatches": sum(len(r["mism"]) for r in runs), "coverage": {}, "verdict": None}
    for r in runs:
        for p in r["problems"]:
            s["invalid"].append(f"{r['log']}: {p}")
    s["coverage"] = coverage([r for r in runs if not r["problems"]])
    gaps = {c: v["gaps"] for c, v in s["coverage"].items() if v["gaps"]}
    obs = load_observables(exp_path) if exp_path else None
    if exp_path:
        s["expected_sha256"] = sha256(exp_path)
    if mode == "control":
        missing = [c for c in CONFIGS if c not in s["configs"]]
        s["missing_configs"] = missing
        ok = runs and not s["invalid"] and s["mismatches"] == 0 and not gaps and not missing
        s["verdict"] = "PASS" if ok else "FAIL"
    elif mode == "mutant":
        ids = [str(i) for i in (mutant_ids or [])]
        per = {}
        for r in runs:
            per.setdefault(r["tag"], []).append(r)
        s["mutants"] = {}
        for i in ids:
            rs = per.get(f"mut{i}", [])
            outside = None
            if obs is not None:
                outside = sum(1 for r in rs for m in r["mism"]
                              if any(not h for h in explain(m, r["cfg"], obs).values()))
            s["mutants"][i] = {"runs": len(rs), "mismatches": sum(len(r["mism"]) for r in rs),
                               "errors": sum(len(r["problems"]) for r in rs), "outside_expected": outside,
                               "caught": bool(rs) and any(r["mism"] or r["problems"] for r in rs)}
        s["unknown_tags"] = sorted(t for t in per if t not in {f"mut{i}" for i in ids})
        s["invalid"] = []                       # a mutant that breaks a run is caught, not an invalid control
        ok = ids and all(v["caught"] for v in s["mutants"].values()) and not s["unknown_tags"]
        s["verdict"] = "PASS" if ok else "FAIL"
    else:
        findings, hits = {}, {}
        for r in runs:
            if r["problems"]:
                continue
            for m in r["mism"]:
                ex = explain(m, r["cfg"], obs)
                bad = {b for b, h in ex.items() if not h}
                for key in {(o["req"], o["idx"], r["cfg"]) for h in ex.values() for o in h}:
                    hits[key] = hits.get(key, 0) + 1          # differences, not bits
                if bad:
                    key = (r["cfg"], m["target"], bits_text(bad), m["ctx"])
                    f = findings.setdefault(key, {"config": r["cfg"], "target": m["target"], "bits": bits_text(bad),
                                                  "ctx": m["ctx"], "count": 0, "x": False,
                                                  "first": f"{r['log']} op {m['op']} {m['kind']} addr {m['addr']}: "
                                                           f"unit {m['a']}, other {m['b']}"})
                    f["count"] += 1
                    f["x"] = f["x"] or m["x"]
        c_unseen, u_seen = [], []
        for o in obs:
            for c in sorted(o["configs"] & set(s["configs"])):
                n = hits.get((o["req"], o["idx"], c), 0)
                if o["cat"] == "C" and n == 0:
                    c_unseen.append(f"{o['req']} {o['text']} at {c}")
                if o["cat"] == "U":
                    u_seen.append(f"{o['req']} {o['text']} at {c}: {n} difference(s)")
        s["unexplained"] = sorted(findings.values(), key=lambda f: (f["config"], f["target"], f["bits"]))
        s["c_not_seen"] = c_unseen
        s["u_record"] = u_seen
        s["explained_hits"] = {f"{k[0]}#{k[1]}@{k[2]}": v for k, v in sorted(hits.items())}
        s["missing_configs"] = [c for c in CONFIGS if c not in s["configs"]]
        ok = runs and not s["invalid"] and not s["unexplained"] and not c_unseen and not gaps \
            and not s["missing_configs"]
        s["verdict"] = "CLEAN" if ok else "FINDINGS"
    return s


def write_summary(s, out):
    os.makedirs(out, exist_ok=True)
    json.dump(s, open(os.path.join(out, f"summary_{s['mode']}.json"), "w"), indent=1)
    L = [f"# Differential comparison of S5: {s['mode']}", "",
         f"Verdict: **{s['verdict']}**; {s['runs']} runs, configurations {', '.join(s['configs'])}, "
         f"{s['mismatches']} differences", ""]
    if s.get("expected_sha256"):
        L += [f"expected_diff.json sha256 {s['expected_sha256']}", ""]
    if s["invalid"]:
        L += ["## Invalid runs", ""] + [f"- {x}" for x in s["invalid"]] + [""]
    L += ["## Coverage", "", "| Configuration | Bins hit | Gaps | Not applicable |", "|---|---|---|---|"]
    for c, v in s["coverage"].items():
        L.append(f"| {c} | {v['hit']}/{v['required']} | {', '.join(v['gaps']) or 'none'} | "
                 f"{', '.join(v['na']) or 'none'} |")
    L.append("")
    if s["mode"] == "mutant":
        L += ["## Mutants", "", "| Mutant | Runs | Differences | Run errors | Outside expected_diff | Caught |",
              "|---|---|---|---|---|---|"]
        for i, v in s["mutants"].items():
            L.append(f"| {i} | {v['runs']} | {v['mismatches']} | {v['errors']} | "
                     f"{'n/a' if v['outside_expected'] is None else v['outside_expected']} | "
                     f"{'yes' if v['caught'] else 'NO'} |")
        L.append("")
    if s["mode"] == "hand":
        L += ["## Unexplained differences (findings)", "",
              "| Configuration | Target | Bits | Context | Count | First |", "|---|---|---|---|---|---|"]
        L += [f"| {f['config']} | {f['target']} | {f['bits']} | {f['ctx']} | {f['count']} | {f['first']}"
              f"{' (x)' if f['x'] else ''} |" for f in s["unexplained"]] or ["| none | | | | | |"]
        L += ["", "## C observables never seen (findings)", ""] + ([f"- {x}" for x in s["c_not_seen"]] or ["none"])
        L += ["", "## U observables (recorded)", ""] + ([f"- {x}" for x in s["u_record"]] or ["none"])
        L += ["", "## Differences explained, per observable", ""]
        L += [f"- {k}: {v}" for k, v in s["explained_hits"].items()] or ["none"]
        L.append("")
    open(os.path.join(out, f"summary_{s['mode']}.md"), "w").write("\n".join(L))


# ---------------------------------------------------------------- selftest
def selftest():
    t = tempfile.mkdtemp(prefix="hc_selftest_")
    res = []

    def ok(name, cond):
        res.append((name, bool(cond)))
        print(f"selftest: {'PASS' if cond else 'FAIL'} {name}")

    try:
        inp = os.path.join(t, "inputs")
        os.makedirs(inp)
        open(os.path.join(inp, INPUTS[0]), "w").write("The lane map resets to 0xE4.\nA write takes two cycles.\n")
        open(os.path.join(inp, INPUTS[1]), "w").write("The lane map resets to 0x04 at 2 lanes.\nA write takes "
                                                      "three cycles.\nNew rule here.\n")
        rq = {"about": "t", "requirements": [
            {"req_id": "REQ-001", "v0.19": {"text": "a"}, "v0.21": {"text": "a"}},
            {"req_id": "REQ-002", "v0.19": {"text": "b"}, "v0.21": {"text": "b"}},
            {"req_id": "REQ-003", "v0.19": None, "v0.21": {"text": "c"}},
            {"req_id": "REQ-004", "v0.19": {"text": "d"}, "v0.21": None}]}
        json.dump(rq, open(os.path.join(inp, INPUTS[2]), "w"))
        sh = {f: sha256(os.path.join(inp, f)) for f in INPUTS}

        def exp(entries):
            p = os.path.join(t, "expected_diff.json")
            json.dump({"about": "t", "inputs": sh, "configs": list(CONFIGS), "entries": entries}, open(p, "w"))
            return p

        good = [
            {"req_id": "REQ-001", "category": "S", "quote_v019": "A write takes two cycles.",
             "quote_v021": "three cycles.", "observables": [], "rationale": "r"},
            {"req_id": "REQ-002", "category": "C", "quote_v019": "The lane map resets to 0xE4.",
             "quote_v021": "The lane map resets to 0x04 at 2 lanes.", "v019_outcome": "E4", "v021_outcome": "04",
             "observables": [{"target": "REG:CFG_LANE", "bits": "7:4", "context": "reset_value", "configs": ["2,3"]}],
             "rationale": "r"},
            {"req_id": "REQ-003", "category": "U", "quote_v019": None, "quote_v021": "New rule here.",
             "v019_outcome": "silent", "v021_outcome": "defined",
             "observables": [{"target": "PORT:cfg_lane_map", "bits": "1", "context": "any", "configs": ["2,3"]}],
             "rationale": "r"},
            {"req_id": "REQ-004", "category": "X", "quote_v019": "A write takes two cycles.", "quote_v021": None,
             "observables": [], "rationale": "r", "reason_not_observable": "cycle timing"}]
        p = exp(good)
        pr, _, cnt = check_expected(p, inp)
        ok("check-expected: a well-formed list has no problem", not pr and cnt == {"S": 1, "C": 1, "U": 1, "T": 0,
                                                                                    "X": 1})

        def bad(name, mutate, needle):
            e = json.loads(json.dumps(good))
            mutate(e)
            pr2, _, _ = check_expected(exp(e), inp)
            ok(f"check-expected: {name}", any(needle in x for x in pr2))

        bad("a quote that is not in its HAS", lambda e: e[0].update(quote_v019="A write takes 2 cycles."),
            "not a substring")
        bad("a quote of the wrong version", lambda e: e[0].update(quote_v021="two cycles."), "not a substring")
        bad("a null quote of a version that has the text", lambda e: e[0].update(quote_v019=None), "is null")
        bad("a requirement twice", lambda e: e.append(dict(e[0])), "2 entries")
        bad("a requirement missing", lambda e: e.pop(0), "no entry")
        bad("an unknown category", lambda e: e[0].update(category="Q"), "category")
        bad("a C entry without observables", lambda e: e[1].update(observables=[]), "without observables")
        bad("an S entry with observables", lambda e: e[0].update(observables=e[1]["observables"]),
            "with observables")
        bad("reversed bits", lambda e: e[1]["observables"][0].update(bits="4:7"), "lsb above msb")
        bad("bits beyond the port width", lambda e: e[2]["observables"][0].update(target="PORT:cfg_lane_pol",
                                                                                   bits="3"), "beyond its width")
        bad("an unknown target", lambda e: e[1]["observables"][0].update(target="REG:NOPE"), "not an observation")
        bad("an unknown context", lambda e: e[1]["observables"][0].update(context="sometimes"), "context")
        bad("an X entry without reason", lambda e: e[3].pop("reason_not_observable"), "without reason")
        open(os.path.join(inp, INPUTS[0]), "a").write("x")
        pr3, _, _ = check_expected(exp(good), inp)
        ok("check-expected: an input changed after the list", any("inputs: sha256" in x for x in pr3))
        open(os.path.join(inp, INPUTS[0]), "w").write("The lane map resets to 0xE4.\nA write takes two cycles.\n")

        p = exp(good)
        req = {n: required_bins(n)[0] for n in (4, 2, 1)}

        def log(name, cfg, mism=(), done=True, cov_drop=(), tag="hand", count=None):
            n, w = cfg.split(",")
            L = [f"HC CONFIG N={n} W={w} SEED=1 OPS=10 SETTLE=12 TAG={tag}"]
            for (target, xor, ctx) in mism:
                L.append(f"HC MISMATCH op=3 kind=read target={target} xor={xor} a=00000000 b={xor} ctx={ctx} addr=18")
            L += [f"HC COV {b} 1" for b in req[int(n)] if b not in cov_drop]
            if done:
                L.append(f"HC DONE ops=10 mismatches={len(mism) if count is None else count} errors=0")
            fp = os.path.join(t, name)
            open(fp, "w").write("\n".join(L) + "\n")
            return fp

        def run(mode, logs, **kw):
            return classify(mode, [parse_log(x) for x in logs], **kw)

        clean = [log("c48.log", "4,8"), log("c23.log", "2,3", [("REG:CFG_LANE", "00000030", "any+reset_value")]),
                 log("c11.log", "1,1")]
        s = run("hand", clean, exp_path=p)
        ok("hand: a predicted C difference is explained and the list is CLEAN", s["verdict"] == "CLEAN"
           and not s["unexplained"] and not s["c_not_seen"])
        s = run("hand", clean[:1] + [log("s23.log", "2,3", [("REG:CFG_LANE", "00000030", "any+reset_value"),
                                                              ("REG:CFG_HS_SETTLE", "00000001", "any")])] + clean[2:],
                exp_path=p)
        ok("hand: a planted difference on an S observable is a finding (rule Q5)", s["verdict"] == "FINDINGS"
           and [f["target"] for f in s["unexplained"]] == ["REG:CFG_HS_SETTLE"])
        s = run("hand", clean[:1] + [log("b23.log", "2,3", [("REG:CFG_LANE", "00000330", "any+reset_value")])]
                + clean[2:], exp_path=p)
        ok("hand: bits outside the C bits are a finding, the C bits are not", s["unexplained"]
           and s["unexplained"][0]["bits"] == "9:8")
        s = run("hand", clean[:1] + [log("x23.log", "2,3", [("REG:CFG_LANE", "00000030", "any+reset_value"),
                                                             ("REG:CFG_LANE", "00000030", "any")])] + clean[2:],
                exp_path=p)
        ok("hand: a C difference out of its context is a finding", len(s["unexplained"]) == 1
           and s["unexplained"][0]["ctx"] == "any")
        s = run("hand", [log("w48.log", "4,8", [("REG:CFG_LANE", "00000030", "any+reset_value")])] + clean[1:],
                exp_path=p)
        ok("hand: a C difference at a configuration it does not list is a finding", len(s["unexplained"]) == 1
           and s["unexplained"][0]["config"] == "4,8")
        s = run("hand", [clean[0], log("n23.log", "2,3"), clean[2]], exp_path=p)
        ok("hand: a C observable never seen is a finding (rule Q4)", s["verdict"] == "FINDINGS"
           and s["c_not_seen"] and not s["unexplained"])
        s = run("hand", clean[:1] + [log("u23.log", "2,3", [("REG:CFG_LANE", "00000030", "any+reset_value"),
                                                             ("PORT:cfg_lane_map", "00000002", "any")])] + clean[2:],
                exp_path=p)
        ok("hand: a U difference is accepted and recorded", s["verdict"] == "CLEAN"
           and any("REQ-003" in x and "1 difference" in x for x in s["u_record"]))
        ok("hand: a U observable not seen is no finding", run("hand", clean, exp_path=p)["verdict"] == "CLEAN")
        narrow = json.loads(json.dumps(good))
        narrow[1]["observables"][0]["context"] = "written"
        narrow[2]["observables"][0]["context"] = "presetn_toggle_high"
        pn = exp(narrow)
        ok("check-expected: the contexts written and presetn_toggle_high are known", not check_expected(pn, inp)[0])
        s = run("hand", clean[:1] + [log("nw23.log", "2,3", [("REG:CFG_LANE", "00000030", "any+written"),
                                                              ("REG:CFG_LANE", "00000030", "any+reset_value"),
                                                              ("PORT:cfg_lane_map", "00000002",
                                                               "any+reset_value+after_presetn+presetn_toggle_high"),
                                                              ("PORT:cfg_lane_map", "00000002",
                                                               "any+reset_value+after_presetn")])] + clean[2:],
                exp_path=pn)
        ok("hand: a narrowed context explains only its own differences", sorted(f["ctx"] for f in s["unexplained"])
           == ["any+reset_value", "any+reset_value+after_presetn"])
        p = exp(good)
        s = run("hand", clean[:1] + [log("xx23.log", "2,3", [("REG:CFG_LANE", "000000x0", "any+reset_value")])]
                + clean[2:], exp_path=p)
        ok("hand: an x digit counts its four bits (all four in the C bits: explained, counted once)",
           s["verdict"] == "CLEAN" and s["explained_hits"].get("REQ-002#0@2,3") == 1)
        s = run("hand", clean[:1] + [log("xy23.log", "2,3", [("REG:CFG_LANE", "00000x30", "any+reset_value")])]
                + clean[2:], exp_path=p)
        ok("hand: an x digit outside the C bits is a finding marked x", s["unexplained"]
           and s["unexplained"][0]["bits"] == "11:8" and s["unexplained"][0]["x"])
        s = run("hand", [log("d48.log", "4,8", done=False)] + clean[1:], exp_path=p)
        ok("hand: a run without HC DONE is invalid", s["verdict"] == "FINDINGS" and s["invalid"])
        s = run("hand", [log("k48.log", "4,8", count=3)] + clean[1:], exp_path=p)
        ok("hand: a count in HC DONE that the lines do not match is invalid", s["invalid"])
        s = run("hand", [log("g48.log", "4,8", cov_drop=("sat_CNT_ERRESC",))] + clean[1:], exp_path=p)
        ok("hand: a coverage gap is not CLEAN (rule Q4)", s["verdict"] == "FINDINGS"
           and s["coverage"]["4,8"]["gaps"] == ["sat_CNT_ERRESC"])
        ok("hand: a missing configuration is not CLEAN", run("hand", clean[:2], exp_path=p)["verdict"] == "FINDINGS")
        ok("coverage: lane_dead_bits_written does not apply at 4 lanes and is required at 2",
           "lane_dead_bits_written" in required_bins(2)[0] and "lane_dead_bits_written" in required_bins(4)[1])

        ctl = [log("k1.log", "4,8", tag="unit"), log("k2.log", "2,3", tag="unit"), log("k3.log", "1,1", tag="unit")]
        ok("control: no difference and every bin hit is PASS", run("control", ctl)["verdict"] == "PASS")
        ok("control: one difference is FAIL", run("control", ctl[:2] + [log(
            "k4.log", "1,1", [("APB:pslverr", "00000001", "any")], tag="unit")])["verdict"] == "FAIL")
        ok("control: a missing configuration is FAIL", run("control", ctl[:2])["verdict"] == "FAIL")
        ok("control: a coverage gap is FAIL", run("control", ctl[:2] + [log(
            "k5.log", "1,1", cov_drop=("op_presetn",), tag="unit")])["verdict"] == "FAIL")

        m1 = log("m1.log", "4,8", [("REG:CNT_ERRESC", "00000001", "any")], tag="mut1")
        m2 = log("m2.log", "4,8", tag="mut2")
        m3 = log("m3.log", "4,8", done=False, tag="mut3")
        s = run("mutant", [m1, m3], mutant_ids=[1, 3])
        ok("mutant: a difference or a broken run catches the mutant", s["verdict"] == "PASS")
        ok("mutant: a mutant without difference is FAIL", run("mutant", [m1, m2], mutant_ids=[1, 2])["verdict"]
           == "FAIL")
        ok("mutant: a listed mutant without run is FAIL", run("mutant", [m1], mutant_ids=[1, 2])["verdict"] == "FAIL")
        ok("mutant: a run of an unlisted mutant is FAIL", run("mutant", [m1, m2], mutant_ids=[1])["verdict"]
           == "FAIL")
        s = run("mutant", [m1], mutant_ids=[1], exp_path=p)
        ok("mutant: differences outside expected_diff are counted", s["mutants"]["1"]["outside_expected"] == 1)

        try:
            check_frozen(p)
            ok("hand: refused while expected_diff.json is not frozen (rule Q2)", False)
        except Stop:
            ok("hand: refused while expected_diff.json is not frozen (rule Q2)", True)
        open(os.path.join(t, "expected_diff.sha256"), "w").write(f"{sha256(p)}  expected_diff.json\n")
        try:
            check_frozen(p)
            ok("hand: runs once frozen", True)
        except Stop:
            ok("hand: runs once frozen", False)
        open(p, "a").write(" ")
        try:
            check_frozen(p)
            ok("hand: refused after a change of the frozen list", False)
        except Stop:
            ok("hand: refused after a change of the frozen list", True)
        ok("bits: '7:4,1' parses", parse_bits("7:4,1") == {7, 6, 5, 4, 1} and bits_text({9, 8, 3}) == "9:8,3")
        ok("targets: unmapped offsets are normalized", norm_target("REG:UNMAPPED@0x4c") == "REG:UNMAPPED@0x4C")
    finally:
        shutil.rmtree(t, ignore_errors=True)
    bad_ = [n for n, v in res if not v]
    print(f"selftest: {len(res) - len(bad_)}/{len(res)} PASS")
    return 0 if not bad_ else 1


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("inputs")
    a.add_argument("--out", required=True)
    for name in ("check-expected", "freeze"):
        a = sub.add_parser(name)
        a.add_argument("--expected", default=EXPECTED)
        a.add_argument("--inputs", required=True, help="folder of the three inputs (compare.py inputs --out)")
    a = sub.add_parser("classify")
    a.add_argument("--mode", choices=("control", "mutant", "hand"), required=True)
    a.add_argument("--expected", default=None)
    a.add_argument("--mutants", default=None, help="file with the ids of the mutants, one per line")
    a.add_argument("--out", required=True)
    a.add_argument("logs", nargs="+")
    sub.add_parser("selftest")
    args = ap.parse_args()
    try:
        if args.cmd == "selftest":
            sys.exit(selftest())
        if args.cmd == "inputs":
            for f, h in build_inputs(args.out).items():
                print(f"{h}  {f}")
            sys.exit(0)
        if args.cmd in ("check-expected", "freeze"):
            probs, warns, counts = check_expected(args.expected, args.inputs)
            print("check-expected: categories " + ", ".join(f"{c} {n}" for c, n in counts.items()))
            for w in warns:
                print(f"check-expected: WARN {w}")
            for p in probs:
                print(f"check-expected: PROBLEM {p}")
            print(f"check-expected: {len(probs)} problem(s), {len(warns)} warning(s): {'FAIL' if probs else 'PASS'}")
            if probs:
                sys.exit(1)
            if args.cmd == "freeze":
                frozen = os.path.join(os.path.dirname(os.path.abspath(args.expected)), "expected_diff.sha256")
                open(frozen, "w").write(f"{sha256(args.expected)}  expected_diff.json\n")
                print(f"freeze: expected_diff.json sha256 {sha256(args.expected)} written to {frozen}")
            sys.exit(0)
        exp = args.expected
        if args.mode == "hand":
            exp = exp or EXPECTED
            check_frozen(exp)
        ids = [x.strip() for x in open(args.mutants) if x.strip()] if args.mutants else None
        if args.mode == "mutant" and not ids:
            raise Stop("mode mutant needs --mutants")
        runs = [parse_log(x) for x in args.logs]
        s = classify(args.mode, runs, exp_path=exp, mutant_ids=ids)
        write_summary(s, args.out)
        print(f"compare {args.mode}: {s['runs']} runs, {s['mismatches']} differences, invalid {len(s['invalid'])}: "
              f"{s['verdict']} ({os.path.join(args.out, 'summary_' + args.mode + '.md')})")
        sys.exit(0 if s["verdict"] in ("PASS", "CLEAN") else 1)
    except Stop as e:
        print(f"compare: cannot run: {e}")
        sys.exit(2)


if __name__ == "__main__":
    main()
