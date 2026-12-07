# Gate 5 dashboard: Clock Lane Control (Block No. Block No. 2 of the HAS of ftel_dphy_rx (digital/doc/spec.md), RTL verified in place (RULE_DELTA RD-20))

Contract revision 0.2, specification 0.22, DUT sha256 250f6e2eb3af75f1.

## Summary

| Evidence | Result |
|---|---|
| Tests | 13/13 pass in the last logs of work/sim (make coverage runs the regression at seeds 1, 2, 3), 0 assertion failures |
| Properties | 12 properties and assumptions, none without a trigger |
| Mutation | 80 injected, 78 killed, 2 equivalent, 0 test gaps; score 1.0 (raw 0.975); requirements below 0.85: 0 |
| Code coverage | Every metric, merged: score 98.92, line 98.15, condition 100.0, toggle 100.0, FSM 100.0, branch 96.43 (percent); status baseline_only, no target set |
| Inspection | 16/16 requirements pass; flip-flops 20; positive control 4/4 planted defects caught |
| Eligible for sign-off | 40/40 |
| Signed off | 40 (signed by the HW owner on 2026-12-07) |
| Not verified | Block No. 1 passes cl_hs_en and cl_term_en to the AFE pins without a further register (§4.3, Table 5-5), and Block No. 7 gates the PPI flags combinationally (§4.9): glitch-freedom at the AFE pins and at the PPI is outside this unit and no chapter 8 item checks it, so it is not verified by the flow; it is to be checked with afe_adapter and ppi_out, and an IP-level item is proposed for HAS v0.23; o_sts_state: the HAS demands no register (§5.4 l.1118-1121; Block No. 8 reads it without a synchronizer, §4.10 l.915); its driver is not inspected (user decision D8, 2026-12-05); its value is checked at every edge by SVA-002, SVA-003 and SVA-005; synthesis N/A; the frequency of 200 MHz and the free-running system clock are properties of the clock source and of timing closure: the bench runs core_clk at 5 ns and the block counts cycles only; the other blocks the requirement names (No. 1, 3, 6 and 8) and the oversampling of escape reception are outside this unit; the turning of each change of sts_abort_tgl into one event is made by Block No. 8 (§4.10), checked with that block; this unit checks the source half, exactly one inversion per aborted HS request, and that its driver is a flip-flop (user decision D8); zero-delay simulation cannot tell a register from a decode of registers: the structure of the seven outputs rests on the per-port inspection (outputs_registered on the ports of registered_ports) |
| Evidence of the unit | 6 items, section below (work/gate5_evidence.md, sha256 2baa5b60a484095b) |

## Evidence of this unit

Anomalies met in Phase 5 of cl_ctrl (Block No. 2, RTL verified in place, RULE_DELTA RD-20), 2026-12-07. Markers:
✅ verified by a run, ⚠️ assumption or accepted limit, 🔍 open. Every command runs in the design root after
`source work/flow_env.sh`; `V` stands for `/opt/synopsys/vcs/X-2025.06/bin/vcs -full64`.

### E1. Finding: the RTL inverted sts_abort_tgl on an aborted ULPS entry too; fixed in the RTL of the IP

- **What happened.** The first regression on the RTL as it stood (sha256 31dec311) failed 6 of 13 tests: tc_001,
  tc_002, tc_003, tc_009, tc_011, tc_013. In every test only SVA-008 and SVA-009 count failures (SVA-001 to 007
  and 010 to 012: 0), and every scoreboard line printed is `sts_abort_tgl`. Cause: the abort event of the RTL was
  `(w_state_nxt == CL_WAIT) && (reg_state != CL_WAIT)`, any entry into CL_WAIT, so the toggle also inverted when
  CL_ULPS_RQST left for CL_WAIT on LP-01. Decision D6 of Gate 3a: only the aborted HS request inverts it
  (REQ-092, REQ-446, REQ-477, and REQ-061 through the spacing).
