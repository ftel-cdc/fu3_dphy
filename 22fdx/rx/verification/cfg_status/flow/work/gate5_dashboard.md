# Gate 5 dashboard: Configuration and Status (Block No. Block No. 8 of the HAS of ftel_dphy_rx (digital/doc/spec.md))

Contract revision 0.1, specification 0.21, DUT sha256 52be05e07bf1e01c.

## Summary

| Evidence | Result |
|---|---|
| Tests | 13/13 pass in the last logs of work/sim (make coverage runs the regression at seeds 1, 2, 3), 0 assertion failures |
| Properties | 13 properties and assumptions, none without a trigger |
| Mutation | 36 injected, 30 killed, 6 equivalent, 0 test gaps; score 1.0 (raw 0.8333); requirements below 0.85: 0 |
| Code coverage | Every metric, merged: score 97.42, line 100.0, condition 94.21, toggle 95.46, FSM None, branch 100.0 (percent); status baseline_only, no target set |
| Inspection | 4/4 requirements pass; flip-flops 229; positive control 14/14 planted defects caught |
| Eligible for sign-off | 57/57 |
| Signed off | 57 (signed by the HW owner on 2026-12-01) |
| Not verified | one clock for every flip-flop: the checks clock_edges, one_clock_domain and reset_all assume one reset, while Part 4 gives the destination halves their own clears; the clock is checked by the tests and the properties at the edges of pclk; synthesis N/A; the 2 levels of each synchronizer cell (PARA_LEVELS): checked by the latency of the events and of the clears in the tests, not by the inspection; the third flip-flop and the XOR of the edge detector: checked by the latency and the single count of each change in the tests |
| Evidence of the unit | 8 items, section below (work/gate5_evidence.md, sha256 d65b8789be8d2533) |

## Evidence of this unit

Anomalies met in Phase 5 of cfg_status (Block No. 8), 2026-12-01. Markers: ✅ verified by a run, ⚠️ assumption
or accepted limit, 🔍 open. Every command runs in the design root after `source work/flow_env.sh`; `V` stands for
`/opt/synopsys/vcs/X-2025.06/bin/vcs -full64`.

### E1. Mutation at (4, 8): 6 survivors, raw score 30/36 (0.833), below the threshold 0.85

- **What happened.** `make mutation JOBS=4` made 36 mutants of the 3 RTL files (the 4 read-only cells in
  `skip_files`) and killed 30. Survivors: 23 and 24 (reset branch of `reg_lane_en`, `_clr` line 70), 33 to 36
  (branch `gen_lane_off` of the top, lines 187, 189, 388, 389).
- **Why it matters.** A survivor is either a mutant no legal stimulus can tell apart, or a gap of the tests.
- **Reproduce and control.**
  - `make mutation JOBS=4 VCS="$V -xprop=tmerge" WORK=$PWD/work/mut_xprop_4_8`: the same 6 survive, so none
    hides behind the optimism of X (RUNBOOK section 6).
  - `make mutation JOBS=4 VCS="$V +define+CFS_NUM_LANES=2 +define+CFS_CNT_WIDTH=3" WORK=$PWD/work/cfg_2_3`:
    34/36, survivors 23 and 24; 33 to 36 killed by tc_013.
  - The same at (1, 1) with `WORK=$PWD/work/cfg_1_1`: 32/36, survivors 8, 9, 23, 24 (8 and 9: item E2); 33 to 36
    killed by tc_013.
  - Control: every other mutant at (4, 8) is killed, all 30 by tc_013, the first test in the order of `unit.json`
    (the run stops at the first failing test, so the directed tests are not measured one by one here).
