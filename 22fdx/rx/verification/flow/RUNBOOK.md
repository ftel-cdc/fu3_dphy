# RTL flow runbook: one unit of the D-PHY receiver from the HAS to the import

How a block of the D-PHY receiver (or a group of blocks built together, a "unit") goes through the in-house
RTL flow with the kit of this folder. The plan and the decisions are in `verification/PLAN_VERIF_FLOW.md` (the
whole process) and `verification/PLAN_FLOW_KIT.md` (this kit). The rules that differ from
`digital/doc/rtl_rule.md` are in `RULE_DELTA.md` of this folder. Read this file instead of the command files of
the flow; open one of those only when a step below is unclear.

## 1. Setup

Every variable comes from `verification/.env` (gitignored; the names are in `.env.example`). Never write a value
in a file of this repository, a commit message or a message to another team.

| Variable | Value |
|---|---|
| `FTEL_RTL_FLOW` | Checkout of the flow, at its pinned commit `b786e33` (the record of a unit may pin another) |
| `FTEL_RTL_WORK` | A folder outside this repository for the design roots |
| `FTEL_PYTHON` | Python 3.12 with `jsonschema`, PyYAML and `openpyxl` |
| `FTEL_CSR_GEN` | The folder of the APB register generator of the flow, version 3.4 (`csr_gen.py` checks it by sha256) |
| `FTEL_FLOW_KIT_SRC`, `FTEL_FLOW_KIT_NAME` | The kit this folder was copied from, for `lock.py` |
| `FTEL_PRIVATE_TOKENS` | The private token list, for the scan of the import and `L0-tokens` |

Tools: VCS (lint, simulation, coverage with `urg`), git. Run every make and VCS command under a login shell,
`bash -lc '...'`, and give every VCS command `-noIncrComp`.

```
PY=$(grep ^FTEL_PYTHON verification/.env | cut -d= -f2)
$PY verification/flow/make_root.py <unit>          # --update: the root exists; copy and build again
cd $FTEL_RTL_WORK/<unit> && bash -lc 'source work/flow_env.sh && make help'
```

`make_root.py` makes a worktree of the flow on the branch `dphy/<unit>` (never pushed) in `$FTEL_RTL_WORK/<unit>`.
It copies `verification/<unit>/flow/` into it and gives back the paths that the import replaced by
`$FTEL_RTL_ROOT`, `$FTEL_RTL_RULE` and `$FTEL_VER_RULE`. It also:
- gives the cells of the IP (`m_ftel_dphy_rx_sync`, `_tsync`, `_rst_sync`, `_cg`, `_clk_inv`) into `src/reuse/`,
  read-only, byte for byte from `digital/logical/`: those that `src/rtl/filelist.f` names, or for a new unit those
  that the manifest of its block file names under `reuse` (module names);
- gives the generated register file (`m_ftel_dphy_rx_csr`, `_csr_sync`) into `src/reuse/` as well, read-only: for a
  new unit whose manifest names it under `given`, generated afresh by `csr_gen.py`; for an imported unit, the file
  of `digital/logical/`, equal to the sha256 of the record. In `src/reuse/`, the rule check, the inspection and the
  mutation of the flow leave it out (`RULE_DELTA.md` RD-16);
- for a unit already imported, brings back the RTL, the bench, the checker and the adapter, and checks each one by
  the rewrite of the import;
- makes the specification of the unit with `flow_spec.py`, from the HAS that holds its block file:
  `digital/doc/blocks/` for the receiver core and Block No. 8, `top/doc/blocks/` for the RX top macro;
- runs the build scripts of Phase 1, 2 and 3a again, and says for each record whether it equals its copy in this
  repository.

The values of a unit live in `verification/<unit>/flow/unit.json` (keys in `unit.py`; the toy unit
`selftest/toy/unit/unit.json` is a complete example). Copy it into the root after each change; `make unit-check`
checks it.

## 2. Phases and gates

Since 2026-12-08 (RULE_DELTA RD-21, verification/PLAN_P5_PIPELINE.md) the HW owner (the user) signs Gate 5 only;
Gates 1 to 4 are taken by delegation, written down for the post-review at Gate 5. There is no issue queue and no PR.

