# Verification of the D-PHY receiver (22fdx/rx)

One process for every test of the receiver: one list (`testlist.yaml`), one command (`regress.py`), one result
per run (`work/regress/<stamp>-<tier>/summary.md`) and one requirement status (`rtm_status.md`). The plan behind
it is `PLAN_VERIF_FLOW.md` (Vietnamese).

## Levels

| Level | What | Tests today |
|---|---|---|
| L0 static | Rule check, VCS lint, SpyGlass lint, req flow P1/P2/P3a, configuration, spec and figure checks, dash check, private-token scan, superseded-name scan, the runner's own selftest; the lock and the selftests of the flow kit (`flow/`); the units imported from the in-house RTL flow against their import record and the rules of the flow; the register map of Block No. 8, its generated register file and the probe of it (full tier); synthesis and LEC in the PD flow of the SoC workspace (full tier) | 26 |
| L1 unit | Gate 5 of each unit of the in-house RTL flow: tests, assertions, mutation, coverage, inspection | 3: the toy unit of the flow kit through the whole kit (`L1-flow-kit`, full tier); Block No. 8 regressed from the repository alone, 13 tests at (4, 8) and 39 runs at three configurations (`L1-cfg_status`, smoke and full tiers); its Gate 5 made again and compared with the import record (`L1-cfg_status-full`, full tier) |
| L2 receiver core | At the PPI: TN1, TN2a, TN2b (XSIM, against AMD's IP), the Block No. 1 testbench, the FPGA-only gate, the checkers' selftests | 27 |
| L3 receiver macro | From the HS pads through the AFE model to the GPIO pins and SPI | none yet |
| L4 system | TX model, receiver macro, CSI-2 controller, pixel checker (private sources through variables) | none yet |

## Commands

From this folder, in a shell where `python3` has PyYAML and jsonschema (the tools of `flow/` need it; without
it, `L0-flow-selftest` and the L1 tests are N/A). The tests run with the interpreter of the runner.

```
python3 regress.py list [--tier smoke|full]          # what would run, with the expected minutes
python3 regress.py run --tier smoke --dry-run        # which tests are ready, which are N/A and why
python3 regress.py run --tier smoke                  # before a commit that touches RTL (about 50 min)
python3 regress.py run --tier full --streams 2       # before a push or a hand-over (about 5 h; TN1 and TN2 side by side)
python3 regress.py run --tier full --only L2-TN1-window L2-TN1-evidence
python3 regress.py baseline                          # the baseline the comparisons use
python3 regress.py rtm                               # requirement status of the last run
python3 regress.py selftest                          # the runner against planted faults
```

Long runs go to the background (`nohup ... &` or a terminal of their own); only one regression runs on a machine
at a time (a lock in `work/regress/.lock`).

## Rules

1. **Only a test of `testlist.yaml` counts as evidence.** A result seen by hand, a log read by eye, or a script run
   outside the runner is not evidence.
2. **Every pass rule is checked by the machine:** the exit code and the patterns of `pass` (expected count of
   checks included, for example `EVIDENCE: PASS (9/9 checks)`, so that a dropped check fails).
3. **Missing tool, variable or path: N/A, never PASS.** A run with an N/A test is INCOMPLETE, not PASS.
4. **RTL change:** the smoke tier before the commit, the full tier before the push or a hand-over.
5. **A new block enters `logical/` only through the import of the in-house flow, with its Gate 5 signed;** its
   unit regression then joins this list at level L1.
6. **One place for results:** `work/regress/` (gitignored). `rtm_status.md` in this folder is published only from a
   full run whose verdict is PASS (`regress.py rtm --publish`).

## Statuses and verdict

| Status | Meaning |
|---|---|
| PASS | exit code and every pattern as the rule says |
| FAIL | exit code or a pattern differs |
| TIMEOUT | killed after `timeout_min` (default 3 x `minutes`, at least 10 min) |
| BLOCKED | a test of its `after` list did not pass |
| N/A | a tool, variable, path or the baseline is missing |

Verdict and exit code of `regress.py run`: PASS (0) when every selected test passed; FAIL (1) on any FAIL,
TIMEOUT or BLOCKED; INCOMPLETE (3) on N/A without a failure; 2 for a testlist or lock error.

## Baseline

The comparisons (`L2-compare-smoke`, `L2-compare-full`) check that the runs made again equal a saved copy byte for
byte, the `sources` line of `args.txt` aside (`digital/fpga/tools/compare_runs.py`). The baseline moves only by
hand, after a change whose new captures were reviewed:

```
python3 regress.py baseline --save <name> --since 'YYYY-MM-DD HH:MM'   # copies the runs newer than that
```

Current baseline: `_base_p1`, the 507 runs of 2026-11-04 (TN1 407, TN2a 60, TN2b 40), RTL of commit `5d3a691`.

## Requirement status

A test claims in `reqs` the REQ-IDs of `digital/req/rtm.json` whose property its checks observe. Claims sit on the
test that judges: the evidence step of a bench (its scenario scripts exit 0 even when a scenario fails, because
some scenarios fail on purpose), or a single-scenario smoke test whose `RESULT: PASS` line is the verdict. A test
never claims a requirement it only exercises. `regress.py rtm` writes, for every requirement, the tests that claim
it and their status in the run: VERIFIED, FAILED, NOT RUN or NO TEST. Until the units of the in-house flow arrive
(level L1), most requirements are NO TEST: that is the true state, not a gap of the tool.

## Adding a test

1. One entry in `testlist.yaml`; the keys are described at its top. The id starts with its level.
2. A pass rule that a wrong result cannot meet: an exit code alone is not enough when the script exits 0 on a
   failing check.
3. `needs` lists every tool, variable and Python module, so that a machine without them reports N/A.
4. `reqs` only for the properties the test checks.
5. `python3 regress.py selftest` (validates the list), then the new test once with `--only`.

## Setup

- `.env` in this folder (copy `.env.example`; gitignored): `FTEL_PRIVATE_TOKENS` (token list outside the
  repository), `IP_DEV` (IP tool flow for SpyGlass), `FU3_WORKSPACE` (SoC workspace whose PD flow runs
  `L0-pd-dc` and `L0-pd-lec`), and the variables of the in-house flow.
- `pd/run_pd.sh` runs the PD flow of the SoC workspace as the PD team does: it copies the two flow folders into
  `work/pd/<stamp>/`, adds the row of this IP to the table of IPs of each copy (unless the PD flow has one) and
  runs copies of the two launchers pointed at them. It never writes in the SoC workspace.
- Tools on the login PATH (`bash -lc`): VCS, Vivado/XSIM 2025.2, SpyGlass.
- Python 3.12 or later with PyYAML runs `regress.py`, and every test uses that same interpreter: the runner puts a
  folder holding only `python3` and `python` (links to it) first on PATH, after the login profile. Reason: the
  login PATH of this machine starts with the Python 3.11 of an EDA tool, on which the TN2b evidence does not even
  parse (an f-string of Python 3.12), so its checks were silently missing.
- The tests of the flow kit need `jsonschema` and `openpyxl` in that interpreter as well (`needs.python`; without
  them they are N/A): run `regress.py` with `$FTEL_PYTHON` of `.env`. The kit runs its own subprocesses with
  `$FTEL_PYTHON`.
- Every VCS compile of a test uses `-noIncrComp`. Without it VCS reports `simv up to date` for an unchanged design:
  the lint log then holds no message at all (a gate that cannot fail) and a testbench runs an old `simv`.

## Files

| File | Role |
|---|---|
| `testlist.yaml` | Every test, its tier, pass rule, needs and requirements |
| `regress.py` | Runner, baseline, requirement status, selftest |
| `token_scan.py` | L0-tokens: private tokens in the files of 22fdx/rx, reported by number only |
| `name_scan.py`, `name_scan_allow.yaml` | L0-names: superseded names (`m_fpt_`, `FPT_SIGNOFF`) outside the allowlist of history lines and fu2 cells; also the tool of the rename (`--rename --dry-run`) |
| `pd/run_pd.sh` | L0-pd-dc, L0-pd-lec: DC and Formality in the PD flow of the SoC workspace |
| `flow/` | The kit of the in-house RTL flow: design root, specification of a unit, Phase 5 tools, import, register file of Block No. 8, the toy unit; how to use it in `flow/RUNBOOK.md`, the rules that differ from `digital/doc/rtl_rule.md` in `flow/RULE_DELTA.md` |
| `PLAN_VERIF_FLOW.md` | The plan of the process and of the in-house flow (Vietnamese) |
| `PLAN_FLOW_KIT.md` | The plan of the flow kit (step P3, Vietnamese), with the findings of the register file for Block No. 8 |
| `PLAN_RENAME_FTEL.md` | The plan of the rename `m_fpt_` to `m_ftel_` (step P2, Vietnamese) |
| `.env.example` | Names of the local settings |