- **Conclusion.**
  - 33 to 36 ✅: the branch is not elaborated at 4 lanes, and the bench kills all four where it exists.
  - 23 and 24 ⚠️: equivalent by reasoning on the RTL. The synchronizers that load `reg_lane_en` are reset by the same
    core clear, so it is loaded with 0 on the first edge after the clear ends; its reset value reaches only the
    reset synchronizer of the lane clear, which needs its input High on two edges in a row to release. No run at
    any configuration kills them.
  - All 6 are listed in `src/verification/mutation_equivalent.json`; the score of the report is then 30/30. The raw
    score 30/36 stays in the report. Confidence HIGH for 33 to 36, MED for 23 and 24 (reasoning, not a formal
    proof).

### E2. Mutants 8 and 9 survive at (1, 1) only

- **What happened.** At `PARA_CNT_WIDTH` 1, mutant 8 (`~(&w_cnt_base)` to `~(|w_cnt_base)`) and mutant 9
  (`w_cnt_base + 1'b1` to `w_cnt_base - 1'b1`) survive; both are killed at (4, 8) and at (2, 3).
- **Why it matters.** Only the run at (4, 8) enters the score; this item explains the extra survivors of (1, 1).
- **Reproduce.** The (1, 1) command of E1; `work/cfg_1_1/mutation/results.json`.
- **Conclusion.** ✅ Equivalent at 1 bit: for one bit, AND and OR of the bit are the same, and adding or subtracting
  1 modulo 2 give the same value. Confidence HIGH.

### E3. Inspection: REQ-395 fails on the check no_foreign_instance, a conflict inside inspect_rtl.py

- **What happened.** `make inspection`: REQ-029, REQ-059, REQ-060 PASS; REQ-395 FAIL on "no instance but the modules
  of the unit". The instances found are the modules of the hierarchy and nothing else (the same set), but the check
  compares the list of instance statements with repeats: the top has 2 statements of `_evt` (the lane channels in a
  generate, and the channel of `cl_abort`), `_clr` has 2 of `m_ftel_dphy_rx_sync` (`cl_enable`, and `dl_enable` in
  a generate) and 2 of `m_ftel_dphy_rx_rst_sync` (core clear, and the lane clears in a generate). Part 4 sections 3
  and 4 of the specification name each of these structures.
- **Why it matters.** With the hierarchy of `unit.json` written with repeats, the check `instances` fails instead,
  because it counts every statement of a child once per entry: run on a copy of `unit.json` with repeats, REQ-395,
  REQ-059 and REQ-060 fail on "instantiates its 4 modules as u_<module without m_>". No `unit.json` passes both
  checks for a parent that holds a module once explicitly and once in a generate block.
- **Reproduce.** `make inspection` (`work/inspection.json`); the copy with repeats: `inspect_rtl.py --root . --unit
  <copy> --model-repo $DPHY_RX_ROOT --out <scratch>`.
- **Second defect found with it.** `build_report.py` counted an inspection only for a requirement without tests:
  REQ-395 showed "FAIL" in the inspection column and "yes" in the eligible column, and the summary 57/57.
- **Fix, approved by the HW owner on 2026-12-01.** `inspect_rtl.py`: no_foreign_instance compares the sets of
  modules. `build_report.py`: an inspection that fails keeps the requirement from sign-off, also with tests. Both
  are kind `adapted` in `verification/flow/LOCK.json` with their reason, each entry recorded alone; `lock.py`
  PASS.
- **Controls.**
  - `make report` with the fixed `build_report.py` on the inspection before the fix: 56/57 eligible, REQ-395 not
    eligible.
  - `inspect_rtl.py` on a scratch copy of the root with `m_planted_mem u_planted_mem` added to the top: REQ-395 FAIL,
    "no instance but the modules of the unit", `m_planted_mem` in the evidence.
  - Flow selftests PASS (`lock`, `flow_spec`, `flow_import`, `make_root`, `csr_gen`); `flow/selftest/toy_e2e.py`
    26/26 steps PASS, the records of the toy unchanged.
- **Conclusion.** ✅ A defect of the shared tools, not of the RTL: the modules instantiated are exactly the modules
  of the unit. After the fix, `make inspection`: REQ-029, REQ-395, REQ-059, REQ-060 PASS, positive control 14/14.
  Confidence HIGH.