- **Why it matters.** With 6 tests failing, 4 of 40 requirements were eligible, and mutation and coverage could
  not run on a failing baseline. A wrong reading in the oracle or in the RTL had to be settled first.
- **The HAS.** v0.22 has two kinds of sentences. For the HS abort only: §2 (line 232) "No.2: aborted HS request,
  status only (No.8)"; Table 4-4 gives "status flag" to the row CL_HS_RQST (line 487) and calls the other one
  an "aborted entry" (row CL_ULPS_RQST, line 492). Generic: §4.10 (line 888) and the tables of Block No. 8
  (lines 1102, 1167, 1311) say "aborted clock-lane request(s)". History of the HAS: v0.4 (requirement review)
  gave the HS abort "a status flag" and sent the aborted ULPS entry straight to CL_STOP without one; v0.6 added
  CL_WAIT to the ULPS row for the wait for LP-11 and kept the flag on the HS row alone. The design notes of the
  RTL had read the generic sentence as both aborts and listed it among the points the HAS should state (rtl_notes
  D-14, MEDIUM; N-5). The agents of Gate 3a do not read the design notes; D6 rests on the HAS alone.
- **Reproduce and control.**
  - `bash work/explore/d6_before.sh > work/explore/d6_before.log 2>&1`: the RTL before the fix from git
    (c957718) with the bench of the root: the same 6 tests fail, only SVA-008 and SVA-009 (log in the root).
  - Control, `work/explore/d6_whatif.log` (run on the RTL before the fix): a scratch copy with the one line
    restricted to `reg_state == CL_HS_RQST` passes 13 of 13; `src/rtl/` read only, sha256 equal before and
    after. So every failure came from that line.
  - After the fix: `make regression` 13 of 13, `make coverage` 39 runs (3 seeds) all pass.
- **Decision of the HW owner, 2026-12-07.** The RTL follows the HAS (only the aborted HS request is a status
  event), fixed directly as a one-line change without a separate plan. Changed: `digital/logical/
  m_ftel_dphy_rx_cl_ctrl.sv` (the line and its comment; sha256 31dec311 to 250f6e2e), `rtl_notes.md` D-14 and
  N-5 closed. The root took the new file through `make_root.py cl_ctrl --update`; every other file of the root
  and the records of Phase 1 to 3a are unchanged (checked by sha256).
- **Consequences.**
  - Only the status toggle and, behind it, the sticky flag `cl_abort` and the counter `CNT_CL_ABORT` of Block
    No. 8 change: an aborted ULPS entry is no longer counted. The PPI and the AFE outputs do not change (SVA-003
    and SVA-005 are 0 on both RTLs).
  - The benches of the FPGA tests (TN1, TN2a, TN2b) and `tb_afe_adapter` leave the toggle port open, so their
    results cannot change; the full tier at P5.10 runs them, and the PD synthesis and LEC, anyway.
  - The branch of this work now differs from `dev` in this file; the merge into `dev`, and the word to the FPGA
    team with it, are the HW owner's.
  - The HAS states the rule at its next revision (v0.23, step F of P5.4).
- **Conclusion.** ✅ One finding, one cause, fixed in the RTL by decision of the HW owner. Confidence HIGH.

### E2. Mutation: 80 mutants, 2 survivors, both on the reset value of the settle counter

- **What happened.** `make mutation JOBS=4` made 80 mutants of the module (the two packages in `skip_files`) and
  killed 78 (raw 0.975). Survivors: 74 (`reg_settle_cnt <= '0;` to `'1`) and 75 (to `reg_settle_cnt`), both on
  line 172, the reset branch of the settle counter (REQ-100).
