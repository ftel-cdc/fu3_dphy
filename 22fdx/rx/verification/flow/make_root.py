#!/usr/bin/env python3
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Origin          : the design-root builder of the flow kit of the reference IP of the in-house RTL flow,
#                   adapted on 2026-11-28 by Ho Khanh Linh (linhhk26@fpt.com) to 22fdx/rx (LOCK.json, kind
#                   adapted, with the reasons).
#-------------------------------------------------------------------------------
"""Design root of one unit of the RTL flow, built from 22fdx/rx (verification/flow/RUNBOOK.md, section 1).

Steps, each reported on one line:
  1. a git worktree of the flow checkout $FTEL_RTL_FLOW at its pinned commit (the one of the record of the unit in
     verification/flow/import.json, else b786e33) on the branch dphy/<unit> (--detach: no branch), in
     $FTEL_RTL_WORK/<unit>; the branch is never pushed;
  2. the sources of verification/<unit>/flow/ copied into it (none for a new unit); in the text records the names
     $FTEL_RTL_ROOT, $FTEL_RTL_RULE and $FTEL_VER_RULE that the import wrote are given back their values (the rule
     files are found in spec_template/, so that their names never enter this repository);
  3. for a unit already imported: the RTL from digital/logical/ or top/logical/ (the copyright that the import put
     on top removed), the bench, the checker and the adapter from verification/<unit>/ back to src/tb, src/sva and
     src/verification, their filelists, and the shared rule check at work/rtl/selfcheck/rule_check.py; every
     restored file is checked by applying the rewrite of the import again: it must give the file of the repository;
     for an imported unit, one in progress and a new one alike, the cells of the IP (REUSE of the import: sync,
     tsync, rst_sync, cg, clk_inv) are copied from digital/logical/ byte for byte, read-only, into src/reuse/ (an
     imported unit: each equal to the sha256 of its record), and so are the generated files (GIVEN: the register
     file of Block No. 8): from digital/logical/ for an imported unit (equal to the sha256 of its record), else
     generated afresh by verification/flow/csr_gen.py. Which ones: those of the filelist of the unit, or for a new
     unit those that the manifest of its block file names under reuse and given (module names);
     for a unit verified in place (rtl_in_place of its manifest, RULE_DELTA RD-20), new or imported: its RTL from
     <target>/logical/ byte for byte and read-only into src/rtl/ (an imported unit: each equal to the sha256 of its
     record), its two packages and its cells into src/reuse/, and src/rtl/filelist.f made from them;
  4. the specification of the unit made again by verification/flow/flow_spec.py into spec/, compared with the
     sha256 recorded by Phase 1;
  5. verif.mk of the root replaced by an include of verification/flow/verif.mk when the unit has a unit.json or no
     verif.mk of its own; a verif.mk of the unit that starts with that include is kept as copied; work/flow_env.sh
     with the environment of the root;
  6. the build scripts of Phase 1, 2 and 3a run again in the root (work/build_structured_spec.py,
     work/build_config.py, work/build_contract.py), each record compared with its copy from the repository.

Usage: make_root.py <unit> [--update] [--commit SHA] [--detach]
       make_root.py selftest       planted cases on a scratch repository and a scratch flow checkout
Environment: FTEL_RTL_FLOW (checkout of the flow), FTEL_RTL_WORK (folder of the design roots, outside this
repository); FTEL_PYTHON or PYTHON (Python 3.12 with jsonschema and PyYAML; default: the Python of this script).
Exit status: 0 = done, 1 = a step failed, 2 = an input is missing.
"""
import argparse
import ast
import contextlib
import difflib
import fcntl
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flow_import as imp                              # noqa: E402
import flow_spec                                       # noqa: E402
from lock import env as dot_env                        # noqa: E402  (environment, else verification/.env)

DEFAULT_COMMIT = "b786e33"
TOKENS = ("$FTEL_RTL_ROOT", "$FTEL_RTL_RULE", "$FTEL_VER_RULE")
BUILD_1_2 = ["work/build_structured_spec.py", "work/build_config.py"]
BUILD_3A = "work/build_contract.py"
STUB = """#-------------------------------------------------------------------------------
# verif.mk of a design root, written by verification/flow/make_root.py: the shared recipes of 22fdx/rx.
#-------------------------------------------------------------------------------
ifneq ($(wildcard $(ROOT)/unit.json),)
ifneq ($(wildcard $(DPHY_RX_ROOT)/verification/flow/verif.mk),)
include $(DPHY_RX_ROOT)/verification/flow/verif.mk
else
$(warning verification targets off: DPHY_RX_ROOT=$(DPHY_RX_ROOT) is not 22fdx/rx; source work/flow_env.sh)
endif
endif
"""
fail = imp.fail
Stop = imp.Stop
FLOW_LOCK_HELD = "FTEL_FLOW_LOCK_HELD"     # the lock file of the flow checkout that this process or a parent holds