### E4. Condition coverage: the one row never covered cannot occur

- **What happened.** `make coverage` (39 runs: 13 tests by seeds 1, 2, 3 at (4, 8)): line 100, condition 94.21,
  toggle 95.46, branch 100 (percent), no FSM. Every missed condition is one row of `_evt` line 75,
  `i_reg_wr_en & (i_reg_wr_addr == LPARA_STICKY_OFFSET) & i_flag_wr_data`: write enable 0 while the write address
  is the offset of `STS_STICKY` (0x20) and the bit of `pwdata` is 1.
- **Why it cannot occur.** The register file drives the write address only together with the write enable:
  `o_reg_wr_addr = o_reg_wr_en ? reg_addr : '0` (`src/reuse/m_ftel_dphy_rx_csr.sv` line 422, generated). With the
  enable at 0 the address is 0, never 0x20.
- **What the row would show is checked otherwise.** The bench drives random `pwdata` in every read and in the idle
  cycles after each access (`src/tb/tb_cfg_status.sv` lines 738 and 757), and every read of `STS_STICKY` and of the
  counters is compared with the model of the bench and with SVA-010: a read with ones on `pwdata` that cleared a
  flag or a counter would fail. Mutant 2 (`&` to `|` on the write enable) is killed.
- **Reproduce.** `make coverage`; `work/sim/cov_report/modinfo.txt`, section "Cond Coverage for Module :
  m_ftel_dphy_rx_cfg_status_evt".
- **Conclusion.** ✅ Not reachable by construction of the generated register file; no test is missing. Corrected
  on 2026-12-01 after the review of the checker and the bench: the first version said the bench drives `pwdata` 0
  outside writes, which is wrong. Confidence HIGH.

### E5. The first cycles after a release of presetn are not compared (open point 1 of Gate 3b)

- **What happened.** The bench keeps 20 quiet cycles after each release of `presetn` (no toggle, `phy_core_rst` or
  enable change, no access), and the checker skips the reads of `STS_STICKY` and the counters in a window of 16
  cycles. Over the 39 runs at the three configurations, 0 reads fell in the window and 0 were skipped for an
  uncertain model.
- **Why it matters.** The specification does not say whether `presetn` also resets the cells that make the clears
  (Part 4 sections 1 and 4); the RTL does (`_clr` line 54: `i_rst_n_apb & ~i_phy_core_rst`), as the hand-written
  version does, while both models of the verification follow Part 4 section 4 alone.
- **What is checked.** The rule of REQ-441 itself, after the window:
  - TC-012 part 1: 10 `presetn` pulses at random times between two edges, during accesses, with toggles at random
    values; after the window each flag equals its toggle and each counter is 1 where the toggle is 1 and 0
    elsewhere (counted once, `tc012_after_presetn`);
  - TC-012 part 2: `presetn` released while `phy_core_rst` is High: nothing counted, every status word 0;
  - SVA-010 compares every later read.
- **What is not checked.** The timing inside the window: the cycle in which the count of a toggle at 1 appears
  (later in the RTL, whose clears stay asserted for some cycles after the release), and reads, events or clears in
  those cycles.
- **Conclusion.** ⚠️ Accepted at Gate 3b on 2026-12-01 and recorded under `not_verified` of REQ-441 in `unit.json`;
  the text of the HAS is to be made exact at its next revision, then the bench tightened. Corrected on 2026-12-01
  after the review: the first version said no test checks the behaviour after the release. Confidence HIGH.

### E6. Records of the unit corrected during Phase 5

- **What happened.** Three values of `unit.json`, written in Phase 3a, did not match the tools that read them:
  - `coverage.metric` was `line+cond+fsm+tgl+branch`; `cov_summary.py` takes one metric. Now `condition`, the lowest.
  - `mutation.skip_files` was empty; `mutate.py` stops on a file outside `src/rtl`. Now the 4 read-only cells.
  - `inspection.not_verified` held strings; `inspect_rtl.py` and `gate5_dashboard.py` join lists. Now lists.