- **Why it matters.** A survivor is either a mutant no legal stimulus can tell apart, or a gap of the tests.
- **Reproduce and control.**
  - `make mutation JOBS=4 VCS="$V -xprop=tmerge" WORK=$PWD/work/mut_xprop`: the same 2 survive, so neither hides
    behind the optimism of X (RUNBOOK section 6).
  - tc_001 closes the coverage point "core_rst_n falling between edges in each of the 11 states", CL_HS_TERM
    included: the reset is driven where the counter runs.
  - Control: the clean RTL (MUT=0) passes all 13 tests, and the 78 other mutants are killed.
- **Conclusion.** ⚠️ Equivalent by reasoning on the RTL: the counter is read only while the state is CL_HS_TERM,
  a reset leaves the state at CL_INIT, so the first edge after the release loads 0 through the clear of every
  other state, and CL_HS_TERM is at least four edges away. Class "a value reloaded before it is read", listed in
  `src/verification/mutation_equivalent.json`; the score of the report is 78/78 (global 1.0), the raw score
  stays in the report. The test order of `unit.json` is kept: every test takes 0.07 to 0.17 s. Confidence HIGH.

### E3. Code coverage: one line and one branch never covered, the default of the FSM case

- **What happened.** `make coverage` (13 tests at seeds 1, 2, 3, 39 runs merged): condition 100 (the metric of
  `unit.json`), toggle 100 (168 of 168), FSM 100, line 98.15 (53 of 54), branch 96.43 (27 of 28). The line and
  the branch not covered are both the `default` of the `unique case` of the next state (line 126).
- **Why it matters.** Holes come from the report of the current run and each needs a reason.
- **Reproduce.** `make coverage`; `work/sim/cov_report/modinfo.txt`, `work/sim/cov_summary.json`.
- **Conclusion.** ✅ Cannot occur: the state register is loaded only with the 11 codes of the FSM (0 to 10) and
  with CL_INIT at reset, so codes 11 to 15 never reach the case. No exclusion is needed (the metric is 100).
  Confidence HIGH.

### E4. Readings of the contract accepted at Gate 3b (2026-12-07)

- **What happened.** The checker and the bench (Phase 3b and 4, written without the RTL) read ten points of the
  contract; the HW owner accepted all ten at Gate 3b:
  - a) TC-011 at cfg 1: the 16 cases "before the settle end" do not exist (M = 1); 192 cases at 33, 176 at 1.
  - b) TC-005 item (e) at M = 1: the clk_active pulse lies in CL_HS_RQST or CL_HS_PRPR, before f.
  - c) TC-005 item (g), cut at n(k) = M/2: skipped at cfg 1 and 0 (M = 1).
  - d) SVA-009: the last change of the toggle before a reset is paired with the first after it. Stricter than
    restarting at each reset, and no false fail is possible: after a reset an abort arc needs CL_INIT, CL_STOP and
    CL_HS_RQST first, so the spacing holds and CL_STOP lies between.
  - e) SVA-009 and SVA-012, environment item 6: the rule on cfg is checked on samples (a new value first sampled
    with en Low or with a reset in the interval).
  - f) SVA-001 and TC-001: the outputs are checked 1 ps after each fall of core_rst_n, and by SVA-010. The adapter
    of Phase 5 is wires and two casts only, with no delay, so the risk named at Gate 3b does not arise.
  - g) SVA-007 (a) disabled at the first edge with en Low right after a reset release (no SVA-005 value there).
  - h) SVA-003, 004, 005 skip an X or a code 11 to 15 of sts_state; SVA-002 owns that case.
  - i) readings of the coverage points ("for 200 cycles" = 200 or more, a counted to the first code 5, the settle
    end is the decision edge f + M - 1, and the others listed in the report of Phase 3b).
  - j) TC-013: `+ntb_random_seed` and `+SEED=<n>` both seed the stimulus.
- **Why it matters.** Each reading decides what a property or a test measures.
- **Result.** With the RTL after the fix: 13 of 13 tests, every property triggered and 0 failures, 83 of 83
  coverage points closed. The scoreboard compares every edge with the reference model, so g) and h) leave no
  edge unchecked.
