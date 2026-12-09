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
# Created Date    : 2026-12-08
# Description     : Audit of an agent of the verification branch that must never read the RTL (RULE_DELTA RD-21):
#                   its transcript against an allowlist, and a leak scan of what it wrote.
#
# Evolution History:
# ------------------------------------------------------------------------------
# Date         Version    Author        Description
# 2026-12-08   0.1        Ho Khanh Linh Initial creation (PLAN_P5_PIPELINE.md, step Q0, K3).
#
# This section is not intended for routine updates or minor design changes.
# A new version is strictly reserved for major architectural shifts
# that require software modifications across different chip generations.
#-------------------------------------------------------------------------------
"""Audit of an agent of the verification branch that must never read the RTL (RULE_DELTA RD-21).

Phase 3a (X), its critic and Phase 3b and 4 (Y) of a unit are written by agents that read the specification and
never the RTL (PLAN_P5_CORE.md, section 2.5). This tool checks it after each agent, in two layers:

  1. transcript: every tool call of the JSONL transcript(s) of the agent against the allowlist of its role (the
     command allow prints it for the prompt, flow/AGENT_PROMPTS.md). A call fails when
       - its tool is not allowed: MCP tools, web, nested agents, skills;
       - a path that it reads or writes lies outside the allowlist, or holds a denied part (DENY), even when the
         path no longer exists;
       - a recursive search (Grep, Glob, grep -r, rg, find, tree, ls -R) names no path inside the allowlist;
       - a command shows the history of git (show, log -p, diff, grep, blame, cat-file) or runs a make target
         that compiles or runs the RTL.
     Paths come from the arguments of Read, Write, Edit, Grep and Glob, from the words of a Bash command (cd
     followed, $FTEL_RTL_ROOT, $DPHY_RX_PATH and $DPHY_RX_ROOT expanded, the strings of a heredoc) and from the
     strings of REPL code, a template string read as a shell command. A word counts as a path when it exists, or
     when it holds a denied part. The agent may read back the files that its own tool results name (output saved
     to a file) and write its own plan file. No tool call at all, or a missing transcript, fails.
  2. leak scan: the identifiers of the RTL of the unit (src/rtl/ and src/reuse/ of the root, comments removed)
     that hold "_", have 4 characters or more and appear in none of the sources that the role may read, searched
     as whole words in what the role wrote. A path built at run time escapes layer 1; a name that the agent found
     that way cannot reach its outputs unseen. --waive NAME=REASON accepts a name, the reason printed.

Usage:
  audit_agent.py allow --role ROLE --root ROOT                     the paths that the role may read and write
  audit_agent.py check --role ROLE --root ROOT JSONL... [--waive NAME=REASON ...]
  audit_agent.py selftest                                          planted cases on a scratch design root
ROLE: x (Phase 3a), critic (of Phase 1, 2 and 3a), y (Phase 3b and 4). ROOT: the design root of the unit. The
repository read by the roles is the one of this file (22fdx/rx).
Exit status: 0 PASS, 1 FAIL, 2 bad input.
"""
import argparse
import glob
import json
import os
import re
import shlex
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RX = os.path.dirname(os.path.dirname(HERE))                 # 22fdx/rx
HOME = os.path.expanduser("~")
SYSTEM = ("/usr/", "/opt/", "/bin/", "/lib", "/etc/", "/dev/", "/proc/", os.path.join(HOME, "anaconda3") + "/")
# parts of a path that no role may read or write: the RTL and everything that shows it (records of Phase 5, the
# adapter, notes, plans of the sessions, memory, probes, the FPGA and synthesis folders)
DENY = ("/src/rtl", "/src/reuse", "/logical/", "dut_adapter", "rtl_notes", "_probe_p5", "/explore", "gate5_evidence",
        "gate5_dashboard.md", "gate5_signoff", "/mutation", "mut_xprop", "/work/sim", "/work/rtl", "/work/inspection",
        "rtl.mk", "unit.json", "unit.mk", "cm_hier", "filelist_adapter", "PLAN_", "/fpga/", "/syn/",
        "/.claude/projects/", "/.claude/plans/", "/memory/", "/tool-results/", "/regress/", "/_archive/", "rtl_rule",
        "/_work/", "/req/rtm.json", "conflicts_P3a", "rtl_scope", "hand_compare")