| Phase | Do | Output in the design root |
|---|---|---|
| 0 | HAS: the section of the block, its pin or link tables, its requirements; block file `<prefix>_<unit>.md` beside the HAS (YAML manifest, then the design part) | the HAS and the block file in this repository |
| 1 | `work/build_structured_spec.py`: requirements validated against the schema of the flow. The REQ-IDs are those of the IP in `digital/req/structured_spec.json`, never a numbering of the unit (`RULE_DELTA.md` RD-12) | `schemas/structured_spec.json` |
| 2 | `work/build_config.py` | `schemas/final_config.json` |
| 3R | RTL in a separate agent session, prompt in `RTL_PROMPT.md`; the rules are those of the flow with `RULE_DELTA.md` | `src/rtl/*`, `filelist.f`, `rtl.mk`, `work/rtl/PROGRESS.md` |
| 3a | `work/build_contract.py`, never reading the RTL | `schemas/verification_contract.json`, `schemas/selected_testplan.json` |
| 3b | Checker on the ports with hit and fail counters; `make sva-compile` | `src/sva/` |
| 4 | Plain SystemVerilog bench and `tests/tc_NNN.svh`; `make tb-compile` | `src/tb/` |
| 5 | `make dut-compile regression mutation JOBS=4 coverage inspection report dashboard` | `schemas/rtm.json`, `schemas/verification_report.json`, `work/gate5_dashboard.md` |
| Import | `flow_import.py <unit> --flow-root $FTEL_RTL_ROOT`, then `--check` | `digital/logical/` or `top/logical/`, `verification/<unit>/`, `verification/flow/import.json` |

- **Gates 1, 2, 3a, 3b (with 4), by delegation (RD-21):**
  - Phase 1 and 2 are written by the main session; the contract (3a) by X, then checked by the critic; checker and
    bench (3b, 4) by Y. X, the critic and Y never read the RTL; their prompts are in `AGENT_PROMPTS.md`, and
    `audit_agent.py check` audits each of them when it ends.
  - Each open point has options and a weighted matrix. The option of X is taken when the critic confirms it. When
    they disagree, the option of X stays and the point is flagged for Gate 5: the main session, which has read the
    RTL, never settles it.
  - Never delegated: a point at the PPI pins, the AFE pins, a field that software reads (HAS Table 6-1, 6-2) or the
    Tx timing (the HW owner decides, then the other team is asked); any change of the RTL; leaving a requirement
    unchecked when no other unit nor L2 checks it (`P5_LEDGER.md`, an exclusion of Gate 5).
  - Records: `gate_status` or `approval.status` `approved`, `decision_note` "Approved by delegation of the HW owner
    (<date>, RD-21): option of the RTL-blind author confirmed by an RTL-blind critic; decisions in work/decisions.md;
    post-review at Gate 5"; `unit.json` `report.delegation` "HW owner: the user, who signs Gate 5; Gates 1 to 4 by
    delegation (RULE_DELTA RD-21), each decision in work/decisions.md; ..." with the dates in `report.gate_3a_at`
    and `report.gate_3b_at`.
  - `work/decisions.md` of the root is the decision log: one row per point (gate, options, matrix, choice, critic,
    where recorded, flag). It names nothing inside the RTL, the agents read it, the import copies it and the
    signature binds it.
  - After 3a and after Phase 5 of each unit, a short summary goes to the user without waiting for an answer.
- **A test that fails in Phase 5** is analysed by VER-10: a fault of the bench (a check that contradicts a sentence
  of the HAS) goes back to Y with that check and that sentence; a disagreement of the specification and the RTL
  (the HAS clear and the RTL against it, an ambiguity seen first in Phase 5, the RTL on another reading than the one
  X recorded) is the decision of the user, the recommendation leaning to no change of the RTL when the function is
  intact. The other units go on meanwhile.
- **The findings critic (RD-21, since 2026-12-09).** No recommendation on such a finding reaches the user before an
  independent critic has reviewed it (`AGENT_PROMPTS.md` section 4). It may read the RTL, the HAS and the document of
  every team the point touches. It checks the mechanism in the code, recomputes the reach, rescores the matrix, adds
  the options that were missed and checks each claim about another team against that team's own text. It writes only
  `work/explore/critic_findings.md` (outside what X, the gate critic and Y may read), and never compiles or simulates.
  The main session checks its key citations and its footprint (only that file changed), then asks the user. For each
  finding the question gives the first recommendation, the critic's verdict and the recommendation after it.