- **Why it matters.** None changes a test, a property, the RTL or a result: each one made a tool stop or print badly.
  `unit.py` checks none of the three.
- **Conclusion.** ✅ Corrected in the repository copy (`verification/cfg_status/flow/unit.json`) and in the root;
  `make unit-check` PASS. Confidence HIGH.

### E7. Negative elaboration of REQ-030, REQ-393, REQ-419

- **What happened.** The contract gives these three requirements a negative elaboration in Phase 5.
  `bash work/explore/neg_elab.sh` elaborates the RTL through the adapter with the parameters set by `-pvalue`.
- **Result and control.** The 3 legal sets (4, 8, 2), (2, 3, 1), (1, 1, 1) elaborate (exit 0, 0 errors). The 7
  illegal sets stop with exit 255 and one `Error-[FEST]` each, with the message of the parameter: lanes 3 and 8
  (REQ-030), counter widths 0 and 9 (REQ-393), lane-select widths 1 at 4 lanes, 2 at 2 lanes, 2 at 1 lane
  (REQ-419). `work/explore/neg_elab/summary.txt`.
- **Conclusion.** ✅ Elaboration fails for every illegal value tried, and only for those. Confidence HIGH.

### E8. A phy_core_rst assertion within two cycles of a toggle change is never driven

- **What happened.** Found by the review of the checker and the bench on 2026-12-01. The task `core_rst` of the
  bench keeps every toggle still for three cycles before `phy_core_rst` rises (`src/tb/tb_cfg_status.sv` lines 670
  to 686), so the event of the last change of a toggle is always counted before the clear.
- **Why it matters.** By the structure of Part 4, a toggle change in the two cycles before `phy_core_rst` rises is
  still inside the destination half when the core clear resets it at once: its event is lost, and the source
  toggle cleared at the same time is not counted either. The specification says that a clear is never counted
  (§4.10), but not whether an event in flight at the clear is counted, so no expected value exists for that case.
  No test drives it, and neither model has a rule for it.
- **Conclusion.** ⚠️ An unspecified case, not a failure. If a lost count at a receiver reset matters to software,
  the HAS has to state the rule first, then a test is added. Confidence HIGH that it is not driven.

## Requirements