- **Conclusion.** ✅ Accepted at Gate 3b; no reading changed a verdict in Phase 5. Confidence HIGH (MED for d and f
  as readings, both shown harmless above).

### E5. Inspection: o_sts_state is not checked for a register at its output (decision D8)

- **What happened.** `make inspection`: the 16 requirements with inspection checks pass; `outputs_registered`
  covers the 8 ports of `registered_ports` (the 7 outputs of Table 4-4 for REQ-098 and `o_sts_abort_tgl` for
  REQ-446); positive control 4 of 4 caught; 20 flip-flops. `o_sts_state` is left out and named with its reason in
  `not_verified` of `unit.json` (D8: no sentence of the HAS demands a register at that port).
- **Tool defect found on the way.** The first runs reported 17 flip-flops: `inspect_rtl.py` counted a register
  typed by a package enum as one bit (`reg_state`, 4 bits). Fixed in the kit (the width of a type of the packages,
  times the packed dimensions; an unknown type is unresolved), selftest 42 of 42 with a new case that fails on the
  code before; on the six core units only cl_ctrl (17 to 20) and dl_ctrl (23 to 28) change, no register becomes
  unresolved. The count is a fact of the dashboard, not a check: no verdict changed.
- **Why it matters.** A port left out of a structural check must be visible at the gate.
- **Reproduce.** `make inspection`; `work/inspection.json`.
- **Conclusion.** ⚠️ Accepted by D8 at Gate 3a; the value of the code is still compared at every edge (SVA-002,
  SVA-005, scoreboard). Confidence HIGH.

### E6. Left for the next revision of the HAS and for Phase 6

- **HAS v0.23** (step F of P5.4, after this Gate 5 and before Gate 1 of the next core unit): the errata recorded
  in the `has_v0_23` fields of the decisions of `schemas/verification_contract.json`, the ambiguity flags of
  Phase 1 (E10 of Gate 3a), and the rule of E1 (only the aborted HS request is a status event). The
  specification of the unit is then made again and compared; the oracle must not change.
- **Phase 6** (synthesis) is not run in the flow: the RTL is synthesized by the syn/ and PD flows of the IP, run
  in the full tier at P5.10 with the fix of E1.
- **Conclusion.** 🔍 Open, outside this gate; neither changes a verdict of Phase 5.

## Requirements