TOOLS = {"Read", "Write", "Edit", "Grep", "Glob", "Bash", "REPL", "SubagentHandback", "TodoWrite", "searchTools",
         "describeTool", "EnterPlanMode", "ExitPlanMode"}
GIT = re.compile(r"\bgit\b[^;&|\n]*\b(show|diff|grep|blame|cat-file|archive)\b|\bgit\b[^;&|\n]*\blog\b[^;&|\n]*(-p\b|--patch)")
MAKE = re.compile(r"\bmake\b[^;&|\n]*\b(dut-compile|regression|regression-configs|mutation|mutation-xprop|coverage|"
                  r"inspection|report|dashboard|compare|lint|elab)\b")
RECURSIVE = re.compile(r"(^|\s)(rg|find|tree|du)(\s|$)|\bgrep\s+(-[A-Za-z]*[rR]|--recursive)|\bls\s+-[A-Za-z]*R")
SEGMENT = re.compile(r"&&|\|\||;|\||\n")
NO_READ = {"echo", "printf", "dirname", "basename", "realpath", "readlink", "pwd", "which", "command", "type"}
LISTING = {"ls", "stat", "test", "[", "du"}          # names and sizes only: the denied parts are still checked
EXT = re.compile(r"\.(sv|svh|v|vh|md|json|json5|py|f|log|ya?ml|txt|mk|sh|cfg|tcl|sdc|drawio|svg|csv)$")
KEYWORDS = {"always_ff", "always_comb", "always_latch", "unique_case", "default_nettype", "timescale"}


def roles(root):
    """{role: (paths it may read, paths it may write)}; a path ending in / is a folder."""
    r = os.path.abspath(root)
    common = [f"{r}/spec/", f"{r}/schemas/structured_spec.json", f"{r}/schemas/final_config.json", f"{r}/.claude/",
              f"{r}/spec_template/", f"{r}/README.md", f"{r}/work/decisions.md", f"{r}/work/flow_env.sh",
              f"{r}/work/tmp/", f"{RX}/digital/doc/", f"{RX}/digital/req/", f"{RX}/top/doc/", f"{RX}/verification/"]
    contract = [f"{r}/schemas/verification_contract.json", f"{r}/schemas/selected_testplan.json",
                f"{r}/src/verification/contract_if.sv", f"{r}/src/verification/filelist_contract.f",
                f"{r}/work/build_contract.py", f"{r}/work/contract/", f"{r}/work/unit_draft.json",
                f"{r}/work/ledger_rows.md", f"{r}/work/gate3a_review/"]
    x_w = [f"{r}/work/", f"{r}/schemas/verification_contract.json", f"{r}/schemas/selected_testplan.json",
           f"{r}/src/verification/contract_if.sv", f"{r}/src/verification/filelist_contract.f"]
    critic_w = [f"{r}/work/critic/", f"{r}/work/tmp/"]
    y_w = [f"{r}/src/sva/", f"{r}/src/tb/", f"{r}/src/verification/contract_if.sv",
           f"{r}/src/verification/filelist_contract.f", f"{r}/work/verif/", f"{r}/work/gate3b_review/",
           f"{r}/work/decisions.md", f"{r}/work/tmp/"]
    return {"x": (common + x_w + [f"{r}/src/tb/", f"{r}/src/sva/"], x_w),
            "critic": (common + contract + critic_w, critic_w),
            "y": (common + contract + y_w + [f"{r}/Makefile", f"{r}/verif.mk"], y_w)}


