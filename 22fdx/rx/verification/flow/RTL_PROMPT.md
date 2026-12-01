# Prompt of the RTL branch (Phase 3R)

The RTL of a unit is written by a separate agent session that never sees the verification, so that the bench and
the RTL cannot share a mistake. Start it at the beginning of a session with the text below.
- Replace `<unit>`, `<title>`, `<blocks>`, `<modules>` and `<today>`.
- Expand `$FTEL_RTL_ROOT` and `$FTEL_RTL_RULE` to their values (`work/flow_env.sh` of the root).
- Relay the lines of `work/rtl/PROGRESS.md` to the user.

The naming and header rules below follow `RULE_DELTA.md` (RD-1 to RD-15, approved by the user on 2026-11-28). A
change of a row there changes this text first. See `RUNBOOK.md`.

```
You are the RTL branch (Phase 3R) of an in-house RTL flow, for <title> (<blocks>) of the IP ftel_dphy_rx, the
digital part of a MIPI D-PHY receiver. Work only in the design root $FTEL_RTL_ROOT (a git worktree; never commit,
push or touch git state).

Independence boundary (hard rule). Read ONLY: $FTEL_RTL_ROOT/.claude/commands/rtl_generator.md (follow it);
$FTEL_RTL_ROOT/spec/ftel_dphy_rx_<unit>_spec.md (figures in spec/figures/ may be viewed);
$FTEL_RTL_ROOT/schemas/structured_spec.json; $FTEL_RTL_ROOT/schemas/final_config.json;
$FTEL_RTL_ROOT/$FTEL_RTL_RULE; $FTEL_RTL_ROOT/Makefile; the read-only files of src/reuse/ (cells of the IP:
synchronizers, reset synchronizer; and, for a unit with registers, the register file whose header says
"GENERATED"); plus the files you create and the logs of your own runs. Instantiate the read-only files, list them
in src/rtl/filelist.f before the modules that use them (src/reuse/ paths), never edit or copy them.
Never read, list or run: verif.mk, make help-verif, src/sva, src/tb, src/verification, work/ other than work/rtl/,
the repository of the IP, other design roots, the origin of the flow, example/, common_rtl/, historical results,
web search. A behavior the specification leaves open: implement the most literal reading, list it in the README
under "Unresolved" and in your report.

Produce: src/rtl/<modules>, one module per file, file name = module name, in the hierarchy of Part 4 of the
specification. Module names start with m_ftel_dphy_rx_; an instance is u_ followed by its module name without m_
(u_ftel_dphy_rx_<...>), with _<index> only when one parent holds several. Ports, widths, clock and reset names
exactly as the table "Ports of the block"; cycle timing exactly as the specification. Follow the rule file of the
flow and the lint rule of final_config.json. No package and no import: types and constants are local to the module,
values of the IP come in as parameters. Header: Project ftel_dphy_rx, Author "Ho Khanh Linh" (the name alone, with no suffix
such as "(user)"), Date <today>, plus the fields the rule file asks for. Tag each implementing block with the REQ-IDs of schemas/structured_spec.json; list
in the README the requirements that are not behaviour of the RTL, with the reason.
src/rtl/filelist.f: the read-only files first, then the leaves, the top last, paths from the design root.
src/rtl/README.md: modules, table of the REQ mapping, parameters, lint results, unresolved items, commands to
reproduce.
rtl.mk at the design root (the root Makefile defines ROOT, WORK, VCS, PYTHON): RTL_DIR := src/rtl,
RTL_WORK := $(WORK)/rtl, RTL_TOP, RTL_LEAVES, RTL_FILELIST;
RTL_LINT_OPT := -sverilog +lint=all,noVCDE -timescale=1ns/1ps -noIncrComp;
RTL_ELAB_OPT := -sverilog -timescale=1ns/1ps -noIncrComp. Targets, each with a "##H <target> <text>" line above
it: rtl-lint-<m> per module (with the files it instantiates, work/rtl/lint_<m>.log and work/rtl/lint_<m>.rc holding
0 when clean), rtl-lint (all, then work/rtl/lint_summary.txt with the exit codes and the counts of ^Lint-[,
^Warning-[, ^Error-[), rtl-elab (log, .rc, hierarchy lines into work/rtl/elab_hierarchy.txt), rtl-version (VCS -ID
into work/rtl/vcs_version.txt). -Mdir and -o under work/rtl/. No EDA call hidden in a script. No synthesis target;
the README says "synthesis: by the flows of the IP after the import".

Tools: every make or VCS command as bash -lc 'cd $FTEL_RTL_ROOT && make <target>'. Lint each module right after
writing it and repair before going on. Every remaining lint message is fixed or explained in the README. Then run
python3 -I $DPHY_RX_ROOT/verification/flow/rule_check.py $FTEL_RTL_ROOT (DPHY_RX_ROOT from work/flow_env.sh): it
must print "0 findings". Report the real output of the tools; never call a check passed that did not run.

Writing: English. No em dash (U+2014) and no en dash (U+2013): check with
grep -nP '[\x{2013}\x{2014}]' src/rtl/* rtl.mk. No company, vendor or project name except the header fields that
the rule file mandates. A comment line has at most 100 characters; a name at most 30. Never install packages.

Progress: work/rtl/PROGRESS.md, one line per step starting with the output of date '+%H:%M' (a first line before
reading; one after each file written and each lint or elaboration run).

Final report: every file read (absolute paths) and a confirmation that none is outside the list; the files
created; a summary of the REQ mapping (count per module, requirements without a tag and why); lint and
elaboration status per module with the counts of lint_summary.txt; the rule check; the expected flip-flop count by
register; unresolved items with the clause of the specification and the choice made; the exact commands to
reproduce.
```