- **Gate 5:** only the user signs, and only by saying so explicitly. Freeze `work/gate5_evidence.md` and
  `work/decisions.md` first, run `report` and `dashboard`, then ask, listing the flagged points, the open rows of
  `P5_LEDGER.md` and the exclusions. Their words go, unchanged, into `work/gate5_signoff.json` of format 2:
  `format` 2, `signed_by`, `words`, `at`, `excluded`, `phase_6`, `requirements` (the list signed) and `sha256`
  (the output of `build_report.py --unit unit.json --digest`: evidence, decisions, structured specification,
  contract, RTL). `build_report.py` signs only the listed requirements, and none when a sha256 has changed since;
  a signature without format is read only for cfg_status and cl_ctrl, signed before RD-21. An agent never writes
  that file on its own and never sets `signed_off` or `gate_5_approved`: `build_report.py` sets them from that
  file only.
- Before the user is asked to sign, every anomaly met in Phase 5 gets one `###` item in `work/gate5_evidence.md`:
  what happened, why it matters, the command that reproduces it, its result and its control, the conclusion with
  a marker and a confidence. The dashboard carries its sha256.
- A unit is a new requirement level L1: after its import it gets its own tests in `verification/testlist.yaml`
  (`L1-<unit>-...`), and `regress.py run --tier smoke` must pass before a commit.

## 3. Register file of Block No. 8

```
$PY verification/flow/csr_gen.py --check   # digital/config/ftel_dphy_rx_regmap.yaml against Tables 6-1 and 6-2
$PY verification/flow/csr_gen.py           # generate into verification/work/csr/ and check the output
$PY verification/flow/probe/csr_probe.py   # measure the generated file on VCS against HAS 5.3 (not a gate)
```

- Change the HAS first, then the register map; `--check` compares every register and field.
- The generator is APB version 4 with one wait state. The HAS follows it since v0.21; Block No. 8 covers the other
  differences around the register file (`verification/PLAN_CFG_STATUS.md`, section 1). The probe lists, for each
  difference of the generated file alone, where Block No. 8 covers it.
- Register map keys: `per_bit` makes a W1C field of lane flags one field per flag (the generator gives the hardware
  the priority per field); `event_sideband: 1` gives the register events `o_reg_wr_en` and `o_reg_rd_en`.
- The generated file enters the design root through `make_root.py` (`src/reuse/`), and `digital/logical/` with the
  import of Block No. 8 only, once it equals a fresh generation. Until then it stays in `verification/work/csr/`.

## 4. Import

- `flow_import.py <unit> --flow-root $FTEL_RTL_ROOT --sources-only` saves the sources and the work in progress in
  `verification/<unit>/flow/` before the last gate.
- The full import needs Gate 5 in `schemas/rtm.json`. It refuses, and writes nothing, while
  `verification/<unit>/` holds a file it does not write, for example the work in progress of an earlier
  `--sources-only`. Check that the import supersedes each file it lists, remove it with `git rm`, then import
  again.
- Every refusal writes nothing: a private token, an em or en dash, a cell of the IP edited in the root, a path of
  the root inside a longer string of a script.
- The import turns the simulation macro of the flow into `FTEL_SIGNOFF` (`RULE_DELTA.md` RD-13). Every flow that is
  not a simulation must define it for the files of the flow, without switching the two clock cells to the cells
  of the SoC library where that library is not read (`RULE_DELTA.md` section 4).
- The import also removes a suffix " (user)" after the Author of an RTL header (`RULE_DELTA.md` RD-11); never edit
  the signed RTL by hand.
- `digital/req_flow/check_rtl_rules.py` (and P3a of the req flow) skips the files of an imported record and says how
  many; `flow_import.py <unit> --rules` checks the same files with `rule_check.py` of the flow, the generated files
  aside (`digital/doc/rtl_rule.md` 1.8, `RULE_DELTA.md` section 4). Both run in `L0-import`, with `--check`.
- The unit is regressed from the repository alone by `flow/unit_regress.py <unit>` (a detached root in a temporary
  folder, the unit restored by `make_root.py`, every test at every verification configuration; `--full` adds
  mutation, coverage, inspection, report and the negative elaboration, compared with the record of the import),
  tests `L1-<unit>` and `L1-<unit>-full`.