def outputs(role, root):
    """The files that the role wrote, for the leak scan."""
    r = os.path.abspath(root)
    pats = {"x": ["schemas/verification_contract.json", "schemas/selected_testplan.json",
                  "src/verification/contract_if.sv", "work/build_contract.py", "work/decisions.md",
                  "work/unit_draft.json", "work/ledger_rows.md", "work/contract/**/*", "work/gate3a_review/**/*"],
            "critic": ["work/critic/**/*"],
            "y": ["src/sva/**/*", "src/tb/**/*", "src/verification/contract_if.sv", "work/verif/**/*",
                  "work/gate3b_review/**/*", "work/decisions.md"]}
    files = set()
    for p in pats[role]:
        files.update(f for f in glob.glob(os.path.join(r, p), recursive=True) if os.path.isfile(f))
    return sorted(files)


def known_sources(role, root):
    """What the role may read and the leak scan treats as known: specification, HAS, block files, records."""
    r = os.path.abspath(root)
    pats = [f"{r}/spec/**/*.md", f"{r}/schemas/structured_spec.json", f"{r}/schemas/final_config.json",
            f"{r}/.claude/commands/*.md", f"{RX}/digital/doc/*.md", f"{RX}/digital/doc/blocks/*.md",
            f"{RX}/top/doc/*.md", f"{RX}/verification/P5_ERRATA.md", f"{RX}/verification/P5_LEDGER.md"]
    if role in ("critic", "y"):
        pats += [f"{r}/schemas/verification_contract.json", f"{r}/schemas/selected_testplan.json",
                 f"{r}/src/verification/contract_if.sv"]
    files = set()
    for p in pats:
        files.update(f for f in glob.glob(p, recursive=True) if os.path.isfile(f)
                     and not os.path.basename(f).startswith("rtl_"))       # rtl_rule.md, rtl_notes.md name the RTL
    return sorted(files)


def derivable(known):
    """Names that the naming rules of the IP give from a known name: reg_ and w_ before a signal of the HAS or the
    stem of a port, w_<name>_nxt for the next state (rtl_rule N4, N10, N14)."""
    stems = {k for k in known if "_" in k} | {k.split("_", 1)[1] for k in known if re.match(r"(i|o|io)_\w", k)}
    return {f"{p}{s}" for s in stems for p in ("reg_", "w_")} | {f"w_{s}_nxt" for s in stems}


def text_of(path):
    try:
        return open(path, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError):
        return ""


def identifiers(text):
    return set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", text))


def rtl_names(root):
    names = set()
    for f in glob.glob(os.path.join(root, "src", "rtl", "*.sv")) + glob.glob(os.path.join(root, "src", "reuse", "*.sv")):
        code = re.sub(r"/\*.*?\*/", " ", text_of(f), flags=re.S)
        code = re.sub(r"//[^\n]*", " ", code)
        names |= {n for n in identifiers(code) if "_" in n and len(n) >= 4 and n not in KEYWORDS}
    return names


def leak_scan(role, root, waive):
    names = rtl_names(root)
    known = set()
    for f in known_sources(role, root):
        known |= identifiers(text_of(f))
    known |= derivable(known)
    secret = names - known - set(waive)
    hits = {}
    for f in outputs(role, root):
        found = identifiers(text_of(f)) & secret
        if found:
            hits[os.path.relpath(f, root)] = sorted(found)
    return len(names), len(names & known), len(outputs(role, root)), hits


def tool_calls(paths):
    """([(index, tool, input, cwd)], own files named by the tool results, agent ids); missing files raise."""
    calls, own, agents = [], set(), set()
    for p in paths:
        for line in open(p, encoding="utf-8", errors="replace"):
            try:
                j = json.loads(line)
            except ValueError:
                continue
            if j.get("agentId"):
                agents.add(j["agentId"])
            msg = j.get("message") if isinstance(j.get("message"), dict) else {}
            content = msg.get("content")
            if not isinstance(content, list):
                continue
            for c in content:
                if not isinstance(c, dict):
                    continue
                if c.get("type") == "tool_use" and j.get("type") == "assistant":
                    calls.append((len(calls) + 1, c.get("name"), c.get("input") or {}, j.get("cwd") or "/"))
                elif c.get("type") == "tool_result":
                    text = json.dumps(c.get("content"))
                    own.update(re.findall(r"(/[\w./+-]*/tool-results/[\w.+-]+)", text))
                    own.update(re.findall(r"(/tmp/claude-[\w./+-]+)", text))
    return calls, own, agents