| REQ | Category | Tests | Properties (hits, fails) | Mutation killed/total (equivalent) | Inspection | Eligible |
|---|---|---|---|---|---|---|
| REQ-029 | timing | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-001 (28780, 0), SVA-012 (106285, 0) | 5/5 (0) | PASS (not verified: one clock for every flip-flop: the checks clock_edges, one_clock_domain and reset_all assume one reset, while Part 4 gives the destination halves their own clears; the clock is checked by the tests and the properties at the edges of pclk) | yes |
| REQ-030 | constraint | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-007 (18093, 0) | N/A |  | yes |
| REQ-393 | constraint | TC-007 pass, TC-008 pass, TC-013 pass | SVA-007 (18093, 0), SVA-010 (7738, 0) | 6/6 (0) |  | yes |
| REQ-419 | constraint | TC-003 pass | SVA-005 (7909, 0) | N/A |  | yes |
| REQ-054 | timing | TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-010 (7738, 0) | 6/6 (0) |  | yes |
| REQ-055 | timing | TC-006 pass, TC-013 pass | SVA-008 (714, 0) | N/A |  | yes |
| REQ-394 | timing | TC-011 pass, TC-012 pass, TC-013 pass | SVA-010 (7738, 0) | 6/6 (2) |  | yes |
| REQ-057 | timing | TC-002 pass, TC-013 pass | SVA-003 (7730, 0) | N/A |  | yes |
| REQ-059 | timing | TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-010 (7738, 0) | 5/5 (0) | PASS (not verified: the 2 levels of each synchronizer cell (PARA_LEVELS): checked by the latency of the events and of the clears in the tests, not by the inspection) | yes |
| REQ-060 | timing | TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-010 (7738, 0) | 10/10 (0) | PASS (not verified: the third flip-flop and the XOR of the edge detector: checked by the latency and the single count of each change in the tests) | yes |
| REQ-061 | timing | TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-013 (30682, 0) | N/A |  | yes |
| REQ-395 | functional | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-001 (28780, 0) | N/A | PASS | yes |
| REQ-210 | functional | TC-001 pass, TC-002 pass, TC-003 pass | SVA-005 (7909, 0), SVA-009 (8808, 0) | N/A |  | yes |
| REQ-420 | constraint | TC-002 pass, TC-005 pass | SVA-007 (18093, 0) | N/A |  | yes |
| REQ-212 | functional | TC-006 pass, TC-007 pass, TC-008 pass, TC-013 pass | SVA-008 (714, 0), SVA-010 (7738, 0) | N/A |  | yes |
| REQ-214 | functional | TC-002 pass, TC-013 pass | SVA-003 (7730, 0), SVA-005 (7909, 0) | N/A |  | yes |
| REQ-215 | functional | TC-007 pass, TC-008 pass, TC-013 pass | SVA-010 (7738, 0), SVA-011 (7738, 0) | 10/10 (0) |  | yes |
| REQ-396 | functional | TC-011 pass, TC-013 pass | SVA-010 (7738, 0) | 4/4 (2) |  | yes |
| REQ-397 | functional | TC-011 pass, TC-013 pass | SVA-010 (7738, 0) | 2/2 (0) |  | yes |
| REQ-398 | functional | TC-011 pass, TC-012 pass, TC-013 pass | SVA-010 (7738, 0), SVA-011 (7738, 0) | 14/14 (0) |  | yes |
| REQ-399 | functional | TC-009 pass, TC-010 pass, TC-013 pass | SVA-010 (7738, 0), SVA-011 (7738, 0) | 9/9 (0) |  | yes |
| REQ-421 | functional | TC-009 pass, TC-013 pass | SVA-010 (7738, 0), SVA-011 (7738, 0) | 8/8 (0) |  | yes |
| REQ-216 | functional | TC-006 pass, TC-013 pass | SVA-008 (714, 0) | N/A |  | yes |
| REQ-400 | functional | TC-011 pass, TC-012 pass, TC-013 pass | SVA-003 (7730, 0), SVA-011 (7738, 0) | 9/9 (0) |  | yes |
| REQ-441 | functional | TC-012 pass | SVA-010 (7738, 0) | 8/8 (0) |  | yes |
| REQ-401 | interface | TC-004 pass, TC-005 pass, TC-013 pass | SVA-001 (28780, 0), SVA-006 (833, 0) | N/A |  | yes |
| REQ-402 | functional | TC-012 pass | SVA-004 (1169, 0), SVA-012 (106285, 0) | N/A |  | yes |
| REQ-403 | interface | TC-004 pass, TC-005 pass | SVA-006 (833, 0), SVA-009 (8808, 0) | 1/1 (0) |  | yes |
| REQ-422 | interface | TC-004 pass, TC-013 pass | SVA-001 (28780, 0), SVA-002 (106337, 0) | N/A |  | yes |
| REQ-423 | interface | TC-004 pass, TC-010 pass, TC-013 pass | SVA-003 (7730, 0), SVA-005 (7909, 0), SVA-009 (8808, 0), SVA-010 (7738, 0) | 1/1 (0) |  | yes |
| REQ-406 | functional | TC-005 pass, TC-013 pass | SVA-006 (833, 0) | 1/1 (0) |  | yes |
| REQ-407 | interface | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-005 (7909, 0), SVA-008 (714, 0), SVA-010 (7738, 0) | N/A |  | yes |
| REQ-424 | interface | TC-001 pass, TC-002 pass | SVA-004 (1169, 0), SVA-005 (7909, 0) | N/A |  | yes |
| REQ-425 | interface | TC-001 pass, TC-002 pass | SVA-004 (1169, 0), SVA-005 (7909, 0) | N/A |  | yes |
| REQ-426 | interface | TC-001 pass, TC-002 pass | SVA-004 (1169, 0), SVA-005 (7909, 0) | N/A |  | yes |
| REQ-427 | interface | TC-001 pass, TC-002 pass | SVA-004 (1169, 0), SVA-005 (7909, 0) | N/A |  | yes |
| REQ-428 | interface | TC-001 pass, TC-003 pass | SVA-004 (1169, 0), SVA-005 (7909, 0) | N/A |  | yes |
| REQ-429 | interface | TC-001 pass, TC-003 pass | SVA-004 (1169, 0), SVA-005 (7909, 0) | N/A |  | yes |
| REQ-430 | interface | TC-006 pass | SVA-008 (714, 0) | N/A |  | yes |
| REQ-431 | interface | TC-006 pass | SVA-008 (714, 0) | N/A |  | yes |
| REQ-432 | interface | TC-007 pass, TC-011 pass, TC-013 pass | SVA-010 (7738, 0) | N/A |  | yes |
| REQ-433 | interface | TC-007 pass, TC-013 pass | SVA-010 (7738, 0) | N/A |  | yes |
| REQ-434 | interface | TC-007 pass, TC-013 pass | SVA-010 (7738, 0) | N/A |  | yes |
| REQ-435 | interface | TC-007 pass, TC-013 pass | SVA-010 (7738, 0) | N/A |  | yes |
| REQ-436 | interface | TC-011 pass, TC-012 pass, TC-013 pass | SVA-010 (7738, 0) | N/A |  | yes |
| REQ-437 | interface | TC-011 pass, TC-013 pass | SVA-010 (7738, 0) | N/A |  | yes |
| REQ-438 | interface | TC-011 pass, TC-013 pass | SVA-010 (7738, 0) | N/A |  | yes |
| REQ-408 | functional | TC-001 pass, TC-002 pass, TC-005 pass, TC-009 pass | SVA-007 (18093, 0) | 1/1 (0) |  | yes |
| REQ-409 | functional | TC-001 pass, TC-002 pass | SVA-004 (1169, 0), SVA-009 (8808, 0) | N/A |  | yes |
| REQ-410 | functional | TC-007 pass, TC-009 pass, TC-013 pass | SVA-010 (7738, 0) | N/A |  | yes |
| REQ-411 | functional | TC-001 pass, TC-007 pass, TC-008 pass, TC-013 pass | SVA-007 (18093, 0), SVA-010 (7738, 0) | N/A |  | yes |
| REQ-412 | functional | TC-002 pass | SVA-005 (7909, 0), SVA-009 (8808, 0) | N/A |  | yes |
| REQ-413 | functional | TC-001 pass, TC-003 pass | SVA-004 (1169, 0), SVA-009 (8808, 0) | 1/1 (0) |  | yes |
| REQ-414 | functional | TC-006 pass | SVA-008 (714, 0) | N/A |  | yes |
| REQ-439 | functional | TC-007 pass, TC-008 pass, TC-013 pass | SVA-007 (18093, 0), SVA-010 (7738, 0) | 6/6 (0) |  | yes |
| REQ-440 | functional | TC-007 pass, TC-008 pass, TC-013 pass | SVA-007 (18093, 0), SVA-010 (7738, 0) | 6/6 (0) |  | yes |
| REQ-415 | functional | TC-006 pass | SVA-008 (714, 0) | N/A |  | yes |

## Reproduce

```
python3 $DPHY_RX_ROOT/verification/flow/make_root.py cfg_status
source $FTEL_RTL_ROOT/work/flow_env.sh
bash -lc 'make dut-compile regression mutation-schema mutation JOBS=8 coverage inspection report dashboard'
```