| REQ | Category | Tests | Properties (hits, fails) | Mutation killed/total (equivalent) | Inspection | Eligible |
|---|---|---|---|---|---|---|
| REQ-047 | timing | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-010 (6326, 0), SVA-006 (42347, 0) | N/A | PASS (not verified: the frequency of 200 MHz and the free-running system clock are properties of the clock source and of timing closure: the bench runs core_clk at 5 ns and the block counts cycles only; the other blocks the requirement names (No. 1, 3, 6 and 8) and the oversampling of escape reception are outside this unit) | yes |
| REQ-057 | timing | TC-003 pass, TC-005 pass, TC-013 pass | SVA-006 (42347, 0), SVA-012 (412159, 0) | N/A |  | yes |
| REQ-061 | timing | TC-007 pass, TC-009 pass, TC-011 pass, TC-013 pass | SVA-008 (558, 0), SVA-009 (272, 0) | N/A |  | yes |
| REQ-063 | functional | TC-002 pass, TC-003 pass, TC-013 pass | SVA-007 (8699, 0), SVA-003 (412720, 0), SVA-010 (6326, 0) | 20/20 (0) |  | yes |
| REQ-084 | functional | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-003 (412720, 0), SVA-004 (412046, 0), SVA-005 (412046, 0), SVA-006 (42347, 0) | 20/20 (0) |  | yes |
| REQ-085 | functional | TC-001 pass, TC-002 pass, TC-003 pass, TC-011 pass | SVA-003 (412720, 0), SVA-005 (412046, 0) | 20/20 (0) |  | yes |
| REQ-086 | functional | TC-002 pass, TC-004 pass, TC-008 pass, TC-010 pass, TC-011 pass | SVA-003 (412720, 0), SVA-004 (412046, 0), SVA-005 (412046, 0) | 65/65 (0) |  | yes |
| REQ-087 | functional | TC-004 pass, TC-007 pass, TC-010 pass, TC-011 pass | SVA-003 (412720, 0), SVA-004 (412046, 0), SVA-005 (412046, 0), SVA-008 (558, 0) | 23/23 (0) |  | yes |
| REQ-088 | functional | TC-004 pass, TC-005 pass, TC-010 pass, TC-011 pass | SVA-003 (412720, 0), SVA-005 (412046, 0) | 65/65 (0) |  | yes |
| REQ-089 | functional | TC-004 pass, TC-005 pass, TC-010 pass, TC-011 pass, TC-013 pass | SVA-003 (412720, 0), SVA-006 (42347, 0), SVA-011 (413548, 0) | 65/65 (0) |  | yes |
| REQ-090 | functional | TC-004 pass, TC-006 pass, TC-011 pass, TC-013 pass | SVA-003 (412720, 0), SVA-005 (412046, 0), SVA-011 (413548, 0) | 65/65 (0) |  | yes |
| REQ-091 | functional | TC-004 pass, TC-006 pass, TC-010 pass, TC-011 pass | SVA-003 (412720, 0), SVA-005 (412046, 0) | 20/20 (0) |  | yes |
| REQ-092 | functional | TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass | SVA-003 (412720, 0), SVA-004 (412046, 0), SVA-005 (412046, 0), SVA-008 (558, 0) | 23/23 (0) |  | yes |
| REQ-093 | functional | TC-008 pass, TC-010 pass, TC-011 pass, TC-013 pass | SVA-003 (412720, 0), SVA-005 (412046, 0) | 65/65 (0) |  | yes |
| REQ-094 | functional | TC-008 pass, TC-010 pass, TC-011 pass | SVA-003 (412720, 0), SVA-005 (412046, 0) | 65/65 (0) |  | yes |
| REQ-095 | functional | TC-007 pass, TC-009 pass, TC-010 pass, TC-011 pass | SVA-003 (412720, 0), SVA-005 (412046, 0) | 20/20 (0) |  | yes |
| REQ-096 | functional | TC-010 pass, TC-011 pass, TC-013 pass | SVA-004 (412046, 0), SVA-005 (412046, 0) | 20/20 (0) |  | yes |
| REQ-097 | functional | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-003 (412720, 0), SVA-001 (718, 0), SVA-007 (8699, 0) | 45/45 (0) |  | yes |
| REQ-098 | functional | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-010 (6326, 0) | 45/45 (0) | PASS (not verified: Block No. 1 passes cl_hs_en and cl_term_en to the AFE pins without a further register (§4.3, Table 5-5), and Block No. 7 gates the PPI flags combinationally (§4.9): glitch-freedom at the AFE pins and at the PPI is outside this unit and no chapter 8 item checks it, so it is not verified by the flow; it is to be checked with afe_adapter and ppi_out, and an IP-level item is proposed for HAS v0.23; o_sts_state: the HAS demands no register (§5.4 l.1118-1121; Block No. 8 reads it without a synchronizer, §4.10 l.915); its driver is not inspected (user decision D8, 2026-12-05); its value is checked at every edge by SVA-002, SVA-003 and SVA-005; zero-delay simulation cannot tell a register from a decode of registers: the structure of the seven outputs rests on the per-port inspection (outputs_registered on the ports of registered_ports)) | yes |
| REQ-099 | functional | TC-002 pass, TC-003 pass, TC-013 pass | SVA-005 (412046, 0) | 20/20 (0) |  | yes |
| REQ-100 | functional | TC-003 pass, TC-005 pass, TC-013 pass | SVA-006 (42347, 0) | 10/10 (2) |  | yes |
| REQ-101 | interface | TC-004 pass, TC-005 pass, TC-013 pass | SVA-006 (42347, 0), SVA-011 (413548, 0) | 20/20 (0) |  | yes |
| REQ-102 | functional | TC-004 pass, TC-005 pass, TC-006 pass | SVA-003 (412720, 0), SVA-011 (413548, 0) | 20/20 (0) |  | yes |
| REQ-103 | timing | TC-006 pass, TC-013 pass | SVA-011 (413548, 0) | N/A |  | yes |
| REQ-442 | interface | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | none | N/A | PASS | yes |
| REQ-444 | interface | TC-004 pass, TC-008 pass, TC-011 pass | SVA-005 (412046, 0) | N/A |  | yes |
| REQ-445 | interface | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-002 (412720, 0), SVA-003 (412720, 0), SVA-005 (412046, 0) | N/A |  | yes |
| REQ-446 | functional | TC-001 pass, TC-003 pass, TC-007 pass, TC-009 pass, TC-013 pass | SVA-001 (718, 0), SVA-008 (558, 0), SVA-009 (272, 0) | N/A | PASS (not verified: the turning of each change of sts_abort_tgl into one event is made by Block No. 8 (§4.10), checked with that block; this unit checks the source half, exactly one inversion per aborted HS request, and that its driver is a flip-flop (user decision D8)) | yes |
| REQ-469 | interface | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-010 (6326, 0) | N/A | PASS | yes |
| REQ-470 | interface | TC-001 pass, TC-013 pass | SVA-001 (718, 0) | N/A | PASS | yes |
| REQ-471 | interface | TC-002 pass, TC-003 pass, TC-013 pass | SVA-007 (8699, 0) | N/A | PASS | yes |
| REQ-472 | interface | TC-002 pass, TC-013 pass | SVA-005 (412046, 0) | N/A | PASS | yes |
| REQ-473 | interface | TC-004 pass, TC-011 pass | SVA-005 (412046, 0) | N/A | PASS | yes |
| REQ-474 | interface | TC-005 pass, TC-006 pass | SVA-006 (42347, 0), SVA-011 (413548, 0) | N/A | PASS | yes |
| REQ-475 | interface | TC-001 pass, TC-004 pass, TC-008 pass, TC-011 pass | SVA-001 (718, 0), SVA-003 (412720, 0) | N/A | PASS | yes |
| REQ-476 | interface | TC-001 pass, TC-002 pass, TC-003 pass, TC-004 pass, TC-005 pass, TC-006 pass, TC-007 pass, TC-008 pass, TC-009 pass, TC-010 pass, TC-011 pass, TC-012 pass, TC-013 pass | SVA-002 (412720, 0), SVA-003 (412720, 0) | N/A | PASS | yes |
| REQ-477 | interface | TC-007 pass, TC-009 pass, TC-013 pass | SVA-008 (558, 0), SVA-009 (272, 0) | N/A | PASS | yes |
| REQ-478 | interface | TC-004 pass, TC-005 pass, TC-006 pass | SVA-003 (412720, 0) | N/A | PASS | yes |
| REQ-479 | interface | TC-004 pass, TC-006 pass | SVA-003 (412720, 0), SVA-011 (413548, 0) | N/A | PASS | yes |
| REQ-480 | interface | TC-003 pass, TC-005 pass | SVA-006 (42347, 0), SVA-012 (412159, 0) | N/A | PASS | yes |

## Reproduce

```
python3 $DPHY_RX_ROOT/verification/flow/make_root.py cl_ctrl
source $FTEL_RTL_ROOT/work/flow_env.sh
bash -lc 'make dut-compile regression mutation-schema mutation JOBS=8 coverage inspection report dashboard'
```