- A unit verified in place (`RULE_DELTA.md` RD-20, the core at P5):
  - the manifest of its block file names its modules under `rtl_in_place`, its two packages and its cells under
    `reuse`;
  - `make_root.py` copies these files from `<target>/logical/` byte for byte and read-only into `src/rtl/` and
    `src/reuse/` and writes `src/rtl/filelist.f`, the packages first;
  - never edit them in the root: the import compares them with `logical/` byte for byte, refuses on any
    difference, writes no RTL and records their sha256 under `rtl_in_place`;
  - `unit.json`: the inspection keeps only the checks that RD-20 allows, and `mutation.skip_files` names the two
    packages and the cells (`mutate.py` refuses a file outside `src/rtl/` that is not skipped);
  - `--check` fails once one of these files changes in `logical/` (a bug fix, a merge from dev): verify the unit
    again with `L1-<unit>-full`. `--rules` says that the rules of the IP apply, and `check_rtl_rules.py` checks
    these files like any file of the IP.
- After the import: `flow_import.py <unit> --check` and `--rules`, the scans (`L0-dash`, `L0-tokens`, `L0-names`),
  `L0-vcs-lint` (`digital/sim/vcs_lint.sh` lints Block No. 8 at its three configurations once
  `logical/filelist_cfg_status.f` exists), then the smoke tier.

## 5. The kit itself

| File | What |
|---|---|
| `LOCK.json`, `lock.py` | What was copied from the reference kit, how, and the proof: a copy equals its source by AST after the name map; an adapted file differs only by its recorded diff, with the reasons. `lock.py` checks it (`L0-flow-lock`) |
| `unit.py`, `verif.mk`, `mutate.py`, `run_mutation.py`, `cov_summary.py`, `inspect_rtl.py`, `rule_check.py`, `build_report.py`, `gate5_dashboard.py`, `compare_import.py` | Generic tools of Phase 4 and 5, copied |
| `make_root.py`, `flow_spec.py`, `flow_import.py`, `csr_gen.py` | Adapted to this repository (two HAS, two RTL targets, the cells of the IP) |
| `probe/csr_probe.py` | The probe of the register file (section 3) |
| `selftest/toy_e2e.py`, `selftest/toy/` | A toy unit through the whole kit on VCS, with planted faults (`L1-flow-kit`) |

- `L0-flow-selftest` runs the selftest of every adapted tool.
- After a change of a file of the kit, record only that entry of `LOCK.json`, with a reason for the change.
- Never run `lock.py record` while the reference kit holds changes that are not committed: it records the current
  source of every file.

## 6. Mistakes already paid for

- VCS exits with 0 after `$fatal`. The bench calls `exit(1)` through DPI after `$fflush`; a test passes when the
  exit code is 0 and the log ends with "RESULT: ALL PASS".
- Without `-noIncrComp`, VCS skips an unchanged design: the lint log is empty and the exit code 0.
- In `verif.mk`, a variable is defined above the targets that use it.
- Mutation:
  - the score of a requirement is killed / (total - equivalent), and the raw score is reported too;
  - an equivalent mutant goes into `src/verification/mutation_equivalent.json` with its class and reason (a default
    overwritten on every branch, a value while its valid is 0, a value reloaded before it is read, a condition never
    reached, bits cut by a cast); any other survivor is a gap of the tests;
  - after an edit of the RTL, the ids and lines of that file move: remap by file, mutated text and line order;
  - a survivor that loads a constant (a reset value, a clear) can hide behind the optimism of X: run it again on a
    schema compiled with `-xprop=tmerge`.
- The schema of the flow fixes the mutation threshold at 0.85: `unit.json` `mutation.threshold` is 0.85.
- On a shared machine every runtime license of the simulator can be in use: simv then exits 255 at start-up with
  "Failed to obtain license" on stdout and no RESULT line. `verif.mk` and `run_mutation.py` pass `+vcs+lic+wait`, and
  `run_mutation.py` tries such a start again and never scores it (before 2026-12-09 it counted as a kill).
- Every mechanical check gets a positive control, a defect planted on purpose that must be caught; a test of a
  parameter at the ports gets a control with the parameter forced back that must fail.
- A control is caught only by the row of what it planted: other rows that already fail prove nothing. A control
  that cannot be planted is a row not caught, never a silent pass. Before P5.4, `outputs_registered` planted only
  when some output had the form `assign port = reg_x`, and `assign port = reg_x` passed on the name `reg_` alone,
  even for a `reg_` written in `always_comb`. In a unit verified in place, scope the check with
  `inspection.registered_ports` to the ports the HAS demands a register for, and name every other output, with
  its reason, in `not_verified` (RD-20 0.8).