def say(step, text):
    print(f"make_root: {step}: {text}", flush=True)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def os_used_before_import(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    imp_line = min((n.lineno for n in tree.body if isinstance(n, ast.Import) and any(a.name == "os" for a in n.names)),
                   default=None)
    use = min((n.lineno for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "os"), default=None)
    return use is not None and (imp_line is None or use < imp_line)


def copy_sources(src_dir, root):
    copied = []
    if not os.path.isdir(src_dir):
        return copied
    for dirpath, dirs, files in os.walk(src_dir):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in files:
            rel = os.path.relpath(os.path.join(dirpath, f), src_dir)
            dst = os.path.join(root, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(os.path.join(dirpath, f), dst)
            copied.append(rel)
    return sorted(copied)


def give_back(root, copied, values):
    n_files = 0
    for rel in copied:
        p = os.path.join(root, rel)
        if rel.endswith(".py"):
            continue
        try:
            t = open(p, encoding="utf-8").read()
        except UnicodeDecodeError:
            continue
        new = t
        for k in TOKENS:
            new = new.replace(k, values[k])
        if new != t:
            open(p, "w", encoding="utf-8").write(new)
            n_files += 1
    return n_files


def read_only_copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        os.chmod(dst, 0o644)
    shutil.copyfile(src, dst)
    os.chmod(dst, 0o444)


def give_cells(root, names, rec=None):
    """Cells of the IP and generated files, read-only, into src/reuse/: the cells byte for byte from digital/logical/;
    the generated files from digital/logical/ for an imported unit (rec), else a fresh generation of csr_gen.py."""
    bad, out, fresh = [], [], None
    for n in names:
        src = os.path.join(imp.REPO, "digital", "logical", n)
        if n in imp.REUSE + imp.PACKAGES:            # a package only for a unit verified in place (RD-20)
            what = "package" if n in imp.PACKAGES else "cell"
            if rec is not None and sha(open(src, encoding="utf-8").read()) != rec.get("reuse", {}).get(n[:-3]):
                bad.append(f"digital/logical/{n} ({what} of the IP, changed since the import)")
            read_only_copy(src, os.path.join(root, imp.REUSE_DIR, n))
        elif n in imp.GIVEN:
            if rec is not None:
                if not os.path.isfile(src) or sha(open(src, encoding="utf-8").read()) != rec.get("given", {}).get(n[:-3]):
                    bad.append(f"digital/logical/{n} (generated file, changed since the import)")
                    continue
            else:
                fresh = fresh or imp.generated()
                src = os.path.join(root, "work", "given", n)
                os.makedirs(os.path.dirname(src), exist_ok=True)
                open(src, "w", encoding="utf-8").write(fresh[n])
            read_only_copy(src, os.path.join(root, imp.REUSE_DIR, n))
        else:
            continue
        out.append(f"{imp.REUSE_DIR}/{n}")
    return out, bad


def manifest_cells(unit):
    """The cells of the IP and the generated files that the manifest of the block file of a new unit names."""
    folder, path = flow_spec.find_block(unit) if imp.REPO == flow_spec.RX else scratch_block(unit)
    man, _ = flow_spec.split_front(open(path, encoding="utf-8").read(), os.path.basename(path))
    names = [f"{m}.sv" for key in ("reuse", "given") for m in man.get(key, [])]
    ok_reuse = imp.REUSE + (imp.PACKAGES if man.get("rtl_in_place") else ())   # packages: in place only (RD-20)
    wrong = [n for n in names[:len(man.get("reuse", []))] if n not in ok_reuse] + \
            [n for n in names[len(man.get("reuse", [])):] if n not in imp.GIVEN]
    if wrong:
        fail(f"the manifest of {unit} names {wrong}: reuse takes {list(ok_reuse)}, given takes {list(imp.GIVEN)} "
             "(module names, without .sv; the two packages only with rtl_in_place)")
    return names


def give_in_place(unit, root, rec=None):
    """The RTL of a unit verified in place (RULE_DELTA RD-20): the files that rtl_in_place of its manifest names, from
    <target>/logical/ byte for byte and read-only into src/rtl/; the packages and cells of its manifest (an imported
    unit: of its record) into src/reuse/; src/rtl/filelist.f with the packages first, then the cells, then the RTL.
    For an imported unit the files are those of its record, each equal to its sha256 there."""
    target = rec["target"] if rec else imp.target_of(unit)
    names = [f"{m}.sv" for m in imp.in_place(unit)]
    bad = []
    if rec is not None:
        kept = [f"{m}.sv" for m in rec["rtl_in_place"]]
        if sorted(kept) != sorted(names):
            bad.append(f"rtl_in_place of the manifest {sorted(names)} is not that of the import {sorted(kept)}")
        names = kept
    rtl_dir = os.path.join(root, "src", "rtl")
    os.makedirs(rtl_dir, exist_ok=True)
    bad += [f"src/rtl/{os.path.basename(p)} (not named by rtl_in_place)"
            for p in glob.glob(os.path.join(rtl_dir, "*.sv")) if os.path.basename(p) not in names]
    out = []
    for n in names:
        src = os.path.join(imp.REPO, target, "logical", n)
        if not os.path.isfile(src):
            bad.append(f"{target}/logical/{n} (named by rtl_in_place, not found)")
            continue
        if rec is not None and sha(open(src, encoding="utf-8").read()) != rec.get("rtl_in_place", {}).get(n[:-3]):
            bad.append(f"{target}/logical/{n} (RTL verified in place, changed since its Gate 5: verify the unit again)")
        read_only_copy(src, os.path.join(rtl_dir, n))
        out.append(f"src/rtl/{n}")
    reuse = [f"{m}.sv" for key in ("given", "reuse") for m in rec.get(key, {})] if rec else manifest_cells(unit)
    first = [n for n in imp.PACKAGES if n in reuse] + [n for n in reuse if n not in imp.PACKAGES]
    got, cell_bad = give_cells(root, first, rec)
    open(os.path.join(rtl_dir, "filelist.f"), "w").write(
        "".join(f"{imp.REUSE_DIR}/{n}\n" for n in first) + "".join(f"src/rtl/{n}\n" for n in names))
    return out + got + ["src/rtl/filelist.f"], bad + cell_bad


def restore(unit, rec, root, u):
    """RTL, bench, checker and adapter of an imported unit back at their places in the design root; the RTL of a unit
    verified in place from <target>/logical/ as it is (give_in_place)."""
    files, target = rec["files"], rec["target"]
    if rec.get("rtl_in_place"):
        out, bad = give_in_place(unit, root, rec)
    else:
        flist = os.path.join(imp.REPO, target, "logical", f"filelist_{unit}.f")
        names = [os.path.basename(ln.strip()) for ln in open(flist) if ln.strip() and not ln.startswith("//")]
        given = [n for n in names if n in imp.GIVEN]
        names = [n for n in names if n not in imp.GIVEN]
        bad, out = [], []
        os.makedirs(os.path.join(root, "src", "rtl"), exist_ok=True)
        for n in names:
            key = f"{target}/logical/{n}"
            t = open(os.path.join(imp.REPO, key), encoding="utf-8").read()
            flow = t[len(imp.COPYRIGHT):] if t.startswith(imp.COPYRIGHT) else t
            if sha(imp.rewrite(flow, True)) != files.get(key):
                bad.append(key)
            open(os.path.join(root, "src", "rtl", n), "w", encoding="utf-8").write(flow)
            out.append(f"src/rtl/{n}")
        reuse = [f"{m}.sv" for m in rec.get("reuse", {})]
        got, cell_bad = give_cells(root, given + reuse, rec)
        out += got
        bad += cell_bad
        open(os.path.join(root, "src", "rtl", "filelist.f"), "w").write(
            "".join(f"{imp.REUSE_DIR}/{n}\n" for n in given + reuse) + "".join(f"src/rtl/{n}\n" for n in names))
    sva = {os.path.basename(p): p for p in (u["sva_files"] if u else [])}
    pre = f"verification/{unit}/"
    for key in sorted(files):
        if not key.startswith(pre) or key.startswith(pre + "flow/"):
            continue
        rel = key[len(pre):]
        if rel == "dut_adapter.sv":
            dst = "src/verification/dut_adapter.sv"
        elif rel in sva or (not u and rel.endswith("_sva.sv")):
            dst = sva.get(rel, f"src/sva/{rel}")
        else:
            dst = f"src/tb/{rel}"
        t = open(os.path.join(imp.REPO, key), encoding="utf-8").read()
        if sha(imp.rewrite(t, False)) != files[key]:
            bad.append(key)
        os.makedirs(os.path.dirname(os.path.join(root, dst)), exist_ok=True)
        open(os.path.join(root, dst), "w", encoding="utf-8").write(t)
        out.append(dst)
    lists = {"src/sva/filelist_sva.f": "".join(f"{p}\n" for p in sorted(o for o in out if o.startswith("src/sva/"))),
             "src/tb/filelist_tb.f": "+incdir+src/tb\n" + "".join(
                 f"{p}\n" for p in sorted(o for o in out if o.startswith("src/tb/") and o.endswith(".sv")
                                          and o.count("/") == 2))}
    for p, text in lists.items():
        os.makedirs(os.path.dirname(os.path.join(root, p)), exist_ok=True)
        open(os.path.join(root, p), "w").write(text)
    rc = os.path.join(root, "work", "rtl", "selfcheck", "rule_check.py")
    os.makedirs(os.path.dirname(rc), exist_ok=True)
    shutil.copyfile(os.path.join(HERE, "rule_check.py"), rc)
    return out + list(lists) + ["work/rtl/selfcheck/rule_check.py"], bad


def run_builder(py, root, rel, env):
    path = os.path.join(root, rel)
    note = " (NOTE: the script uses os before it imports it; run with os given)" if os_used_before_import(path) else ""
    code = ("import os, runpy, sys; p = sys.argv[1]; sys.argv = [p]; "
            "runpy.run_path(p, init_globals={'os': os}, run_name='__main__')")
    p = run([py, "-I", "-c", code, path], cwd=root, env=env)
    last = (p.stdout.strip().splitlines() or [""])[-1]
    if p.returncode:
        fail(f"{rel}: exit {p.returncode}\n{p.stdout[-1500:]}{p.stderr[-1500:]}")
    say("build", f"{rel}: {last[:160]}{note}")


@contextlib.contextmanager
def flow_lock(flow, wait_s=None):
    """One user at a time of the worktrees of the flow checkout, for units run in parallel (RULE_DELTA RD-21):
    make_root.py adds a worktree, and unit_regress.py checks that its run leaves the list of worktrees as it found it.
    The lock is a file in the git folder of the checkout; a second user waits for it (FTEL_FLOW_LOCK_WAIT seconds,
    default 3600) and then stops. Held again by the same process or by a child (FTEL_FLOW_LOCK_HELD), it does not
    wait for itself."""
    p = run(["git", "-C", flow, "rev-parse", "--path-format=absolute", "--git-common-dir"])
    if p.returncode:
        fail(f"FTEL_RTL_FLOW={flow} is not a git checkout: {p.stderr.strip()}", 2)
    path = os.path.join(p.stdout.strip(), "ftel_flow.lock")
    if os.environ.get(FLOW_LOCK_HELD) == path:
        yield path
        return
    wait_s = float(dot_env("FTEL_FLOW_LOCK_WAIT") or 3600) if wait_s is None else wait_s
    fh = open(path, "a+")
    t0, told = time.time(), False
    while True:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            fh.seek(0)
            holder = fh.read().strip() or "a process that wrote no name"
            if time.time() - t0 >= wait_s:
                fh.close()
                fail(f"the flow checkout is busy, held by {holder}, for {wait_s:.0f} s: run again when it is free", 2)
            if not told:
                say("lock", f"waiting for the flow checkout, held by {holder}")
                told = True
            time.sleep(min(2.0, max(0.1, wait_s / 10)))
    fh.seek(0)
    fh.truncate()
    fh.write(f"pid {os.getpid()}: {' '.join(sys.argv)[:200]}\n")
    fh.flush()
    os.environ[FLOW_LOCK_HELD] = path
    try:
        yield path
    finally:
        os.environ.pop(FLOW_LOCK_HELD, None)
        fh.seek(0)
        fh.truncate()
        fh.flush()
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()


def build_root(unit, update=False, commit=None, detach=False, flow=None, work=None, py=None):
    """The design root of a unit (the steps of the docstring), the flow checkout locked meanwhile (flow_lock)."""
    f = flow or dot_env("FTEL_RTL_FLOW")
    if not f or not os.path.isdir(os.path.expanduser(f)):
        return _build_root(unit, update, commit, detach, flow, work, py)      # stops with the message of the inputs
    with flow_lock(os.path.abspath(os.path.expanduser(f))):
        return _build_root(unit, update, commit, detach, flow, work, py)


def _build_root(unit, update=False, commit=None, detach=False, flow=None, work=None, py=None):
    flow = flow or dot_env("FTEL_RTL_FLOW")
    work = work or dot_env("FTEL_RTL_WORK")
    if not flow or not work:
        fail("set FTEL_RTL_FLOW (checkout of the flow) and FTEL_RTL_WORK (folder of the design roots)", 2)
    flow, work = os.path.abspath(os.path.expanduser(flow)), os.path.abspath(os.path.expanduser(work))
    if os.path.commonpath([work, imp.REPO]) == imp.REPO:
        fail(f"FTEL_RTL_WORK={work} is inside this repository: choose a folder outside it", 2)
    src_dir = os.path.join(imp.REPO, "verification", unit, "flow")
    py = py or dot_env("FTEL_PYTHON") or os.environ.get("PYTHON") or sys.executable
    p = run([py, "-c", "import sys, jsonschema, yaml; assert sys.version_info >= (3, 12)"])
    if p.returncode:
        fail(f"PYTHON={py} needs Python 3.12 with jsonschema and PyYAML (verification/README.md, Setup)", 2)
    records = json.load(open(imp.record_path())) if os.path.isfile(imp.record_path()) else {}
    rec = records.get(unit)
    commit = commit or (rec or {}).get("flow_commit") or DEFAULT_COMMIT
    if run(["git", "-C", flow, "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}"]).returncode:
        fail(f"commit {commit} not found in FTEL_RTL_FLOW={flow}", 2)
    unit_json = os.path.join(src_dir, "unit.json")
    u = None
    if os.path.isfile(unit_json):
        import unit as unit_mod
        u = unit_mod.load(unit_json)

    root = os.path.join(work, unit)
    if os.path.exists(root):
        if not update:
            fail(f"{root} exists: give --update to copy the sources again, or remove it first with "
                 f"git -C $FTEL_RTL_FLOW worktree remove --force {root} (and git branch -D dphy/{unit})", 2)
        say("worktree", f"{root} kept (--update)")
    else:
        os.makedirs(work, exist_ok=True)
        cmd = ["git", "-C", flow, "worktree", "add"] + (["--detach", root] if detach else [root, "-b", f"dphy/{unit}"])
        p = run(cmd + [commit])
        if p.returncode:
            fail(f"git worktree add: {p.stderr.strip()}")
        say("worktree", f"{root} {'detached' if detach else f'on dphy/{unit}'} at {commit}")
    head = run(["git", "-C", root, "rev-parse", "--short", "HEAD"]).stdout.strip()
    rules = {}
    for var, pat in (("$FTEL_RTL_RULE", "*_RTL_Design_Rule.md"), ("$FTEL_VER_RULE", "*_Verification_Rule.md")):
        hits = glob.glob(os.path.join(root, "spec_template", pat))
        if len(hits) != 1:
            fail(f"spec_template/{pat}: {len(hits)} files in the flow at {head}, expected 1", 2)
        rules[var] = os.path.relpath(hits[0], root)
    values = dict(rules, **{"$FTEL_RTL_ROOT": root})

    copied = copy_sources(src_dir, root)
    n = give_back(root, copied, values)
    say("sources", f"{len(copied)} files of verification/{unit}/flow/ copied"
        + (f"; paths of the flow given back in {n} of them" if copied else " (a new unit)"))

    if rec and rec.get("stage") == "imported":
        out, bad = restore(unit, rec, root, u)
        if bad:
            fail(f"restored files that the import would not write again identically: {bad}")
        say("restore", f"{len(out)} files from {rec['target']}/logical/ and verification/{unit}/ (rewrite of the "
            "import checked on every one)")
    elif imp.in_place(unit):
        out, bad = give_in_place(unit, root)
        if bad:
            fail(f"RTL verified in place: {bad}")
        say("in place", f"{', '.join(out)}, read-only: the RTL of the unit, its packages and cells byte for byte from "
            "the logical/ folders (RULE_DELTA RD-20)")
    else:
        wip = os.path.join(root, "src", "rtl", "filelist.f")
        listed = [os.path.basename(x) for x in open(wip).read().split()] if os.path.isfile(wip) else \
            manifest_cells(unit)
        got, _ = give_cells(root, [n for n in imp.GIVEN + imp.REUSE if n in listed])
        if got:
            say("given", f"{', '.join(got)}, read-only: the cells of the IP byte for byte from digital/logical/, the "
                "generated files from csr_gen.py")

    folder, path = flow_spec.find_block(unit) if imp.REPO == flow_spec.RX else scratch_block(unit)
    try:
        header, text, figs, _, _ = flow_spec.build(unit, folder, path)
    except flow_spec.Fail as exc:
        fail(f"flow_spec.py {unit}: {exc}")
    os.makedirs(os.path.join(root, "spec", "figures"), exist_ok=True)
    spec_name = f"{flow_spec.PREFIX}_{unit}_spec.md"
    open(os.path.join(root, "spec", spec_name), "w", encoding="utf-8").write(header + text)
    for f in figs:
        shutil.copyfile(os.path.join(folder, "figures", f), os.path.join(root, "spec", "figures", f))
    body = sha(text)
    ss_path = os.path.join(root, "schemas", "structured_spec.json")
    old = json.load(open(ss_path))["source_spec"].get("sha256_body") if os.path.isfile(ss_path) else None
    say("spec", f"spec/{spec_name} written; body sha256 {body[:16]} "
        + ("equal to the record of Phase 1" if body == old else
           f"not the record of Phase 1 ({str(old)[:16]}): Phase 1 parses it again below" if old else
           "(no record of Phase 1 yet)"))

    own = os.path.join(src_dir, "verif.mk")
    has_verif = os.path.isfile(own)
    extends = has_verif and open(own, encoding="utf-8").read().startswith(STUB)
    if extends:
        say("verif.mk", f"include of verification/flow/verif.mk and the targets of {unit} alone")
    elif u or not has_verif:
        open(os.path.join(root, "verif.mk"), "w").write(STUB)
        say("verif.mk", "include of verification/flow/verif.mk" + ("" if u else " (active once unit.json is in the root)"))
    env_sh = os.path.join(root, "work", "flow_env.sh")
    os.makedirs(os.path.dirname(env_sh), exist_ok=True)
    env_vals = {"FTEL_RTL_ROOT": root, "FTEL_RTL_RULE": rules["$FTEL_RTL_RULE"],
                "FTEL_VER_RULE": rules["$FTEL_VER_RULE"], "DPHY_RX_ROOT": imp.REPO,
                "DPHY_RX_PATH": os.path.join(imp.REPO, "digital"), "PYTHON": py}
    open(env_sh, "w").write(f"# Environment of the design root of {unit}, written by verification/flow/make_root.py\n"
                            + "".join(f"export {k}={v}\n" for k, v in env_vals.items()))
    env = dict(os.environ, **env_vals)

    before = {os.path.basename(p): open(p, encoding="utf-8").read()
              for p in glob.glob(os.path.join(root, "schemas", "*.json"))}
    for rel in BUILD_1_2 + [BUILD_3A]:
        if os.path.isfile(os.path.join(root, rel)):
            run_builder(py, root, rel, env)
    changed = []
    for name, text_ in sorted(before.items()):
        now = open(os.path.join(root, "schemas", name), encoding="utf-8").read()
        if now == text_:
            say("records", f"schemas/{name}: identical to the record of the repository")
        else:
            diff = [ln for ln in difflib.unified_diff(text_.splitlines(), now.splitlines(), lineterm="", n=0)
                    if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
            changed.append(name)
            say("records", f"schemas/{name}: rebuilt, {len(diff)} lines differ from the record of the repository")
            for ln in diff[:6]:
                print(f"    {ln[:150]}")
    print(f"PASS design root of {unit}: {root} (flow {head})")
    print(f"next:  cd {root} && source work/flow_env.sh && bash -lc 'make help'")
    return root, changed


SCRATCH_BLOCKS = {}


def scratch_block(unit):
    """The HAS folder and block file of a unit in a scratch repository (selftest, toy unit)."""
    folder = os.path.join(imp.REPO, "digital", "doc")
    return folder, os.path.join(folder, "blocks", f"{flow_spec.PREFIX}_{unit}.md")


def selftest():
    ok = True

    def expect(what, cond):
        nonlocal ok
        print(f"  {'ok  ' if cond else 'FAIL'} {what}")
        ok &= bool(cond)

    def attempt(fn, *a, **k):
        try:
            return fn(*a, **k), None
        except Stop as e:
            return None, str(e)

    keep = imp.REPO
    try:
        with tempfile.TemporaryDirectory() as t:
            flow = os.path.join(t, "flow")
            os.makedirs(os.path.join(flow, "spec_template"))
            open(os.path.join(flow, "spec_template", "X_RTL_Design_Rule.md"), "w").write("rules\n")
            open(os.path.join(flow, "spec_template", "X_Verification_Rule.md"), "w").write("rules\n")
            g = lambda *a: run(["git", "-C", flow, *a])
            g("init", "-q")
            g("add", "-A")
            g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "flow")
            fc = g("rev-parse", "--short", "HEAD").stdout.strip()

            # the lock of the flow checkout (RD-21): a second user waits, then stops; its holder does not wait
            def try_lock(wait):
                with flow_lock(flow, wait_s=wait):
                    with flow_lock(flow, wait_s=0):
                        return "held"
            code = (f"import sys, time\nsys.path.insert(0, {HERE!r})\nimport make_root as m\n"
                    f"with m.flow_lock({flow!r}, wait_s=0):\n    print('held', flush=True)\n    time.sleep(8)\n")
            holder = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
            held = holder.stdout.readline().strip() == "held"
            r, e = attempt(try_lock, 1)
            expect("planted: the flow checkout held by another process, a second user waits then stops",
                   held and e is not None and "busy" in e and f"pid {holder.pid}" in e)
            holder.wait()
            r, e = attempt(try_lock, 1)
            expect("the lock free again: taken, and taken again by the same process without waiting",
                   r == "held" and FLOW_LOCK_HELD not in os.environ)
            # scratch repository: the toy unit of flow_import (an imported unit) and the HAS of flow_spec
            repo, root0 = imp.scratch(t, gate5=True)
            imp.REPO = repo
            doc = os.path.join(repo, "digital", "doc")
            os.makedirs(os.path.join(doc, "figures"), exist_ok=True)
            open(os.path.join(doc, "spec.md"), "w").write(flow_spec.SELF_SPEC)
            open(os.path.join(doc, "doc_kit.yaml"), "w").write("ids: []\n")
            open(os.path.join(doc, "blocks", f"{flow_spec.PREFIX}_toy.md"), "w").write(
                flow_spec.SELF_BLOCK.replace("block: regs", "block: toy"))
            open(os.path.join(doc, "blocks", f"{flow_spec.PREFIX}_regs.md"), "w").write(flow_spec.SELF_BLOCK)
            work = os.path.join(t, "work")
            r, e = attempt(build_root, "regs", flow=flow, work=work, commit=fc, detach=True)
            if e and "needs Python" in e:
                print(f"  FAIL {e}")
                return False
            expect("a new unit: detached worktree, spec written, verif.mk stub", e is None and os.path.isfile(
                os.path.join(work, "regs", "spec", f"{flow_spec.PREFIX}_regs_spec.md"))
                and open(os.path.join(work, "regs", "verif.mk")).read() == STUB)
            env = open(os.path.join(work, "regs", "work", "flow_env.sh")).read()
            expect("flow_env.sh names the root, the rule files and DPHY_RX_ROOT",
                   "FTEL_RTL_RULE=spec_template/X_RTL_Design_Rule.md" in env and f"DPHY_RX_ROOT={repo}" in env)
            r, e = attempt(build_root, "regs", flow=flow, work=work, commit=fc, detach=True)
            expect("a root that exists is refused without --update", e and "exists" in e)
            r, e = attempt(build_root, "regs", flow=flow, work=os.path.join(repo, "w"), commit=fc, detach=True)
            expect("FTEL_RTL_WORK inside the repository is refused", e and "inside this repository" in e)
            # A new unit whose manifest names a cell of the IP and the generated register file
            cells = "reuse: [m_ftel_dphy_rx_sync]\ngiven: [m_ftel_dphy_rx_csr_sync, m_ftel_dphy_rx_csr]\n"
            open(os.path.join(doc, "blocks", f"{flow_spec.PREFIX}_csr8.md"), "w").write(
                flow_spec.SELF_BLOCK.replace("block: regs\n", "block: csr8\n" + cells))
            try:
                fresh = imp.generated()
            except Stop as exc:
                fresh = None
                print(f"  N/A  a new unit with the generated register file: {exc}")
            if fresh:
                r, e = attempt(build_root, "csr8", flow=flow, work=work, commit=fc, detach=True)
                ru = os.path.join(work, "csr8", "src", "reuse")
                held = sorted(os.listdir(ru)) if os.path.isdir(ru) else []
                expect("a new unit gets the cell and the generated files that its manifest names, read-only in "
                       "src/reuse/, the generated files equal to a fresh generation",
                       e is None and held == sorted(["m_ftel_dphy_rx_sync.sv"] + list(imp.GIVEN))
                       and all(not os.access(os.path.join(ru, n), os.W_OK) for n in held)
                       and all(open(os.path.join(ru, n)).read() == fresh[n] for n in imp.GIVEN)
                       and not glob.glob(os.path.join(work, "csr8", "src", "rtl", "*.sv")))
                run(["git", "-C", flow, "worktree", "remove", "--force", os.path.join(work, "csr8")])
            open(os.path.join(doc, "blocks", f"{flow_spec.PREFIX}_csr9.md"), "w").write(
                flow_spec.SELF_BLOCK.replace("block: regs\n", "block: csr9\nreuse: [m_ftel_dphy_rx_fifo]\n"))
            r, e = attempt(build_root, "csr9", flow=flow, work=work, commit=fc, detach=True)
            expect("a manifest that names a file that is no cell of the IP is refused", e and "reuse takes" in e)
            if os.path.isdir(os.path.join(work, "csr9")):
                run(["git", "-C", flow, "worktree", "remove", "--force", os.path.join(work, "csr9")])
            # A unit verified in place (RULE_DELTA RD-20): its RTL and the two packages from digital/logical/
            logical = os.path.join(repo, "digital", "logical")
            inp = os.path.join(logical, "m_ftel_dphy_rx_inp.sv")
            open(inp, "w").write("module m_ftel_dphy_rx_inp\n  import ftel_dphy_rx_pkg::*;\n"
                                 "  #(parameter int P_W = C_W) (input logic i_clk);\nendmodule\n")
            for n in imp.PACKAGES:
                open(os.path.join(logical, n), "w").write(f"package {n[:-3]};\n  localparam int C_W = 8;\nendpackage\n")
            blk = lambda u, man: open(os.path.join(doc, "blocks", f"{flow_spec.PREFIX}_{u}.md"), "w").write(
                flow_spec.SELF_BLOCK.replace("block: regs\n", f"block: {u}\n{man}"))
            pk = [n[:-3] for n in imp.PACKAGES]
            man_inp = f"rtl_in_place: [m_ftel_dphy_rx_inp]\nreuse: [{pk[1]}, m_ftel_dphy_rx_sync, {pk[0]}]\n"
            blk("inp", man_inp)
            r, e = attempt(build_root, "inp", flow=flow, work=work, commit=fc, detach=True)
            ri = os.path.join(work, "inp")
            got = lambda rel: open(os.path.join(ri, rel), "rb").read() if os.path.isfile(os.path.join(ri, rel)) else b""
            ro = lambda rel: os.path.isfile(os.path.join(ri, rel)) and not os.access(os.path.join(ri, rel), os.W_OK)
            order = [f"{imp.REUSE_DIR}/{n}" for n in imp.PACKAGES] + ["src/reuse/m_ftel_dphy_rx_sync.sv",
                                                                       "src/rtl/m_ftel_dphy_rx_inp.sv"]
            expect("in place: a new unit gets its RTL byte for byte and read-only in src/rtl/, the packages and the "
                   "cell read-only in src/reuse/, and a filelist with the packages first (config before pkg), then "
                   "the cell, then the RTL",
                   e is None and got("src/rtl/m_ftel_dphy_rx_inp.sv") == open(inp, "rb").read()
                   and all(ro(p) for p in order) and got("src/rtl/filelist.f").decode().split() == order)
            # the import of the unit in place: the records of the gates and the bench of the toy root
            for d in ("schemas", "src/tb", "src/sva", "src/verification"):
                shutil.copytree(os.path.join(root0, d), os.path.join(ri, d), dirs_exist_ok=True)
            r2, e2 = attempt(imp.do_import, "inp", ri, None) if e is None else (None, e)
            rec_i = json.load(open(imp.record_path())).get("inp", {}) if e2 is None else {}
            expect("in place: the import records the sha256 of the RTL and of the packages, writes no RTL",
                   e2 is None and sorted(rec_i.get("rtl_in_place", {})) == ["m_ftel_dphy_rx_inp"]
                   and not any("/logical/" in k for k in rec_i.get("files", {})))
            run(["git", "-C", flow, "worktree", "remove", "--force", ri])
            r, e = attempt(build_root, "inp", flow=flow, work=work, commit=fc, detach=True)
            expect("in place: an imported unit is restored from digital/logical/ with the sha256 of its record, "
                   "read-only, the same filelist",
                   e is None and got("src/rtl/m_ftel_dphy_rx_inp.sv") == open(inp, "rb").read()
                   and all(ro(p) for p in order) and got("src/rtl/filelist.f").decode().split() == order
                   and os.path.isfile(os.path.join(ri, "src", "tb", "tb_toy.sv")))
            for plant, undo, msg, what in (
                    (lambda: open(inp, "a").write("// fixed after the Gate 5\n"), None,
                     "changed since its Gate 5", "the RTL in digital/logical/ changed since the Gate 5"),
                    (lambda: open(os.path.join(logical, imp.PACKAGES[1]), "a").write("// changed\n"), None,
                     "package of the IP, changed since the import", "a package changed since the import"),
                    (lambda: blk("inp", man_inp.replace("[m_ftel_dphy_rx_inp]", "[m_ftel_dphy_rx_inp, m_x]")),
                     lambda: blk("inp", man_inp), "is not that of the import",
                     "rtl_in_place of the manifest no longer that of the import")):
                keep_l = {n: open(os.path.join(logical, n)).read() for n in os.listdir(logical)}
                run(["git", "-C", flow, "worktree", "remove", "--force", ri])
                plant()
                r, e = attempt(build_root, "inp", flow=flow, work=work, commit=fc, detach=True)
                expect(f"in place: {what} stops the restore", e and msg in e)
                for n, text_ in keep_l.items():
                    open(os.path.join(logical, n), "w").write(text_)
                if undo:
                    undo()
            run(["git", "-C", flow, "worktree", "remove", "--force", ri])
            blk("inq", f"reuse: [{pk[0]}]\n")
            r, e = attempt(build_root, "inq", flow=flow, work=work, commit=fc, detach=True)
            expect("a package named by a manifest without rtl_in_place is refused", e and "reuse takes" in e)
            blk("inr", "rtl_in_place: [m_ftel_dphy_rx_none]\n")
            r, e = attempt(build_root, "inr", flow=flow, work=work, commit=fc, detach=True)
            expect("rtl_in_place that names a file missing from digital/logical/ is refused", e and "not found" in e)
            for u_ in ("inq", "inr"):
                if os.path.isdir(os.path.join(work, u_)):
                    run(["git", "-C", flow, "worktree", "remove", "--force", os.path.join(work, u_)])
            open(os.path.join(root0, "work", "build_contract.py"), "w").write('print("built")\n')
            if fresh:                           # the toy imported with the generated register file given
                for n in imp.GIVEN:
                    open(os.path.join(root0, imp.REUSE_DIR, n), "w").write(fresh[n])
                fl0 = os.path.join(root0, "src", "rtl", "filelist.f")
                old = open(fl0).read()                  # read first: open(..., "w") empties the file
                open(fl0, "w").write("".join(f"{imp.REUSE_DIR}/{n}\n" for n in imp.GIVEN) + old)
            imp.do_import("toy", root0, None)
            r, e = attempt(build_root, "toy", flow=flow, work=work, commit=fc, detach=True)
            rt = os.path.join(work, "toy")
            restored = open(os.path.join(rt, "src", "rtl", "m_ftel_dphy_rx_toy.sv")).read() if e is None else ""
            expect("an imported unit is restored: the RTL of the root again, the copyright removed",
                   e is None and restored == imp.rewrite(open(os.path.join(root0, "src", "rtl",
                                                               "m_ftel_dphy_rx_toy.sv")).read(), False))
            cell = os.path.join(rt, "src", "reuse", "m_ftel_dphy_rx_sync.sv")
            fl = open(os.path.join(rt, "src", "rtl", "filelist.f")).read().split() if e is None else []
            first = [f"{imp.REUSE_DIR}/{n}" for n in (list(imp.GIVEN) if fresh else [])] + ["src/reuse/m_ftel_dphy_rx_sync.sv"]
            expect("the cell of the IP is given read-only into src/reuse/ and listed first",
                   os.path.isfile(cell) and not os.access(cell, os.W_OK) and fl[:len(first)] == first)
            if fresh:
                ru = os.path.join(rt, imp.REUSE_DIR)
                expect("the generated files of an imported unit come back read-only into src/reuse/ from "
                       "digital/logical/, listed before the cells",
                       all(os.path.isfile(os.path.join(ru, n)) and not os.access(os.path.join(ru, n), os.W_OK)
                           and open(os.path.join(ru, n)).read() == fresh[n] for n in imp.GIVEN))
            run(["git", "-C", flow, "worktree", "remove", "--force", rt])
            p = os.path.join(repo, "digital", "logical", "m_ftel_dphy_rx_toy.sv")
            keep_rtl = open(p).read()
            open(p, "a").write("// edited in the repository\n")
            r, e = attempt(build_root, "toy", flow=flow, work=work, commit=fc, detach=True)
            expect("an imported RTL file edited in the repository stops the restore", e and "identically" in e)
            open(p, "w").write(keep_rtl)
            run(["git", "-C", flow, "worktree", "remove", "--force", rt])
            c = os.path.join(repo, "digital", "logical", "m_ftel_dphy_rx_sync.sv")
            keep_cell = open(c).read()
            open(c, "a").write("// changed cell\n")
            r, e = attempt(build_root, "toy", flow=flow, work=work, commit=fc, detach=True)
            expect("a cell of the IP changed since the import stops the restore", e and "cell of the IP" in e)
            if fresh:
                open(c, "w").write(keep_cell)
                run(["git", "-C", flow, "worktree", "remove", "--force", rt])
                gp = os.path.join(repo, "digital", "logical", imp.GIVEN[1])
                os.chmod(gp, 0o644)
                open(gp, "a").write("// edited in the repository\n")
                r, e = attempt(build_root, "toy", flow=flow, work=work, commit=fc, detach=True)
                expect("a generated file changed in digital/logical/ since the import stops the restore",
                       e and "generated file, changed since the import" in e)
            for w in glob.glob(os.path.join(work, "*")):
                run(["git", "-C", flow, "worktree", "remove", "--force", w])
            left = run(["git", "-C", flow, "worktree", "list"]).stdout.strip().splitlines()
            branches = run(["git", "-C", flow, "branch", "--list", "dphy/*"]).stdout.strip()
            expect("the scratch flow keeps no worktree and no branch of the selftest", len(left) == 1 and not branches)
    finally:
        imp.REPO = keep
    print(f"SELFTEST: {'PASS' if ok else 'FAIL'}")
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("unit")
    ap.add_argument("--update", action="store_true", help="the design root exists: copy and build again")
    ap.add_argument("--commit", help="commit of the flow (default: the record of the unit, else b786e33)")
    ap.add_argument("--detach", action="store_true", help="a worktree without branch (selftest, toy unit)")
    ap.add_argument("--repo", help="another copy of 22fdx/rx (toy unit)")
    a = ap.parse_args()
    if a.unit == "selftest":
        sys.exit(0 if selftest() else 1)
    if a.repo:
        imp.REPO = os.path.abspath(a.repo)
    try:
        build_root(a.unit, a.update, a.commit, a.detach)
    except Stop as e:
        print(f"FAIL {e}")
        sys.exit(e.code)


if __name__ == "__main__":
    main()