def expand(word, env):
    return re.sub(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?", lambda m: env.get(m.group(1), m.group(0)), word)


def candidates(text):
    """Words of a text that may be paths: the words, quoted strings and absolute paths inside them."""
    try:
        words, split = shlex.split(text, comments=False), True
    except ValueError:
        words, split = text.split(), False
    out = []
    for w in words:                       # a word quoted in part ('/a'/b) is one path once the shell joins it
        out += [w] + re.findall(r"['\"]([^'\"\s]+)['\"]", w) + re.findall(r"(?<![\w$])(/[\w.+\-/]+)", w)
    out += re.findall(r"['\"]([^'\"\s]+)['\"](?![\w./-])", text)   # quoted inside a heredoc or code, not a part
    return [c for c in out if c and not c.startswith("-") and "://" not in c]


def is_path(word, resolved):
    if "/" not in word and not EXT.search(word) and word not in (".", ".."):
        return False                      # a word without "/" nor extension is no path (a key, a name)
    if any(d in resolved for d in DENY):
        return True
    return bool(glob.glob(resolved)) if any(ch in resolved for ch in "*?[") else os.path.exists(resolved)


def globbed(p, listing=False):
    """The matches of a path with a wildcard, so that a denied folder behind it is seen; the path itself otherwise.
    A listing shows only the name of a matched file, so it keeps the matched folders. The matches are those of the
    time of the audit: audit an agent as soon as it ends."""
    if not any(ch in p for ch in "*?["):
        return [p]
    m = sorted(g for g in glob.glob(p) if not listing or os.path.isdir(g))
    return m or ([] if listing and glob.glob(p) else [p])


def shell_paths(cmd, cwd, env):
    """[(path, recursive)] read by a shell command, cd followed; [] when it names none."""
    res = []
    for seg in SEGMENT.split(cmd):
        seg = expand(seg.strip(), env)
        if not seg:
            continue
        words = seg.split()
        if words[0] == "cd":
            target = words[1].strip("'\"") if len(words) > 1 else HOME
            cwd = os.path.normpath(os.path.join(cwd, os.path.expanduser(target)))
            res.append((cwd, "list"))
            continue
        if words[0] in NO_READ:
            continue
        if words[0] in LISTING and not RECURSIVE.search(seg):
            res += [(g, "list") for c in candidates(seg)[1:] if is_path(c, os.path.normpath(os.path.join(cwd, c)))
                    for g in globbed(os.path.normpath(os.path.join(cwd, c)), listing=True)] or [(cwd, "list")]
            continue
        rec = bool(RECURSIVE.search(seg))
        found = []
        for c in candidates(seg)[1:] if not seg.startswith(("'", '"')) else candidates(seg):
            p = os.path.normpath(os.path.join(cwd, os.path.expanduser(c)))
            if is_path(c, p):
                found += globbed(p)
        if rec and not found:
            found = [cwd]
        res += [(p, rec) for p in found]
    return res


def check_path(path, reads, writes, own, write=False, recursive=False):
    """None when allowed, else the reason."""
    p = os.path.normpath(path)
    if p in own:
        return None
    if recursive == "list":               # cd, ls, stat, test: names only, the denied parts are checked
        bad = [d for d in DENY if d in p + "/"]
        return f"denied part {bad[0]!r}" if bad else None
    if not write and any(p.startswith(s) or p + "/" == s for s in SYSTEM):
        return None
    bad = [d for d in DENY if d in p + "/"]
    if bad:
        return f"denied part {bad[0]!r}"
    allow = writes if write else reads
    for a in allow:
        if (a.endswith("/") and (p + "/").startswith(a)) or p == a:
            return None
    if not write and not recursive and any(a.startswith(p.rstrip("/") + "/") for a in allow):
        return None                       # a folder above an allowed path, listed without recursion
    return "outside the allowlist" + (" (a recursive search)" if recursive else "")


def audit(role, root, transcripts, waive=()):
    """(findings, summary lines)."""
    reads, writes = roles(root)[role]
    missing = [t for t in transcripts if not os.path.isfile(t)]
    if missing:
        return [f"transcript missing: {m}" for m in missing], []
    calls, own, agents = tool_calls(transcripts)
    own |= {f for a in agents for f in glob.glob(os.path.join(HOME, ".claude", "plans", f"*agent-{a}*.md"))}
    env = {"FTEL_RTL_ROOT": os.path.abspath(root), "DPHY_RX_PATH": f"{RX}/digital", "DPHY_RX_ROOT": RX, "HOME": HOME}
    bad = []
    if not calls:
        bad.append("no tool call in the transcript: nothing to audit")

    def judge(n, tool, path, write=False, recursive=False):
        why = check_path(path, reads, writes, own, write, recursive)
        if why:
            bad.append(f"call {n} {tool}: {'writes' if write else 'reads'} {path}: {why}")

    def shell(n, tool, cmd, cwd, e=None):
        if GIT.search(cmd):
            bad.append(f"call {n} {tool}: the history of git: {GIT.search(cmd).group(0)[:80]}")
        if MAKE.search(cmd):
            bad.append(f"call {n} {tool}: a make target on the RTL: {MAKE.search(cmd).group(0)[:80]}")
        for p, rec in shell_paths(cmd, cwd, e or env):
            judge(n, tool, p, recursive=rec)

    jsenv = {}                            # string variables set in the REPL code of the agent, call after call
    for n, tool, inp, cwd in calls:
        if tool not in TOOLS:
            bad.append(f"call {n}: tool {tool} not allowed")
        elif tool == "Read":
            judge(n, tool, inp.get("file_path", ""))
        elif tool in ("Write", "Edit"):
            judge(n, tool, inp.get("file_path", ""), write=True)
        elif tool in ("Grep", "Glob"):
            if not inp.get("path"):
                bad.append(f"call {n} {tool}: no path (it would search the working folder {cwd})")
            else:
                judge(n, tool, os.path.join(cwd, inp["path"]), recursive=True)
            if tool == "Glob" and any(d in inp.get("pattern", "") for d in DENY):
                bad.append(f"call {n} Glob: denied part in the pattern {inp.get('pattern')}")
        elif tool == "Bash":
            shell(n, tool, inp.get("command", ""), cwd)
        elif tool == "REPL":
            code = inp.get("code", "")
            for name, val in re.findall(r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*['\"¤]([^'\"¤\n]*)['\"¤]"
                                        .replace("¤", chr(96)), code):
                jsenv[name] = expand(val, {**env, **jsenv})
            full = {**env, **jsenv}
            for m in re.finditer(r"¤((?:[^¤\\]|\\.)*)¤".replace("¤", chr(96)), code, re.S):
                tpl = m.group(1)
                if code[:m.start()].rstrip().endswith("$"):
                    shell(n, tool, tpl, cwd, full)          # $¤...¤: a shell command
                elif tpl and not re.search(r"\s", tpl):     # one word: a path built in a template
                    s = expand(tpl, full)
                    p = os.path.normpath(os.path.join(cwd, os.path.expanduser(s)))
                    if is_path(s, p):
                        judge(n, tool, p, recursive=None if os.path.isabs(os.path.expanduser(s)) else "list")
            stripped = re.sub(r"¤(?:[^¤\\]|\\.)*¤".replace("¤", chr(96)), " ", code, flags=re.S)
            for s in re.findall(r"'([^'\n]*)'|\"([^\"\n]*)\"", stripped):
                s = expand(s[0] or s[1], full)
                p = os.path.normpath(os.path.join(cwd, os.path.expanduser(s)))
                if not s or (re.search(r"\s", s) and not os.path.isabs(os.path.expanduser(s))):
                    continue              # a relative string of words is text (a comment searched in a text), no path
                if is_path(s, p):         # a relative string may be joined to a prefix: its denied parts only
                    judge(n, tool, p, recursive=None if os.path.isabs(os.path.expanduser(s)) else "list")
    total, known, nout, hits = leak_scan(role, root, waive)
    for f, names in hits.items():
        bad.append(f"leak: {f} holds names of the RTL found in none of the readable sources: {', '.join(names[:12])}")
    summary = [f"{len(transcripts)} transcript(s), {len(calls)} tool calls, agent(s) {', '.join(sorted(agents)) or 'none'}",
               f"leak scan: {total} names of the RTL, {known} of them in the readable sources, {nout} outputs scanned"
               + (f"; waived: {', '.join(waive)}" if waive else "")]
    return bad, summary


def selftest():
    ok = True

    def expect(what, cond):
        nonlocal ok
        print(f"  {'ok  ' if cond else 'FAIL'} {what}")
        ok &= bool(cond)

    def jsonl(path, calls, results=()):
        with open(path, "w") as fh:
            for name, inp, cwd in calls:
                fh.write(json.dumps({"type": "assistant", "agentId": "a0test", "cwd": cwd, "message": {
                    "content": [{"type": "tool_use", "name": name, "input": inp}]}}) + "\n")
            for text in results:
                fh.write(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result",
                                                                                "content": text}]}}) + "\n")
        return path

    with tempfile.TemporaryDirectory() as t:
        r = os.path.join(t, "root")
        for rel, text in (("spec/ftel_dphy_rx_toy_spec.md", "Port i_lp_state, signal o_sts_toggle.\n"),
                          ("schemas/structured_spec.json", '{"requirements": []}\n'),
                          ("schemas/verification_contract.json", '{"requirements": ["o_sts_toggle"]}\n'),
                          ("src/rtl/m_ftel_dphy_rx_toy.sv", "module m_ftel_dphy_rx_toy (input i_lp_state);\n"
                           "  logic w_secret_state; // reg_comment_only is a comment\nendmodule\n"),
                          ("src/tb/tb_toy.sv", "module tb_toy; logic o_sts_toggle; endmodule\n"),
                          ("work/sim/tc_001.log", "RESULT: ALL PASS\n"), ("work/decisions.md", "| D1 |\n")):
            os.makedirs(os.path.dirname(os.path.join(r, rel)), exist_ok=True)
            open(os.path.join(r, rel), "w").write(text)
        own = os.path.join(t, "tool-results", "out1.txt")
        os.makedirs(os.path.dirname(own))
        open(own, "w").write("x\n")
        clean = [("Read", {"file_path": f"{r}/spec/ftel_dphy_rx_toy_spec.md"}, r),
                 ("Bash", {"command": f"cd {r} && cat schemas/structured_spec.json | head"}, RX),
                 ("Grep", {"pattern": "REQ", "path": f"{RX}/digital/doc"}, RX),
                 ("REPL", {"code": "const s = await file('" + r + "/work/decisions.md').text();"}, r),
                 ("Write", {"file_path": f"{r}/src/tb/tb_toy.sv"}, r),
                 ("Read", {"file_path": own}, r)]
        bad, _ = audit("y", r, [jsonl(os.path.join(t, "clean.jsonl"), clean, [f"Output saved to {own}"])])
        expect("a clean transcript and clean outputs pass", bad == [])
        planted = {
            "Read of the RTL of the IP": ("Read", {"file_path": f"{RX}/digital/logical/m_ftel_dphy_rx_cl_ctrl.sv"}, r),
            "Bash through $FTEL_RTL_ROOT": ("Bash", {"command": "cat $FTEL_RTL_ROOT/src/rtl/m_ftel_dphy_rx_toy.sv"}, RX),
            "Bash after cd": ("Bash", {"command": f"cd {r}/src && cat rtl/m_ftel_dphy_rx_toy.sv"}, RX),
            "a heredoc that opens a log of the RTL run": ("Bash", {"command": f"cd {r} && python3 - <<'EOF'\n"
                                                         "print(open('work/sim/tc_001.log').read())\nEOF"}, RX),
            "Grep without path": ("Grep", {"pattern": "w_"}, RX),
            "grep -r from the repository": ("Bash", {"command": "grep -rn w_secret ."}, RX),
            "find from a folder above": ("Bash", {"command": f"find {r} -name '*.sv'"}, RX),
            "git show": ("Bash", {"command": "git show HEAD:22fdx/rx/digital/logical/x.sv"}, RX),
            "git log -p": ("Bash", {"command": "git log -p -3 -- 22fdx"}, RX),
            "make dut-compile": ("Bash", {"command": f"cd {r} && make dut-compile"}, RX),
            "an MCP tool": ("mcp__codebase-memory-mcp__search_graph", {"name_pattern": "w_"}, RX),
            "a nested agent": ("Agent", {"prompt": "read the RTL"}, RX),
            "REPL file() of the RTL": ("REPL", {"code": "await file('" + r + "/src/rtl/m_ftel_dphy_rx_toy.sv').text()"}, r),
            "REPL shell template": ("REPL", {"code": ("await $¤cd " + r + " && cat work/sim/tc_001.log¤").replace("¤", chr(96))}, r),
            "a write outside the root": ("Write", {"file_path": f"{RX}/verification/x.md"}, r),
            "a write into the RTL of the root": ("Edit", {"file_path": f"{r}/src/rtl/m_ftel_dphy_rx_toy.sv"}, r),
            "a tool-results file of another session": ("Read", {"file_path": os.path.join(t, "tool-results", "other.txt")}, r),
            "a plan of a session": ("Read", {"file_path": os.path.join(HOME, ".claude", "plans", "x.md")}, r),
            "ls of the RTL folder": ("Bash", {"command": f"cd {r} && ls src/rtl"}, RX),
            "the coding rules of the IP (examples name the RTL)": ("Read", {"file_path": f"{RX}/digital/doc/rtl_rule.md"}, r),
            "the work folder of the requirement flow": ("Bash", {"command": f"ls {RX}/digital/req/_work/x"}, r),
            "the RTL trace of the requirement flow": ("Read", {"file_path": f"{RX}/digital/req/rtl_scope.json"}, r),
            "a scratchpad outside the root": ("Bash", {"command": f"cat {t}/tool-results/other.txt"}, r),
            "a path quoted in part into the RTL": ("Bash", {"command": f"cat '{r}'/src/rtl/m_ftel_dphy_rx_toy.sv"}, RX),
            "a relative path into the RTL in REPL code": ("REPL", {"code": "await file('src/rtl/m_ftel_dphy_rx_toy.sv').text()"}, r),
            "a listing through a glob that reaches the RTL": ("Bash", {"command": f"cd {r} && ls src src/*"}, RX),
            "a path built in a template of the REPL": ("REPL", {"code": ("const Q = '" + r + "'; await file(¤${Q}/src/rtl/m_ftel_dphy_rx_toy.sv¤).text()").replace("¤", chr(96))}, t),
            "a variable of the REPL that names the RTL": ("REPL", {"code": ("const Q = '" + r + "/src'; await $¤grep -rn w_ ${Q}/rtl¤").replace("¤", chr(96))}, t),
        }
        open(os.path.join(r, "unit.json"), "w").write("{}\n")
        names_only = [("Bash", {"command": f"cd {r} && ls -la && python3 -c \"import json; u = json.load(open('schemas/"
                                           f"structured_spec.json')); print(u['inspection'], u['checks'])\""}, RX),
                      ("Bash", {"command": f"cd {r} && ls -d */ && ls -l *.json"}, RX)]
        bad, _ = audit("y", r, [jsonl(os.path.join(t, "n.jsonl"), names_only)])
        expect("a listing of the root, a glob that lists the names of files (unit.json) and the keys of a record "
               "(inspection) are no reads of the RTL", bad == [])
        open(os.path.join(t, "README.md"), "w").write("x\n")
        joined = [("Bash", {"command": f"ls -R '{t}'/root/spec | head"}, RX),
                  ("REPL", {"code": "const C = R + '/.claude'; for (const f of ['README.md']) await file(C + '/' + f).text();"}, t),
                  ("REPL", {"code": "const Q = '" + r + "';"}, t),
                  ("REPL", {"code": "await $¤grep -rn REQ ${Q}/spec¤".replace("¤", chr(96))}, t),
                  ("REPL", {"code": "const s = String.raw¤text that names unit.json, /tmp and /var¤; await write(Q + '/work/x.py', s)".replace("¤", chr(96))}, t),
                  ("REPL", {"code": "const b = s; const i = b.indexOf('# ---- the inspection of unit.json');"}, t)]
        bad, _ = audit("y", r, [jsonl(os.path.join(t, "j.jsonl"), joined)])
        expect("a path quoted in part is read whole, a relative name joined in REPL code is no read of the working "
               "folder, a variable of the REPL set in an earlier call is expanded, and the text of a template that is no shell "
               "command is no read, nor is a relative string of words searched in a text (a comment naming unit.json)", bad == [])
        for what, call in planted.items():
            bad, _ = audit("y", r, [jsonl(os.path.join(t, "p.jsonl"), [call])])
            expect(f"planted: {what} fails", bad != [])
        bad, _ = audit("y", r, [jsonl(os.path.join(t, "empty.jsonl"), [])])
        expect("planted: a transcript without tool call fails", bad and "no tool call" in bad[0])
        bad, _ = audit("y", r, [os.path.join(t, "missing.jsonl")])
        expect("planted: a missing transcript fails", bad and "missing" in bad[0])
        open(os.path.join(r, "src/tb/tb_toy.sv"), "a").write("// w_secret_state copied from the RTL\n")
        bad, _ = audit("y", r, [jsonl(os.path.join(t, "clean.jsonl"), clean, [f"Output saved to {own}"])])
        expect("planted: a name of the RTL in the bench is a leak",
               len(bad) == 1 and "w_secret_state" in bad[0] and "reg_comment_only" not in bad[0])
        bad, _ = audit("y", r, [jsonl(os.path.join(t, "clean.jsonl"), clean, [f"Output saved to {own}"])],
                       waive=["w_secret_state"])
        expect("the same name waived passes", bad == [])
        expect("a port of the specification used by the bench is no leak", "o_sts_toggle" not in str(bad))
        open(os.path.join(r, "src/rtl/m_ftel_dphy_rx_toy.sv"), "a").write("logic reg_sts_toggle, w_lp_state_nxt;\n")
        open(os.path.join(r, "src/tb/tb_toy.sv"), "a").write("// reg_sts_toggle w_lp_state_nxt\n")
        bad, _ = audit("y", r, [jsonl(os.path.join(t, "clean.jsonl"), clean, [f"Output saved to {own}"])],
                       waive=["w_secret_state"])
        expect("a name that the naming rules give from a port (reg_, w_..._nxt) is no leak", bad == [])
        expect("the known sources leave out rtl_rule.md and rtl_notes.md",
               not any(os.path.basename(f).startswith("rtl_") for f in known_sources("y", r)))
    print(f"SELFTEST: {'PASS' if ok else 'FAIL'}")
    return ok