- A change of the HAS can make the specification of a unit stale: make the root again (`make_root.py --update`),
  parse it again and refresh the sha256 of the spec in every record.
- The records of an imported unit cite the HAS by revision, sha256 and line number, so any new revision of the
  HAS fails `L1-<unit>-full` of every imported unit, even when the unit is untouched (HAS v0.22 left
  `L1-cfg_status-full` failing from af6b563 until P5.4 found it). A commit that changes the HAS runs those tests;
  when only the revision, the sha256 and the line numbers of the citations differ (the body sha256 of the unit
  spec equal), refresh: `make_root.py <unit> --update`, then the import again with `--check`. For cfg_status the
  user kept Gate 5 of 2026-12-01 (2026-12-07); ask again for another unit.
- When a refresh adds requirements to a unit whose Gate 5 is signed, ask the HW owner to sign again before the
  import. Until RD-21 `build_report.py` read no list from `work/gate5_signoff.json` and marked every eligible
  requirement as signed, the new ones too (cl_ctrl on HAS v0.23 showed 44 signed on a signature given on 40); since
  2026-12-08 it signs the list only, and a signature of format 2 fails as soon as the evidence, the decisions, the
  specification, the contract or the RTL change. Keep the old signature as `previous`.
- A new requirement mapped onto existing tests is not shown reached by the mapping: measure it on the ports with a
  probe in `work/explore/` before Gate 5. REQ-550 of cl_ctrl (HAS v0.23) was sampled in 1 of the 10 states it
  names; the contract and bench authors then added a directed part to TC-003.
- Coverage is a baseline only. Bits held constant by the specification are exclusions with a reason, never removed
  from the count. Holes come from the report of the current run.
- A root of a unit at the stage "sources" needs `src/sva/filelist_sva.f` and `src/tb/filelist_tb.f` (`+incdir+src/tb`
  first) in its sources; a `verif.mk` of the unit that starts with the include of `verif.mk` is kept as it is.
- The scratch of the verification side stays in `work/explore/` of the root, never where the RTL agent reads it.
  Scratch that the evidence cites is a script and its log there, which the import copies (`*.sh` and `*.log`
  only: a script that needs another file writes it itself); the rest goes into a subfolder, which it does not copy.
- The records of the root hold its paths and the names of the rule files: they enter this repository through the
  import only, never by hand.
- `open(p, "w").write(open(p).read() ...)` empties the file before reading it: read first, then write.
- `git worktree prune` removes every stale worktree of the checkout of the flow, also those of other people:
  remove only your own worktree by its path.
- `unit_regress.py` fails when the list of worktrees of the flow checkout changes during its run, so a
  `make_root.py` beside an `L1-<unit>-full` broke it: both take the lock `ftel_flow.lock` in the git folder of the
  checkout (`make_root.flow_lock`) and wait for each other (RD-21, 2026-12-08).
- Audit of the agents of cl_ctrl again with `audit_agent.py` (2026-12-08): no name of the RTL in any output, no
  read of its RTL; but X kept scratch in the scratchpad of the main session, searched from the root with `find .`
  and `grep -r` (file names only came back) and read records of another unit, and the critics read the evidence
  of cfg_status. Since then the agents keep scratch in `work/tmp/` of the root, search inside the allowed folders
  only, and never read the coding rules of the IP (`digital/doc/rtl_rule.md` gives names of the core as examples)
  nor `rtl_notes.md`, nor the RTL trace of the requirement flow (`digital/req/rtm.json`, `rtl_scope.json`,
  `conflicts_P3a.json`, `_work/`).
- `audit_agent.py` expands a wildcard of an agent against the files of the time of the audit, so a file made after
  the call (the adapter of Phase 5) shows as read: audit each agent as soon as it ends. Its parser, fixed four times
  on 2026-12-08 in the kit-fix lane (a path quoted in part, a relative name joined in REPL code, a variable of the
  REPL, the text of a template that is no shell command, a glob that hides a denied folder), keeps the findings of
  the six cl_ctrl agents, each one finer.
- A name of the RTL in what an agent wrote is not proof of a read: the naming rules give `reg_<name>` and
  `w_<name>_nxt` from a signal of the HAS (critic B of cl_ctrl wrote `reg_term_en` in an example). The leak scan
  counts such names as known; any other name is read in the transcript before it is waived.
- Fifth fix of the parser (2026-12-08, kit-fix lane): a relative string of words in REPL code (a comment searched in
  a text) is no path. A late audit can still read a quoted glob of an agent (`"*.json"` in Python code joined to a
  prefix) as a read of a file the main session wrote after the call (unit.json of dl_ctrl, call 139): judge a finding
  against the time of the call.
- `lock.py record` records again the source sha256 and the diff of every file and the source commit: when the source
  of the kit has moved (the NOTE of make_root.py and csr_gen.py), restore those entries after the record, or the LOCK
  takes the new source as the copy without a review (2026-12-08).
- `inspect_rtl.py` reads a width of the port table of the unit specification written with the parameters of Table
  3-1 (`PARA_NUM_LANES x 2`) at the primary configuration of final_config.json (kit-fix lane, 2026-12-08); before, every
  lane port failed ports_match_spec (ppi_out, 37 rows).
- Phase 1 has a rule 5 (IPLEVEL, since the critics of 2026-12-08): a requirement quoted outside the unit
  specification (sections 1 and 3, 5.1, 5.2, chapters 7 to 9, Appendix B), of this block, of another block or of the
  IP, that binds a port of the block, picked with the part this unit checks (`checked_here`). The critics of all four
  units found such rows sent to "L2" or to nobody.
- A contract builder of P5 that checks the sha256 of `P5_ERRATA.md` stops when the file changes: change the file
  only while no author of 3a runs, then update the constant of each builder and build again (records equal but for
  the sha). An agent cut by a usage limit keeps its work: send it a message to go on, never start a new one.
- An agent inherits the working folder of the main session, and audit_agent.py resolves the relative tokens of a call
  (a redirection, a find -path or -name value) against it: while agents run, keep the working folder of the main session
  out of digital/logical/ and out of src/rtl, or a call with only absolute paths is read as a read of the RTL
  (afe_adapter, 2026-12-08). Before calling a surviving mutant a test gap, read the width of the register it touches:
  a reset value of all ones can equal the reload value (afe_adapter, window counter of 3 bits).
- **A recommendation on a spec-against-RTL finding without a critic (2026-12-09).** The seven Phase 5 findings of
  timing_init and hs_datapath went to the user with the main session's recommendations alone. When the user asked,
  a findings critic reversed two: TI-1 (the main session had compared the wrong instant, counted one byte clock too
  many and used the HAS's loose bound instead of the measured one, so a lost first burst it feared cannot happen) and
  HS-3 (a "HAS follows RTL" that would have hidden a real bug, the CSI controller then recording the wrong abort
  cause). It also corrected the reach or the wording of four others. Since then the critic is mandatory (section 2).
- **make_root.py --update rewrites the verif.mk of a unit that is not imported yet (2026-12-09).** The sections a
  root adds after the include (the configuration targets of Phase 5) were lost on hs_datapath and restored from the
  session record. Until the kit keeps them, save verif.mk before an update and compare after it.

## 7. Cost and machine

- One group of phases per session: Phase 0 to 2; the RTL agent; contract, checker and bench; Phase 5.
- Read large files by search or by range, VCS logs by their tail, mutation by its summary.
- One heavy run per machine at a time (Phase 5, a full regression, PD synthesis). Before one, check that the
  machine runs no other run of yours, that at least 8 GB of memory and 20 GB of disk are free (the machine is
  shared), and compress the large logs of the last mutation run; when VCS finds no free license, wait and run again.
- **Units in parallel** (RD-21, verification/PLAN_P5_PIPELINE.md, section 2.4):
  - one design root and one worktree `dphy/<unit>` per unit; at most 3 agents at a time; the agents write only
    into their own root;
  - only the main session writes into this repository, one thing at a time: an import, `testlist.yaml`,
    `flow/import.json`, `LOCK.json`, a plan;
  - the HAS stays at one revision while the units run; corrections go into `verification/P5_ERRATA.md` (text of the
    HAS only) and into one revision before the Gate 5 of the units; links between units and requirements checked
    elsewhere go into `verification/P5_LEDGER.md`;
  - the state of the pipeline (unit, stage, agents running, next step) is in the table of section 10 of
    `verification/PLAN_P5_CORE.md`, written after every step, so that a new session goes on from it.