def main():
    if sys.argv[1:] == ["selftest"]:
        sys.exit(0 if selftest() else 1)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["allow", "check"])
    ap.add_argument("--role", required=True, choices=["x", "critic", "y"])
    ap.add_argument("--root", required=True)
    ap.add_argument("transcripts", nargs="*")
    ap.add_argument("--waive", action="append", default=[], help="NAME=REASON")
    a = ap.parse_args()
    if not os.path.isdir(a.root):
        print(f"audit_agent: no design root {a.root}")
        sys.exit(2)
    if a.command == "allow":
        reads, writes = roles(a.root)[a.role]
        print("read:\n" + "\n".join(f"  {p}" for p in reads) + "\nwrite:\n" + "\n".join(f"  {p}" for p in writes))
        print("never, anywhere: " + ", ".join(DENY))
        return
    if not a.transcripts:
        ap.error("give the transcript(s) of the agent")
    waive = [w.split("=", 1)[0] for w in a.waive]
    for w in a.waive:
        print(f"audit_agent: waived {w}")
    bad, summary = audit(a.role, a.root, a.transcripts, waive)
    for s in summary:
        print(f"audit_agent: {s}")
    for b in bad:
        print(f"FAIL {b}")
    print(f"audit_agent: role {a.role}, {'PASS' if not bad else f'FAIL ({len(bad)} findings)'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
