"""Phase 3a records of the unit cl_ctrl (Block No. 2 of the D-PHY receiver, Clock Lane Control):
schemas/verification_contract.json, schemas/selected_testplan.json and work/unit_draft.json.

Written from the specification of the unit (spec/), the HAS of the IP ($DPHY_RX_PATH/doc/spec.md and its figures),
schemas/structured_spec.json (Phase 1), schemas/final_config.json (Phase 2) and the decisions of Gate 3a only, never
from the RTL, which exists and is verified in place (RULE_DELTA RD-20). One contract row per requirement of Phase 1,
in its order: the tests and the properties that check it, its coverage points, what is observed at the ports and when,
the preconditions, the assumptions (every rule the HAS marks with the warning sign is verified as written), the
decisions of Gate 3a it rests on, and for the rows checked on the RTL text the inspection of unit.json
(work/unit_draft.json, written here too).

The oracle is a cycle model of Table 4-4 (reference_model of the contract): the FSM samples its inputs at a rising
edge of core_clk and shows the new state and its outputs at the next one. Where the HAS gives no cycle count or two
readings, the hardware owner decided at Gate 3a on 2026-12-05 (the consensus of the round-2 review): each decision
D1 to D10 is a user_decision of golden_sources and an item of "decisions" with its options, votes and explanation,
and every row that rests on it cites it; no row stays needs_clarification. Validated against the schema of the flow;
two builds in one run must give the same bytes, and nothing is written before every check passes.

Revision 0.3 (2026-12-07) is the delta of decision D10: HAS DRAFT v0.23 carries the errata 1 to 8 (LANDED gives where
each one landed, checked here against the HAS text and its figures), Phase 1 was rebuilt from it (44 requirements),
and the four new requirements REQ-549 to REQ-552 are mapped to the tests and properties that already check them. The
decisions keep their record of 2026-12-05, and their "l.NNN" citations stay lines of HAS DRAFT v0.22 (commit
af6b563), as decision_line_citations of the contract states; the rows cite lines of v0.23.
"""
import hashlib
import html
import json
import os
import re

import jsonschema

ROOT = os.environ["FTEL_RTL_ROOT"]
IP = os.environ["DPHY_RX_PATH"]
SCH = os.path.join(ROOT, ".claude", "skills", "rtl-flow-maintainer", "schemas", "verification_contract_schema.json")
HAS_DOC = "digital/doc/spec.md"
GATE = ("approved", "2026-12-07")  # Gate 3a of the second delta of 2026-12-07 (REQ-550 stimulus in TC-003 and coverage point): approved by the hardware owner
GATE_HISTORY = ("Gate 3a approved 2026-12-05 for contract revision 0.2: the decisions D1 to D10 are the consensus of "
                "the round-2 review, taken by the hardware owner; every row reviewed, the encoding checked by the four "
                "critics (0 mismatches left). ")
REVISION = "0.3"
DATE = "2026-12-05"          # the date of the decisions of Gate 3a (unchanged by the delta)
DELTA_DATE = "2026-12-07"    # HAS v0.23, the Phase 1 rebuild (Gate 1 delta approved) and this revision
TAKEN = "taken by the hardware owner as the consensus of the round-2 Gate 3a review"
HAS_REV = "DRAFT v0.23"
DEC_LINES = ("every 'l.NNN' in decisions, in the clauses of the user_decision entries of golden_sources and in the "
             "texts of the errata is a line of HAS DRAFT v0.22 (commit af6b563), the baseline of Gate 3a on 2026-12-05; "
             "the decisions are kept as recorded then. The rows and the HAS entry of golden_sources cite lines of HAS "
             "DRAFT v0.23, and each erratum names the lines of v0.23 where it was made (errata_made_in)")

ALL4 = [33, 1, 255, 0]
OUT_FILES = ("schemas/verification_contract.json", "schemas/selected_testplan.json", "work/unit_draft.json")

# ---- checks of inspect_rtl.py that RD-20 allows for a unit verified in place, and those it never assigns ----
RD20_ALLOWED = {"lint_clean", "no_other_process", "module_files", "port_names", "no_signed", "no_foreign_instance",
                "ports_match_spec", "clock_edges", "one_clock_domain", "no_reset_sync", "outputs_registered"}
RD20_NEVER = {"reset_all", "block_names", "internal_names", "localparam_names", "rule_check", "no_parameter",
              "clock_reset_ports", "instances", "top_structural"}

# ---- second delta of 2026-12-07 (hardware owner): REQ-550 in each of the 10 states other than CL_INIT ----
TC003_EN_LP11 = (
    "Directed (REQ-550): in each of the 10 states other than CL_INIT, en falls and lp_state changes to LP-11 at the "
    "same falling edge, so that the next rising edge k samples en Low and LP-11 together with that state; en is then "
    "held Low for 1 cycle and for 10 cycles with LP-11 held throughout. Each state is reached from CL_STOP along "
    "reference_model.next_state, each line state held at least 3 cycles unless named: CL_STOP (LP-11 held); "
    "CL_HS_RQST (LP-01); CL_HS_PRPR (LP-01, then LP-00 sampled at one edge only, so that edge k is the one edge that "
    "samples CL_HS_PRPR, as in TC-010); CL_HS_TERM (LP-01, LP-00, clk_active Low, so that code 4 holds whatever "
    "cfg_clk_settle_cyc is); CL_HS_CLK (as in TC-004, clk_active High at edge k); CL_HS_END (from CL_HS_CLK, "
    "clk_active Low, LP-00); CL_ULPS_RQST (LP-10); CL_ULPS (LP-10, LP-00); CL_ULPS_EXIT (LP-10, LP-00, LP-10); "
    "CL_WAIT (LP-10, LP-01: the aborted ULPS entry, so that no change of sts_abort_tgl is owed). Expected from "
    "reference_model (priority: en sampled Low above LP-11): code 0 (CL_INIT) and the inactive values at edge "
    "k + 1, never code 1; CL_INIT and the inactive values at every later edge while en is sampled Low; sts_abort_tgl "
    "unchanged; then CL_INIT until the edge after the first edge where en and init_done are both sampled High "
    "(SVA-005, SVA-007)")
COV_550 = "COVBIN en sampled Low at the same edge as LP-11 in each of the 10 states other than CL_INIT"

# ---- tests: id -> (file stem, title, stimulus and what is checked, run-time values of cfg_clk_settle_cyc) ----
TESTS = {
    "TC-001": ("tc_001", "reset values and asynchronous reset in every state",
               "core_rst_n Low at time 0 for 5 rising edges and released at a falling edge with en and init_done "
               "Low: sts_state 0 and every output at its reset value from time 0 on, CL_INIT until the edge after "
               "the first edge where en and init_done are both sampled High. Then the FSM is driven into each of "
               "the 11 states in turn (sequences of TC-004, TC-007, TC-008), once with sts_abort_tgl at 0 and once "
               "at 1, and core_rst_n falls at a random time between two edges (0.5 to 4.5 ns after a rising edge) "
               "for 1 to 40 cycles while lp_state, clk_active, en and init_done hold values that would otherwise "
               "move the FSM: sts_state 0, sts_abort_tgl 0 and the inactive values in the time step of the fall and "
               "at every edge while Low (SVA-001). Directed (user decision D7): core_rst_n falls inside the window "
               "of an abort arc sampled at edge j, once between edges j and j + 1 and once between edges j + 1 and "
               "j + 2, with sts_abort_tgl at 0 and at 1 before the arc: 0 at once, the pending change cancelled, no "
               "change of the toggle after the release. After each release, CL_INIT until en and init_done, and the "
               "next aborted HS request inverts sts_abort_tgl from 0", [33]),
    "TC-002": ("tc_002", "initialization: CL_INIT and init_done, en and init_done together",
               "after reset with en Low: (1) en High, init_done Low for 1 to 200 cycles while lp_state takes all "
               "four values for random spans (LP-11 included, longer than the bench tinit) and clk_active toggles: "
               "CL_INIT and inactive outputs throughout; then init_done High (Block No. 6 model) with lp_state "
               "LP-11: CL_STOP at the next edge, stopstate 1. (2) en and init_done together (user decision D4: "
               "init_done is a level, en sampled Low always wins): (i) init_done High while en is Low for 1 to 50 "
               "cycles and Low again before en rises: CL_INIT throughout, then until init_done rises again; (ii) "
               "init_done High across the rise of en: CL_STOP at the edge after the first edge where both are "
               "sampled High; (iii) init_done rising at the edge where en rises: the same; (iv) init_done falling "
               "at the edge where en rises: CL_INIT until it is High again; (v) en Low for 1 and for 2 cycles from "
               "CL_STOP, CL_HS_CLK, CL_ULPS and CL_WAIT with init_done held High: code 0 and the inactive values at "
               "the edge after each edge that samples en Low, code 1 at the edge after the first edge where en is "
               "sampled High again; (vi) the same with init_done falling 0 or 1 edge after en and raised again by "
               "the Block No. 6 model after the bench tinit of LP-11: CL_INIT until then. (3) init_done rising "
               "with lp_state LP-01, LP-10 and LP-00 at that edge: CL_STOP, then the exit of CL_STOP for that line "
               "state at the next edge. (4) init_done falling and rising again while the FSM is in CL_STOP, "
               "CL_HS_CLK, CL_ULPS and CL_WAIT: no effect. (5) init_done a one-cycle pulse in CL_INIT: CL_STOP",
               [33]),
    "TC-003": ("tc_003", "en Low in every state, settle value changed while en is Low",
               "for each of the 11 states (reached by the sequences of TC-004, TC-007, TC-008, TC-009), en falls "
               "at a falling edge for 1 cycle, 2 cycles and 10 to 100 cycles, with sts_abort_tgl at 0 and at 1: "
               "at the first edge that samples en Low, the values SVA-005 gives from the edge before (SVA-007 (a)); "
               "CL_INIT and the inactive values at every later edge m with en sampled Low at m - 1 (SVA-007 (b), "
               "user decision D5); no output change between edges (SVA-010); sts_abort_tgl unchanged except the one change owed to an abort arc (SVA-007 (c)); "
               "init_done falls 0, 1 or 2 edges after en (Block No. 6 model, each lag in turn) and rises after the "
               "bench tinit of LP-11. Directed (user decision D7): an abort arc at edge j with sts_abort_tgl at 0 "
               "and at 1, then en sampled Low first at j + 1 and first at j + 2, for 1 cycle and for 10 cycles: "
               "exactly one change of sts_abort_tgl in the window of the arc and none after it. While en is Low, "
               "cfg_clk_settle_cyc changes to the next of 33, 1, 255, 0 and an HS entry follows the next CL_STOP: "
               "its CL_HS_TERM has the length of the new value (REQ-057). en sampled Low in CL_HS_TERM at n(k) = "
               "1, M / 2 and M - 1 (those that exist for M = max(cfg_clk_settle_cyc, 1)), then a new HS entry: the "
               "count starts again from its own f (REQ-100). " + TC003_EN_LP11, ALL4),
    "TC-004": ("tc_004", "regular HS clock entry and exit",
               "50 clock-lane HS cycles: LP-11 (CL_STOP), LP-01 for 3 to 20 cycles (CL_HS_RQST), LP-00 (CL_HS_PRPR "
               "for one cycle, then CL_HS_TERM); clk_active first High 55 to 120 edges after the first edge that "
               "samples LP-00 (the late rise of the field: at 33, with the clock active from the entry, code 5 "
               "would come 35 edges after that edge) until 1 to 2000 cycles after CL_HS_CLK is entered, lp_state "
               "LP-00 throughout HS; clk_active Low (CL_HS_END); LP-11 after 1 to 30 cycles (CL_STOP). Two "
               "continuous-clock runs hold CL_HS_CLK for 20000 cycles. Checked: the codes 1, 2, 3, 4, 5, 6, 1 at "
               "sts_state, code 5 at the edge after the first edge with clk_active sampled High (user decision D1); "
               "the outputs of each state (SVA-003): stopstate falls on LP-01 and rises on LP-11, term_en from "
               "CL_HS_PRPR to CL_HS_END, hs_en in CL_HS_TERM and CL_HS_CLK, rxclkactivehs and byteclk_en in "
               "CL_HS_CLK only; the one-edge reactions of SVA-005 and SVA-011", [33]),
    "TC-005": ("tc_005", "settle counter at the four run-time values",
               "for each value N of cfg_clk_settle_cyc in 33, 1, 255, 0 (written while en is Low), M = max(N, 1), "
               "f the first edge of a visit at which code 4 is sampled and a the offset of the first edge f + a "
               "from which clk_active is sampled High and stays High until code 5 is shown "
               "(reference_model.settle_notation): "
               "(a) High from before the entry; (b) a = M - 2, M - 1, M and M + 1 (those >= 0); (c) a = M + 2 to "
               "M + 300, random (past 256 for N = 255); (d) never: Low for 2 x N + 600 cycles, then LP-11 (CL_STOP) "
               "or en Low; (e) a pulse High for 1 to 4 cycles that ends before n(k) = M, Low at the edge where "
               "n(k) = M, High again later and staying High: code 5 at f + max(M, a + 1) with a taken at that "
               "second rise, not at the pulse; (f) High from the entry, Low for 1 to 3 edges around n(k) = M; "
               "(g) two entries back to back, and an entry after a CL_HS_TERM cut by LP-11 at n(k) = M / 2: each "
               "counts from its own f; (h) stress at 33: clk_active first High 5 to 25 edges after the first edge "
               "that samples LP-00. Checked by SVA-006 and SVA-011: code 5 at k + 1 if and only if n(k) >= M and "
               "clk_active is sampled High at k, so first at f + max(M, a + 1) while the clock stays High (user "
               "decisions D1, D2), rxclkactivehs only with it; the length of each visit written to the log", ALL4),
    "TC-006": ("tc_006", "clock loss in CL_HS_CLK and CL_HS_END",
               "CL_HS_CLK reached as in TC-004, clk_active Low after 1, 2, 3 and 4 to 5000 cycles (random): at "
               "the next edge CL_HS_END, rxclkactivehs, byteclk_en and hs_en 0, term_en 1 (one cycle, §4.3). In "
               "CL_HS_CLK, lp_state LP-00, LP-01 and LP-10 for 3 to 100 cycles each with clk_active High: "
               "CL_HS_CLK kept (user decision D9). In CL_HS_END, clk_active High again for 1 to 100 cycles and "
               "lp_state LP-00, LP-01, LP-10 for 3 to 100 cycles each: CL_HS_END kept, outputs unchanged (D9); then "
               "LP-11: CL_STOP, term_en 0, stopstate 1. clk_active Low for a single sampled edge in CL_HS_CLK: "
               "CL_HS_END (the block has no filter of its own: the activity window of 8 core_clk cycles is in Block "
               "No. 1, §4.3, user decision D9)", [33]),
    "TC-007": ("tc_007", "aborted HS request and the abort toggle",
               "LP-11, LP-01 (CL_HS_RQST) for 3 to 20 cycles, LP-10: CL_WAIT and exactly one change of "
               "sts_abort_tgl at the first or the second edge after the abort arc (user decision D7), no other "
               "output change; in CL_WAIT lp_state LP-10, LP-00 and LP-01 for 1 to 200 cycles each: no exit; LP-11: "
               "CL_STOP. 40 times with each line state held 3 cycles and 40 times with lp_state changed at every "
               "edge (LP-11, LP-01, LP-10 repeated: abort arcs three edges apart, the minimum, CL_WAIT for one "
               "cycle); CL_HS_RQST also left on LP-11 and on LP-00 (no change of the toggle, user decision D6). "
               "Checked: one change per abort arc, in both directions 0 to 1 and 1 to 0, two changes at least three "
               "edges apart with CL_STOP at an edge e, j1 + 1 < e < j2, between their arcs j1 and j2 (SVA-008, "
               "SVA-009)", [33]),
    "TC-008": ("tc_008", "clock-lane ULPS entry and exit",
               "LP-11, LP-10 (CL_ULPS_RQST) for 3 to 20 cycles, LP-00: CL_ULPS with ulpsclknot 0 and ulpsactivenot "
               "0, held 10 to 20000 cycles while lp_state also shows LP-01 for 3 to 50 cycles and clk_active "
               "toggles (no exit, user decision D9); LP-10 (Mark-1): CL_ULPS_EXIT, ulpsactivenot 1, ulpsclknot 0, "
               "held 3 to 2000 cycles while lp_state also shows LP-00 and LP-01 for 3 to 50 cycles (no exit, D9); "
               "LP-11: CL_STOP, ulpsclknot 1, stopstate 1. Also CL_ULPS left on LP-11 directly (CL_STOP, ulpsclknot "
               "and ulpsactivenot 1 at the same edge) and CL_ULPS_RQST left on LP-11", [33]),
    "TC-009": ("tc_009", "aborted ULPS entry",
               "LP-11, LP-10 (CL_ULPS_RQST), LP-01: CL_WAIT with every output inactive and sts_abort_tgl unchanged "
               "(user decision D6), with sts_abort_tgl at 0 and at 1 (an aborted HS request between); LP-10, LP-00 "
               "and LP-01 in CL_WAIT for 1 to 200 cycles each: no exit; LP-11 right after LP-01 (CL_WAIT for one "
               "cycle) and later: CL_STOP. 40 times with each line state held 3 cycles and 40 times changed at "
               "every edge, mixed at random with the aborted HS requests of TC-007, so that only those change the "
               "toggle", [33]),
    "TC-010": ("tc_010", "LP-11 from every state, LP-11 together with another exit",
               "for each state of codes 1 to 10, reached by its regular sequence, lp_state LP-11 for 1 to 10 "
               "cycles: CL_STOP at the next edge with stopstate 1 and every other output inactive (user decision "
               "D3). CL_HS_PRPR: LP-11 at the edge that samples CL_HS_PRPR (LP-00 sampled at one edge only). "
               "CL_HS_TERM with clk_active High from the entry: LP-11 sampled at the decision edges f + M - 2, "
               "f + M - 1 and f + M (those >= f; f the first edge with code 4 sampled): code 1 at the next edge, no code 5 when "
               "LP-11 is sampled at f + M - 2 or f + M - 1, and at f + M code 5 is shown and LP-11 ends CL_HS_CLK. "
               "CL_HS_CLK: LP-11 at the same edge as clk_active Low, and with clk_active High. CL_INIT: LP-11 for "
               "2 x 64 cycles with init_done Low: no exit", [33, 1]),
    "TC-011": ("tc_011", "every input combination in every state",
               "with en High, for each state of codes 0 to 10 and each combination of lp_state (4 values), "
               "clk_active (2) and init_done (2): the bench drives the state by its regular sequence, applies the "
               "combination at one edge, then for 3 edges, and checks the next state and the outputs against the "
               "model (SVA-005); in CL_HS_TERM each combination before and after the settle end; in CL_HS_PRPR the "
               "combination at the edge that samples CL_HS_PRPR. Every one of the 192 cases at least once at each "
               "of the two run-time values", [33, 1]),
    "TC-012": ("tc_012", "registered outputs: inputs changing inside a cycle",
               "the sequences of TC-004, TC-006, TC-007 and TC-008 with glitches on lp_state, clk_active and "
               "init_done: another value applied 1.0 ns after a rising edge and removed at 3.5 ns, or applied at "
               "2.5 ns and removed at 4.0 ns, so that the value sampled at the next rising edge is unchanged; every "
               "kind of glitch in every state: no output changes between rising edges (SVA-010, event-based: every "
               "change of an output at any time step is seen) and the FSM ignores what it does not sample "
               "(SVA-005). en and core_rst_n are not glitched here (en changing between edges is in TC-003)", [33]),
    "TC-013": ("tc_013", "random sequences against the reference model",
               "200000 cycles: line-state sequences drawn from the regular HS entry and exit, the ULPS entry and "
               "exit, the two aborts, LP-11 from any state and random values (20 percent), each value held 1 to "
               "300 cycles (3 or more in 80 percent); clk_active following the HS windows with random rise and "
               "fall times, plus random toggles (10 percent); en Low 20 times at random, cfg_clk_settle_cyc "
               "changed to a random one of 33, 1, 255, 0 while it is Low, init_done from the Block No. 6 model with "
               "a random lag of 0, 1 or 2 edges on its fall; core_rst_n asserted 5 times at random times between "
               "edges. Every property and the reference model check every edge; the seed comes from a plusarg of "
               "the bench", ALL4),
}
FUNC = list(TESTS)

# ---- properties of the checker on the ports: id -> what it checks ----
E2 = ("disabled for the pair of edges k, k + 1 when core_rst_n is Low at any time in (k, k + 1], an interval that "
      "SVA-001 owns; never disabled on en")
E2_TGL = ("a change of sts_abort_tgl at edge k + 1 with core_rst_n Low at any time in (k, k + 1] belongs to "
          "SVA-001 and is neither a change outside a window nor one of a pair")
PROPS = {
    "SVA-001": "reset: in the time step of every fall of core_rst_n (asynchronous assertion, Table 4-3) and at every "
               "rising edge while core_rst_n is Low, sts_state = 0 (CL_INIT), sts_abort_tgl = 0 (§4.10: "
               "phy_core_rst clears the source toggles; a pending change of the toggle is cancelled) and the "
               "inactive values: stopstate 0, rxclkactivehs 0, ulpsactivenot 1, ulpsclknot 1, hs_en 0, term_en 0, "
               "byteclk_en 0, whatever the other inputs are; it owns every interval (k, k + 1] in which core_rst_n "
               "is Low",
    "SVA-002": "codes and known values: at every rising edge, sts_state is one of the codes 0 to 10 of Table 6-3 "
               "(11 to 15 never appear) and no output is X or Z",
    "SVA-003": "outputs per state: at every rising edge, the seven outputs equal the row of "
               "reference_model.outputs_per_state for the code at sts_state (Table 4-4, its bullets, Figure 4-4)",
    "SVA-004": "legal arcs (no latency): from one rising edge k to the next, sts_state keeps its code or changes "
               "along an arc of reference_model.legal_arcs; sts_state changes to 0 from edge k to k + 1 only if the "
               "code at k is 0, or en was sampled Low at k, or core_rst_n was Low at some time in (k, k + 1]; " + E2,
    "SVA-005": "next state (one-edge model, total): at every rising edge k with core_rst_n sampled High, the code "
               "sampled at edge k + 1 equals reference_model.next_state applied to en, sts_state, lp_state, "
               "clk_active and init_done sampled at edge k, in the order of reference_model.priority (en sampled "
               "Low gives code 0 at k + 1, user decision D5), with the settle rule of SVA-006 in CL_HS_TERM (user "
               "decisions D1, D2, D3, D4, D9); " + E2,
    "SVA-006": "settle: f is the first edge of a visit of CL_HS_TERM at which code 4 is sampled, n(k) = k - f + 1 "
               "and M = max(cfg_clk_settle_cyc, 1). At an edge k with code 4, en and core_rst_n sampled High, no "
               "fall of core_rst_n before k + 1 and lp_state not LP-11, the code at k + 1 is 5 if and only if "
               "n(k) >= M and clk_active is sampled High at k, and 4 otherwise; with clk_active first sampled High "
               "at f + a and staying High, code 5 is first sampled at f + max(M, a + 1). Each visit counts from its "
               "own f (user decisions D1, D2); any other change from code 4 is to 1 on LP-11 or to 0 on en sampled "
               "Low (SVA-005)",
    "SVA-007": "enable (synchronous hold, user decision D5): when en is sampled Low at edge j with core_rst_n High: "
               "(a) the values sampled at edge j are those SVA-005 gives from edge j - 1; (b) at every edge m > j "
               "with en sampled Low at edge m - 1, sts_state is 0 and the seven outputs have their inactive values; "
               "(c) at each of those edges sts_abort_tgl equals its value at the edge before, except the one change "
               "that SVA-008 (a) places at edge j + 1 for an abort arc at edge j - 1 (user decision D7). An attempt "
               "started at edge j ends at a fall of core_rst_n, and SVA-001 then owns the interval (E2)",
    "SVA-008": "abort toggle (user decisions D6, D7): an abort arc is an edge j at which core_rst_n and en are "
               "sampled High, sts_state is 2 (CL_HS_RQST) and lp_state is LP-10; its window is the edges j + 1 and "
               "j + 2. (a) For every abort arc at edge j with core_rst_n High through edge j + 2, sts_abort_tgl "
               "changes at exactly one edge of the window, whatever en is sampled at j + 1 and j + 2; 'exactly one' "
               "is a count of the changes over the two edges, never written as ##[0:1] $changed, which lets a "
               "double change through. (b) After the release of core_rst_n it changes at no edge outside a window: "
               "not at a change from 7 to 10 (D6), not on LP-11 from 2 or 10, not in CL_WAIT, not when en falls or "
               "rises; " + E2_TGL + ". (c) A fall of core_rst_n ends every window, and SVA-001 then requires 0",
    "SVA-009": "toggle spacing (REQ-061): two changes of sts_abort_tgl after the release of core_rst_n lie in the "
               "windows of two different abort arcs j1 < j2, are at least 3 rising edges apart, and sts_state shows "
               "1 (CL_STOP) at an edge e with j1 + 1 < e < j2; only changes made while core_rst_n is High are "
               "compared: " + E2_TGL,
    "SVA-010": "registered outputs, event-based: the checker sees every change of an output at any time step, not "
               "only at rising edges; from the first rising edge on, an output changes only in the time step of a "
               "rising edge of core_clk or of a fall of core_rst_n; a change of en, lp_state, clk_active, init_done "
               "or cfg_clk_settle_cyc between two edges never changes an output before the next rising edge",
    "SVA-011": "clock indication: rxclkactivehs equals byteclk_en at every edge; rxclkactivehs is 0 at k and 1 at "
               "k + 1 only if code 4 and clk_active High are sampled at k; with sts_state 5 and clk_active sampled "
               "Low at edge k (en High, lp_state not LP-11), rxclkactivehs and byteclk_en are 0 and sts_state is 6 "
               "at edge k + 1 (§4.3: cl_rxclkactivehs falls one core_clk cycle later); " + E2,
    "SVA-012": "environment (faults of the bench, reported apart from the design): cfg_clk_settle_cyc changes only "
               "while en or core_rst_n is Low; en, init_done, lp_state, clk_active and cfg_clk_settle_cyc are known "
               "at every rising edge after the release of core_rst_n; no rule ties init_done to en (the oracle of "
               "user decision D4 is total)",
}

# ---- HAS v0.23 errata the decisions cite, in the wording planned at Gate 3a (lines of v0.22; the HAS is not
# edited here). LANDED: where HAS v0.23 made each one (lines of v0.23) and the phrases build() finds there ----
ERRATA = {
    1: "Figure 4-4: the settle counter (count from the entry, compare and saturation as in Table 3-2), the en input "
       "and the en and reset arc to CL_INIT, the byte-clock enable, and the abort note (the aborted ULPS entry sets "
       "no flag)",
    2: "§4.4: one sentence 'each exit takes effect at the next core_clk edge', and LP-11 precedence over every exit "
       "except in CL_INIT",
    3: "Table 4-3 (l.349) and Table 5-6 (l.1161): the lane FSM is held in CL_INIT from the next core_clk edge; "
       "core_rst_n is its only reset; the status toggle is not part of that hold",
    4: "l.1003 and Figure 5-8: init_done rises at the same edge as the Stop state or later",
    5: "§4.7 and Table 5-9, a new Table 9-1 item owned by this IP: Block No. 6 lowers cl_init_done (dl_init_done) by "
       "the first edge where the enable is sampled High again after a disable (and after force_rise)",
    6: "abort wording of §4.10 (l.888), Table 5-4 (l.1102), Table 5-6 (l.1167), Table 6-1 (l.1289) and Table 6-2 "
       "(l.1311, l.1318): 'aborted HS requests of the clock lane (CL_HS_RQST left on LP-10)', and one sentence that "
       "an HS request ended by LP-11 is not counted (the register generator may copy these descriptions into the "
       "records of cfg_status)",
    7: "'The outputs of Table 4-4 are registers'; the Figure 4-1 note on FSM states against Table 4-2 (l.324) and "
       "§4.10 (l.915)",
    8: "chapter 8: an IP-level PPI check of re-initialization (cl_stopstate stays 0 after cl_enable rises until "
       "LP-11 has lasted TINIT, l.825), and a structural or glitch item for the AFE enables and the PPI flags if the "
       "owner wants one",
}
SPEC_MD, FIG_FSM, FIG_SYNC = "doc/spec.md", "doc/figures/ftel_dphy_rx_cl_fsm.drawio", \
    "doc/figures/ftel_dphy_rx_sync_cells.drawio"
FIG_INIT = "doc/figures/ftel_dphy_rx_wave_init.json5"
LANDED = {
    1: ("Figure 4-4 (§4.4, l.517): the settle counter ('count + 1 >= clk_settle_cyc', the count stops at settle "
        "done), the arc 'en Low (No.6) or core_rst_n' from every state to CL_INIT, the byte-clock enable in CL_HS_CLK, "
        "and the note that only the aborted HS request is a status event and the aborted ULPS entry is not",
        {FIG_FSM: ["count + 1 >= clk_settle_cyc", "the count stops at settle done",
                   "en Low (No.6) or core_rst_n sends every state to CL_INIT", "byte-clock enable = 1",
                   "Only the aborted HS request (LP-10 in CL_HS_RQST) is a status event"]}),
    2: ("§4.4 (l.499-501): 'Each exit takes effect at the next core_clk edge after its condition is sampled', LP-11 "
        "takes precedence over every other exit except in CL_INIT, and 'The hold of a disabled lane in CL_INIT takes "
        "precedence over LP-11'",
        {SPEC_MD: ["Each exit takes effect at the next `core_clk` edge after its condition is sampled.",
                   "LP-11 takes precedence over every other exit",
                   "The hold of a disabled lane in CL_INIT takes precedence over LP-11"]}),
    3: ("Table 4-3 (§4.2, l.350, row cl_enable) and Table 5-6 (§5.4, l.1170, row en): the FSM is held in CL_INIT from "
        "the next core_clk edge, a hold and not a reset; core_rst_n is the only reset of the block and the status "
        "toggle keeps its value",
        {SPEC_MD: ["the clock lane from the next `core_clk` edge, a hold and not a reset, so its status toggle keeps "
                   "its value",
                   "Low holds the FSM in CL_INIT from the next `core_clk` edge, before every exit of Table 4-4. A hold, "
                   "not a reset: `core_rst_n` is the only reset of the block"]}),
    4: ("§5.1 (l.1010-1012, Initialization) and Figure 5-8: init_done rises at the same core_clk edge as the Stop "
        "state of the lanes or later",
        {SPEC_MD: ["it rises at the same `core_clk` edge as the Stop state of the lanes or later"],
         FIG_INIT: ["init_done rises with the Stop state or later"]}),
    5: ("§4.7 (l.828-832), Table 5-9 (§5.4, l.1235-1236, rows cl_init_done and dl_init_done) and the new item K9 of "
        "Table 9-1 (l.1718): Block No. 6 lowers cl_init_done (dl_init_done) by the first core_clk edge where the "
        "synchronized enable is sampled High after a disable (and after force_rise)",
        {SPEC_MD: ["is Low again by the first `core_clk` edge where the synchronized enable is sampled High",
                   "Low again by the first edge where `cl_en` is High after a disable", "| K9 |"]}),
    6: ("§4.10 (l.896), Table 5-4 (§5.3, l.1111), Table 5-6 (l.1176), Table 6-1 (l.1298) and Table 6-2 (l.1320, "
        "l.1327): the aborted HS requests of the clock lane, CL_HS_RQST left on LP-10; §4.4 (l.505-507): only that "
        "request is aborted, and an HS request that ends on LP-11 and an aborted ULPS entry are not counted; Table "
        "4-4 (l.488, l.493): 'status event' on the CL_HS_RQST row and 'no status event' on the CL_ULPS_RQST row",
        {SPEC_MD: ["aborted HS requests of the clock lane (CL_HS_RQST left on LP-10, §4.4)",
                   "only an HS request that leaves CL_HS_RQST on LP-10 is aborted",
                   "An HS request that ends on LP-11, and an aborted ULPS entry (CL_ULPS_RQST left on LP-01), are not "
                   "counted", "no status event"]}),
    7: ("§4.4 (l.503-504): 'The outputs of Table 4-4 are registers, so the AFE controls are glitch-free'; Figure 4-1 "
        "(§4.1, l.341): its labels no longer name the lane FSM states",
        {SPEC_MD: ["The outputs of Table 4-4 are registers, so the AFE controls are glitch-free."]}),
    8: ("chapter 8 (l.1691-1693): the item 'Re-initialization at the PPI' (after cl_enable rises again, also after a "
        "disable of a few core_clk cycles, cl_stopstate stays 0 until the clock lane has seen LP-11 for TINIT); the "
        "optional structural or glitch item for the AFE enables and the PPI flags was not added",
        {SPEC_MD: ["Re-initialization at the PPI: after `cl_enable` rises again, also after a disable of a few "
                   "`core_clk` cycles, `cl_stopstate` stays 0 until the clock lane has seen LP-11 for TINIT"]}),
}
LANDED_ABSENT = {7: {FIG_SYNC: ["fsm"]}}   # Figure 4-1: the FSM states are gone from its labels (case ignored)
# E10: the rows Phase 1 now flags as decided at Gate 3a, and the rows HAS v0.23 now states (a phrase of each)
E10_ROWS = ["REQ-446", "REQ-086", "REQ-088", "REQ-090", "REQ-091", "REQ-093", "REQ-094"]
E10_STATED = {"REQ-092": "no status event", "REQ-477": "CL_HS_RQST left on LP-10", "REQ-098": "shall be registers"}


def made(e):
    return f"erratum {e}, made in HAS {HAS_REV}: {LANDED[e][0]} (asked at Gate 3a: {ERRATA[e]})"


def opt(rule, pro, con, impact):
    return {"rule": rule, "for": pro, "against": con, "impact": impact}


# ---- decisions of Gate 3a (2026-12-05): the record the owner quotes to reviewers ----
DECISIONS = {
    "D1": {
        "open_point": "OP-1",
        "topic": "reaction latency of the FSM on init_done and on clk_active rising after the settle end",
        "question": "one core_clk cycle is stated for the line-state exits (§5.1: the clock-lane outputs are "
                    "registers in core_clk and follow the line state one cycle after the LP detection latency; "
                    "Appendix B, l.1762-1763: each FSM state adds 5 ns, a lane enters its HS_PRPR state 25-30 ns "
                    "and its HS_TERM state 30-35 ns after the start of LP-00) and for the loss of the clock (§4.3: "
                    "cl_rxclkactivehs falls one core_clk cycle later). No cycle count is written for the exit of "
                    "CL_INIT on init_done or for the exit of CL_HS_TERM when clk_active rises after the settle end "
                    "(§4.4: 'ends once the clock is active')",
        "options": {
            "A": opt("one edge on every exit: the FSM samples init_done or clk_active at edge k and shows the new "
                     "code at k + 1 (one reference model, SVA-005)",
                     "§4.4 (l.504) and §5.1 (l.999) end CL_HS_TERM and raise cl_rxclkactivehs 'once' the clock is "
                     "active; §4.7 makes the PPI init_done a registered AND (l.830) and §5.1 lets init_done follow "
                     "the INIT exit (l.1002-1003), which holds only for a one-edge exit",
                     "the init_done order rests on l.830, which the HAS marks as a proposal (warning sign, open "
                     "item K6)",
                     "a slower exit fails SVA-005 while SVA-004 passes; the failure stays in TC-002 or TC-005 and "
                     "is a defect of the RTL"),
            "NEW-1": opt("A, recorded as derived from the HAS instead of an open point, with a one-sentence "
                         "clarification of §4.4 queued for HAS v0.23",
                         "the same oracle as A with a better audit trail: the rows cite the HAS lines",
                         "the clarification is a new sentence of the HAS, so the record is not a pure restatement",
                         "as A; one erratum of §4.4 in HAS v0.23"),
            "NEW-2": opt("one edge on init_done, at most two edges on the rise of clk_active",
                         "keeps the init_done order of §4.7 and §5.1",
                         "it tolerates a register on the rising path only, which no HAS text motivates (the fall "
                         "stays at one cycle, §4.3), and needs a boundary case in the settle rule; withdrawn by its "
                         "author",
                         "a second latency rule in the model, SVA-006 and TC-005"),
            "B": opt("one edge where the text gives it, one more edge accepted on init_done and on the rise of "
                     "clk_active",
                     "accepts a one-edge and a two-edge design where the HAS writes no number",
                     "§4.7 (l.830) and §5.1 (l.1002-1003): a CL_INIT exit two edges after cl_init_done raises "
                     "cl_stopstate after the PPI init_done, and B passes it (false pass)",
                     "a second accepted latency in SVA-005; the PPI order left to the IP-level monitor"),
            "C": opt("no latency on these two exits: only the order of states (SVA-004) and the lower bound of the "
                     "settle",
                     "never fails a design for latency where the HAS writes no number",
                     "§4.4 (l.504) and §5.1 (l.999), 'once': an RTL whose settle compare must wrap an 8-bit counter "
                     "leaves CL_HS_TERM about 256 cycles after the clock is active, and C passes it (false pass, "
                     "the first burst lost)",
                     "latency left to the IP-level tests of chapter 8, late in the flow"),
        },
        "decision": "A: one edge on every exit. CL_INIT ends at the edge after the first edge where en and "
                    "init_done are both sampled High; CL_HS_TERM ends at the edge after clk_active is sampled High "
                    "once the settle count is reached (n(k) >= M, reference_model.settle_notation). Recorded as "
                    "derived from the HAS (NEW-1, the same oracle), not as an open point; the init_done order is "
                    "derived from a proposal of the HAS (l.830, warning sign, K6) and verified as written",
        "basis": "derived from the HAS; the init_done order derived from a proposal of the HAS, verified as written",
        "votes": "A: the 3a author and critics A, B, C and D (5 of 5)",
        "rests_on": ["l.504 (§4.4: CL_HS_TERM ends once the clock is active)",
                     "l.999 (§5.1: cl_rxclkactivehs rises once the clock is active)",
                     "l.416 (§4.3: cl_rxclkactivehs falls one core_clk cycle later)",
                     "l.1762-1763 (Appendix B: each FSM state adds 5 ns)",
                     "l.826-831 (§4.7: init_done the registered AND, warning sign, K6)",
                     "l.1002-1003 (§5.1: init_done follows the INIT exit)"],
        "summary": "one edge on every exit, derived from the HAS: CL_INIT ends at the edge after the first edge where "
                   "en and init_done are both sampled High, CL_HS_TERM at the edge after clk_active is sampled High "
                   "once n(k) >= M (the init_done order derived from a proposal of §4.7, verified as written)",
        "explanation": "The HAS ends CL_HS_TERM and raises cl_rxclkactivehs 'once' the clock is active (§4.4, "
                       "§5.1), counts one 5 ns cycle per FSM state (Appendix B) and gives the clock-loss exit one "
                       "core_clk cycle (§4.3). For CL_INIT, §4.7 makes the PPI init_done a registered AND and §5.1 "
                       "says init_done follows the INIT exit, which holds only if CL_STOP comes one edge after "
                       "cl_init_done; that rule of §4.7 is still marked as a proposal and is verified as written. "
                       "One edge on every exit is therefore the reading of the HAS, not an added constraint.",
        "has_v0_23": [2, 4],
    },
    "D2": {
        "open_point": "OP-3",
        "topic": "length of CL_HS_TERM when the clock is active at the settle end",
        "question": "§4.4: 'CL_HS_TERM lasts at least clk_settle_cyc cycles and ends once the clock is active'; "
                    "Table 3-2: clk_settle_cyc is the 'Length of CL_HS_TERM in cycles'; Table 6-2: 'core_clk cycles "
                    "of CL_HS_TERM'; Appendix B: CL_HS_TERM 'lasts 33 cycles' for 33; Figure 4-4 draws a counter "
                    "from 0 compared '= clk_settle_cyc', which read cycle by cycle gives one cycle more; for 0 the "
                    "oracle of Gate 2 is 'at least 0 cycles and ends once the clock is active', and a state lasts "
                    "at least one cycle",
        "options": {
            "A": opt("exact: with M = max(N, 1), code 5 at k + 1 if and only if n(k) >= M and clk_active is sampled "
                     "High at k; M cycles when the clock is active from the entry (33 for 33, 1 for 0 and 1)",
                     "Table 3-2 (l.291), Table 6-2 (l.1296) and Table B-1 (l.1770) give the number, and the data "
                     "lane uses the same convention (l.565-566, l.1769)",
                     "Figure 4-4 read cycle by cycle gives one cycle more",
                     "an RTL at N + 1 fails REQ-100; Figure 4-4 is corrected in HAS v0.23"),
            "B": opt("exact N + 1: code 5 first when n(k) >= N + 1",
                     "matches Figure 4-4 read cycle by cycle",
                     "l.291, l.1296 and l.1770 state N cycles: an RTL that keeps CL_HS_TERM exactly 33 cycles at 33 "
                     "fails (false fail)",
                     "the three normative tables would contradict the oracle"),
            "C": opt("bound: not before n(k) >= M, not later than the first n(k) >= N + 1 with the clock active; "
                     "the measured length logged",
                     "passes both readings",
                     "the same lines: a CL_HS_TERM of 34 cycles at 33 passes (false pass)",
                     "the length is never checked exactly and the centre of TCLK-SETTLE is not held"),
            "C as fallback": opt("A now, C if the RTL fails A after Gate 5",
                                 "keeps a way out if the RTL differs",
                                 "the flow forbids changing the oracle to fit the RTL after the RTL is seen",
                                 "dropped"),
        },
        "decision": "A: CL_HS_TERM lasts exactly M = max(N, 1) cycles when the clock is active from the entry; with "
                    "clk_active first sampled High at f + a and staying High, code 5 is first sampled at "
                    "f + max(M, a + 1). Recorded as fixed by the HAS; no fallback oracle is kept",
        "basis": "fixed by the HAS",
        "votes": "A: the 3a author and critics A, B, C and D (5 of 5); 'C as fallback' dropped by all",
        "rests_on": ["l.291 (Table 3-2: length of CL_HS_TERM in cycles)",
                     "l.1296 (Table 6-2: core_clk cycles of CL_HS_TERM)",
                     "l.1770 (Table B-1: CL_HS_TERM lasts 33 cycles, ends 195-200 ns after LP-00)",
                     "l.565-566 (§4.5: the data lane settle, the same convention)",
                     "l.1769 (Table B-1: THS-SETTLE of the data lane)"],
        "summary": "CL_HS_TERM lasts exactly M = max(cfg_clk_settle_cyc, 1) cycles when the clock is active from the "
                   "entry, fixed by the HAS; code 5 first at f + max(M, a + 1) with clk_active first sampled High at "
                   "f + a and staying High; no fallback oracle",
        "explanation": "Table 3-2 and Table 6-2 define clk_settle_cyc as the number of core_clk cycles of "
                       "CL_HS_TERM, and Appendix B derives the default 33 from it: entry at 30-35 ns plus 33 cycles "
                       "ends at 195-200 ns, the centre of TCLK-SETTLE. The data lane uses the same convention (§4.5, "
                       "Appendix B). Figure 4-4, read cycle by cycle, contradicts §4.4 and is a sketch corrected in "
                       "HAS v0.23; no fallback oracle is kept, because the oracle may not be changed after the RTL "
                       "is seen.",
        "has_v0_23": [1],
    },
    "D3": {
        "open_point": "OP-6",
        "topic": "LP-11 at the same edge as another exit",
        "question": "the bullet 'Every state except CL_INIT goes to CL_STOP on LP-11' (§4.4, l.498) has no "
                    "exception for the clock lane, while the data lane writes its exceptions (§4.5); the case is "
                    "LP-11 sampled at the edge that also ends CL_HS_PRPR, ends the settle with the clock active in "
                    "CL_HS_TERM, or sees the clock lost in CL_HS_CLK",
        "options": {
            "A": opt("LP-11 first: CL_STOP at the next edge from every state but CL_INIT",
                     "l.498 is unconditional, §5.1 (l.990-992) makes the outputs follow the line one cycle later, "
                     "and the data lane writes every exception explicitly (l.545-551)",
                     "no HAS line against it was raised",
                     "LP-11 wins in the reference model; TC-010 checks it at the decision edges"),
            "NEW-1": opt("A, recorded as fixed by the HAS (not an open point)",
                         "the same oracle as A, with the rows citing l.498 and l.990-992",
                         "none beyond A",
                         "as A"),
            "B": opt("the row's own exit first (CL_HS_TERM, CL_HS_CLK or CL_HS_END), CL_STOP one edge later",
                     "the row exit is the event the state waits for",
                     "l.498: an RTL that follows the text fails (false fail); LP-11 at the settle end with the clock "
                     "active gives one cycle of CL_HS_CLK, a 5 ns pulse on rxclkactivehs and byteclk_en",
                     "the contract would contradict l.498"),
            "NEW-2": opt("either order accepted",
                         "never fails a design on the order",
                         "l.498: the path 4, 5, 6, 1 with a 5 ns pulse on rxclkactivehs and byteclk_en while LP-11 "
                         "is on the line passes (false pass)",
                         "the order is never checked"),
        },
        "decision": "A: LP-11 sampled in any state but CL_INIT gives CL_STOP at the next edge, before every other "
                    "exit of that edge; recorded as fixed by the HAS",
        "basis": "fixed by the HAS",
        "votes": "A: the 3a author and critics A, B, C and D (5 of 5)",
        "rests_on": ["l.498 (§4.4: every state except CL_INIT goes to CL_STOP on LP-11)",
                     "l.990-992 (§5.1: the clock-lane outputs follow the line state one cycle later)",
                     "l.545-551 (§4.5: the data lane writes each exception explicitly)",
                     "Figure 4-4 note"],
        "summary": "LP-11 sampled in any state but CL_INIT gives CL_STOP at the next edge before every other exit, "
                   "fixed by the HAS",
        "explanation": "§4.4 says every state except CL_INIT goes to CL_STOP on LP-11, with no other exception, and "
                       "§5.1 makes the clock-lane outputs follow the line state one cycle after detection. The data "
                       "lane (§4.5) writes each exception explicitly; the clock lane writes none. So LP-11 wins at "
                       "every edge, including the edge that would end CL_HS_PRPR or the settle time, or see the clock "
                       "lost.",
        "has_v0_23": [2],
    },
    "D4": {
        "open_point": "OP-2",
        "topic": "en and init_done together: CL_INIT left on the level of init_done",
        "question": "Table 5-6 gives init_done as a level ('The clock lane has seen LP-11 for tinit_cyc: ends "
                    "CL_INIT', l.1162) and en Low 'holds the FSM in CL_INIT' (l.1161); §4.7 restarts the LP-11 "
                    "count of Block No. 6 on a lane reset, so init_done should be Low when en rises, but the HAS "
                    "does not say what Block No. 2 does when init_done is still High at the edge where en is High "
                    "again (a short disable, a Block No. 6 that lowers init_done late); an enable may change at any "
                    "time (l.328, l.863) and no minimum Low width is given",
        "options": {
            "A": opt("level, as first drafted: CL_STOP at the first edge where en and init_done are both sampled "
                     "High, the follow-up sent to K6",
                     "the port as written (l.1162)",
                     "the case it names (a one-cycle en Low from a running state) was not stimulated, and K6 "
                     "belongs to the CSI team (l.1702) while cl_init_done is internal (l.1226)",
                     "replaced by NEW-2, the same oracle with the cases and the routing corrected"),
            "B": opt("outside the legal stimulus: init_done never High across a rise of en, nothing checked there",
                     "avoids judging a case the HAS leaves to Block No. 6",
                     "l.1161: without the case 'init_done High while en Low', a design whose CL_INIT exit ignores "
                     "en passes (false pass)",
                     "the priority of en over init_done goes unchecked"),
            "C": opt("rise: CL_INIT ends only on a rise of init_done sampled while en is High",
                     "never leaves CL_INIT on a stale report",
                     "l.1162 and l.502 make init_done a level: the direct level design fails (false fail)",
                     "the contract would add a rule the HAS lacks"),
            "NEW-1": opt("assume and guarantee with Block No. 6: init_done is Low at the first edge where en is "
                         "sampled High after being Low (assumed here, guaranteed by Block No. 6); the stale case is "
                         "not stimulated",
                         "puts the duty where §4.7 puts the count (l.825-829, l.1226) and invents no behaviour of "
                         "Block No. 2",
                         "the response of Block No. 2 to a stale report stays unknown, and the contract would rest "
                         "on a rule of Block No. 6 the HAS does not yet contain",
                         "SVA-012 keeps the init_done clause as an assumption; a stale report shows only at IP "
                         "level"),
            "NEW-2": opt("A corrected: level oracle, total; TC-002 gains the stale and the falling cases and a one- "
                         "and two-cycle en Low from running states; the init_done clause of SVA-012 is deleted; the "
                         "follow-up is a new Table 9-1 item owned by this IP",
                         "takes its oracle only from the lines of Block No. 2 (l.1161, l.1162, l.502, Figure 4-4) "
                         "and checks strictly more; the case is reachable in a system that meets the HAS (l.328, "
                         "l.863)",
                         "a defensive design that waits for a fresh rise of init_done fails, although it departs "
                         "from l.1162",
                         "six new cases in TC-002, a lag of 0 to 2 edges in the bench model of Block No. 6, one "
                         "erratum owned by this IP (§4.7, Table 5-9)"),
        },
        "decision": "NEW-2: level oracle. CL_INIT ends at the edge after the first edge where en and init_done are "
                    "both sampled High, also when init_done stayed High through a short disable; en sampled Low "
                    "always wins. The init_done clause of SVA-012 is deleted (the oracle is total). The follow-up "
                    "(Block No. 6 lowers cl_init_done in time after a lane reset; the same for dl_init_done against "
                    "dl_en and force_rise) is a new Table 9-1 item owned by this IP, not K6. The hardware owner "
                    "decided on 2026-12-05 not to ask the CSI team for a minimum cl_enable Low width (C14): no "
                    "question to the CSI team; the oracle does not depend on it",
        "basis": "decision",
        "votes": "NEW-2: the 3a author and critics A and B; NEW-1: critics C and D, both marking NEW-2 acceptable "
                 "(consensus: every agent marks NEW-2 acceptable)",
        "rests_on": ["l.1161 (Table 5-6: en Low holds the FSM in CL_INIT)",
                     "l.1162 (Table 5-6: init_done ends CL_INIT)",
                     "l.502 (§4.4: CL_INIT ends when Block No. 6 reports LP-11 for tinit_cyc)",
                     "Figure 4-4 (one arc on init done)", "Figure 5-8 (initialization)",
                     "l.825-829 (§4.7: the count restarts on a lane reset)",
                     "l.1223-1227 (Table 5-9: cl_en, cl_init_done)",
                     "l.328 (§4.1: synchronized lane enables)",
                     "l.863 (§4.9: an enable may change at any time)",
                     "l.1702 (Table 9-1: K6 belongs to the CSI team)"],
        "summary": "init_done is a level: CL_INIT ends at the edge after the first edge where en and init_done are "
                   "both sampled High, also after a short disable during which init_done stayed High; en sampled Low "
                   "always wins; no question to the CSI team on a minimum cl_enable Low width",
        "explanation": "Table 5-6 and §4.4 make init_done the level report that ends CL_INIT, so Block No. 2 is "
                       "checked against that port in every case: it leaves CL_INIT at the first edge where en and "
                       "init_done are both sampled High, also after a short disable during which init_done stayed "
                       "High, and en Low always wins. The HAS lets an enable change at any time (§4.1, §4.9) with no "
                       "minimum Low width, so the case is reachable, and since the oracle does not depend on such a "
                       "width the CSI team is not asked for one. That init_done is Low again after a disable is a "
                       "duty of Block No. 6 (§4.7: the count restarts on a lane reset; Table 5-9), added to the HAS "
                       "as an open item owned by this IP and checked with Block No. 6, not as K6, which belongs to "
                       "the CSI team.",
        "has_v0_23": [5, 8],
    },
    "D5": {
        "open_point": "OP-7",
        "topic": "en Low: synchronous hold or asynchronous clear",
        "question": "Table 5-6: 'Low holds the FSM in CL_INIT' (l.1161); Table 4-3: 'lane FSM held in reset' "
                    "(l.349); neither says whether the hold acts at the next rising edge or at once. en is a "
                    "core_clk register of Block No. 6 (Table 5-9, l.1223), so a synchronous hold acts one full "
                    "cycle later than an asynchronous clear (the first draft said that both act right after a clock "
                    "edge, which is wrong)",
        "options": {
            "A": opt("synchronous only: CL_INIT and the inactive outputs at the edge after the first edge that "
                     "samples en Low, never between edges; core_rst_n the only asynchronous input",
                     "Part 4 of the unit specification puts all the logic on core_clk with core_rst_n as its reset, "
                     "the approved inspection clock_edges rejects an always_ff sensitive to en, and the HAS writes "
                     "'asynchronous' or 'at once' where it wants it (l.321, 328, 348, 402, 908)",
                     "the one-edge latency itself is not written in the HAS",
                     "SVA-005 total with en in the model; SVA-007 and SVA-010 lose the en exception; the latency "
                     "recorded as a decision"),
            "B": opt("both, as first drafted: also accepted from the fall of en",
                     "accepts either design",
                     "an asynchronous-clear RTL passes SVA-007 and SVA-010 but fails SVA-005 and clock_edges (a "
                     "mixed record), and without a structural check o_term_en = reg & i_en passes against "
                     "l.500-501 (false pass)",
                     "replaced"),
            "C": opt("asynchronous only",
                     "the outputs go inactive at once",
                     "Part 4 of the unit specification: every synchronous design fails (false fail)",
                     "would contradict the approved inspection"),
            "NEW-1": opt("synchronous, one or two edges",
                         "the HAS gives no latency for the hold",
                         "the same cl_en register gates Block No. 7 (l.1223): after a one-cycle disable from "
                         "CL_HS_CLK a two-edge design still shows code 5 when Block No. 7 no longer gates, so the "
                         "PPI shows stale outputs for a cycle (false pass); with D7 the toggle change of a late hold "
                         "falls outside every window (false fail)",
                         "two accepted latencies in the model"),
        },
        "decision": "A: synchronous hold. CL_INIT and the inactive outputs at the edge after the first edge that "
                    "samples en Low; core_rst_n is the only asynchronous input. The one-edge latency is derived: "
                    "the same cl_en register gates the PPI outputs in Block No. 7, so a later hold would show stale "
                    "outputs at the PPI after a one-cycle disable; it is also recorded as a decision",
        "basis": "decision; the one-edge latency derived from the HAS",
        "votes": "A: the 3a author and critics A, B, C and D (5 of 5)",
        "rests_on": ["unit specification Part 4: all the logic of the block runs on core_clk and is reset by "
                     "core_rst_n",
                     "RD-20 inspection clock_edges (approved for this unit)",
                     "l.321, l.328 (§4.1, Table 4-2), l.348 (§4.2), l.402 (§4.3), l.908 (§4.10): explicit "
                     "asynchronous wording where the HAS wants it",
                     "l.1223 (Table 5-9: one cl_en register for Blocks No. 2 and 7)",
                     "l.349 (Table 4-3: lane FSM held in reset)",
                     "l.825-826 (§4.7: after enable a lane ignores the line until initialized)",
                     "l.860 (§4.9: the inactive value of every output of a disabled lane)"],
        "summary": "en Low is a synchronous hold: CL_INIT and the inactive outputs at the edge after the first edge "
                   "that samples en Low; core_rst_n is the only asynchronous input",
        "explanation": "The block's only reset is core_rst_n (unit specification Part 4; Table 5-6), en is a "
                       "core_clk register of Block No. 6 (Table 5-9), and the HAS names asynchronous actions "
                       "explicitly where it wants them (Table 4-2, Table 4-3); for the lane FSM it only says "
                       "'holds'. So the hold is synchronous: CL_INIT and the inactive outputs at the edge after the "
                       "first edge that samples en Low. The one-edge latency follows from the same cl_en register "
                       "gating the PPI outputs in Block No. 7 (§4.9): a later hold would show stale outputs at the "
                       "PPI for a cycle after a one-cycle disable, against Table 4-3 and §4.7.",
        "has_v0_23": [1, 3],
    },
    "D6": {
        "open_point": "OP-4",
        "topic": "which aborts invert sts_abort_tgl",
        "question": "Table 4-4 gives the status flag only on the row CL_HS_RQST (LP-10 to CL_WAIT, 'aborted "
                    "request: status flag, no PPI error', l.487), and Table 2-1 says 'No.2: aborted HS request, "
                    "status only (No.8)' (l.232); §4.10 (l.888), Table 5-4 (l.1102), Table 5-6 (l.1167), Table 6-1 "
                    "(l.1289) and Table 6-2 (l.1311, l.1318) say 'aborted clock-lane request(s)', which could also "
                    "cover the aborted ULPS entry (CL_ULPS_RQST left on LP-01, 'aborted entry', l.492)",
        "options": {
            "A": opt("the aborted HS request only (CL_HS_RQST left on LP-10); the aborted ULPS entry and an HS "
                     "request ended by LP-11 do not invert it",
                     "the two places that say what is flagged (l.487 against l.492, l.232, Figure 2-2) name the HS "
                     "request only, and no abort is a D-PHY error reported at the PPI (Appendix A, l.1733)",
                     "the generic wording of §4.10, Tables 5-4, 5-6, 6-1 and 6-2 stays loose until HAS v0.23",
                     "TC-009 checks no change on the aborted ULPS entry; the wording is made exact in HAS v0.23"),
            "B": opt("both aborts",
                     "matches the generic wording 'aborted clock-lane request'",
                     "l.492 and l.232: an RTL that follows Table 4-4 and Table 2-1 literally fails (false fail)",
                     "the contract would contradict Table 4-4"),
            "C": opt("the aborted HS request checked, the aborted ULPS entry left unchecked",
                     "never fails a design on the ambiguity",
                     "a double toggle on an aborted ULPS entry passes and Block No. 8 counts it twice (false pass)",
                     "CNT_CL_ABORT unchecked on the ULPS path"),
            "NEW-1": opt("either, but one rule for every aborted ULPS entry, reported for the owner to rule on",
                         "catches an erratic design",
                         "the intent would be decided after the RTL is seen, which the flow forbids; a design that "
                         "is consistently wrong passes",
                         "the most bench logic of all options"),
        },
        "decision": "A: only the aborted HS request (CL_HS_RQST left on LP-10) inverts sts_abort_tgl; the aborted "
                    "ULPS entry and an HS request ended by LP-11 do not. Recorded as a decision quoting the planned "
                    "HAS v0.23 wording 'aborted HS requests of the clock lane (CL_HS_RQST left on LP-10)'",
        "basis": "decision",
        "votes": "A: the 3a author and critics A, B, C and D (5 of 5)",
        "rests_on": ["l.487 (Table 4-4: CL_HS_RQST, LP-10 to CL_WAIT, status flag)",
                     "l.492 (Table 4-4: CL_ULPS_RQST, LP-01 to CL_WAIT, aborted entry, no flag)",
                     "l.232 (Table 2-1: aborted HS request, status only)", "Figure 2-2", "Figure 4-4 note",
                     "l.1733 (Appendix A: no abort is a D-PHY error reported to the protocol)"],
        "summary": "only the aborted HS request (CL_HS_RQST left on LP-10) inverts sts_abort_tgl; the aborted ULPS "
                   "entry and an HS request ended by LP-11 do not",
        "explanation": "Table 4-4 attaches the status flag only to the CL_HS_RQST row (LP-10 to CL_WAIT); the "
                       "CL_ULPS_RQST row calls its LP-01 exit an 'aborted entry' and sets no flag, and Table 2-1 and "
                       "Figure 2-2 list the clock-lane error detection as 'aborted HS request, status only'. An HS "
                       "request ended by LP-11 is no abort either, and no abort is a D-PHY error reported at the PPI "
                       "(Appendix A). The generic 'aborted clock-lane request' of §4.10, Table 5-4, Table 5-6 and "
                       "chapter 6 is made exact in HAS v0.23 as 'aborted HS requests of the clock lane (CL_HS_RQST "
                       "left on LP-10)'.",
        "has_v0_23": [1, 6],
    },
    "D7": {
        "open_point": "OP-5",
        "topic": "cycle of the inversion of sts_abort_tgl",
        "question": "§4.1: 'a one-cycle event inverts a flip-flop in the source clock' (l.333); §5.4: a status "
                    "toggle 'inverts at each event' (l.1125); Table 4-2 (l.324) carries the toggles to Block No. 8; "
                    "none gives a cycle relative to the change of state to CL_WAIT, and §4.10 counts every change "
                    "(l.893-906)",
        "options": {
            "A": opt("the toggle changes at the same edge as the change of sts_state from 2 to 10",
                     "the simplest timing to check",
                     "l.333, l.1125 and l.324 give no cycle: a design that inverts one edge later from a registered "
                     "event fails at every abort (false fail)",
                     "the only remedies would change the oracle after the RTL is seen"),
            "B": opt("at that edge or the next one, as first drafted",
                     "accepts both timings",
                     "as encoded, SVA-009 and SVA-007 were written for A: a design one edge late fails SVA-009 forty "
                     "times in TC-007 (false fail)",
                     "replaced by NEW-1"),
            "NEW-1": opt("anchored on the abort arc computed from the sampled inputs: exactly one change at the first "
                         "or the second edge after it, whatever en does after it, none elsewhere; a fall of "
                         "core_rst_n clears the toggle and cancels a pending change",
                         "§4.1 and §5.4 define the toggle by count and spacing, and §4.10 counts every change (a "
                         "disable does not clear the clock-lane toggle, l.897-906); the check does not depend on how "
                         "the RTL times the toggle",
                         "a design whose delay varies between arcs at the minimum spacing fails REQ-061, which is a "
                         "true defect",
                         "SVA-007, SVA-008, SVA-009 and the reference model rewritten; coverage of en and reset "
                         "inside the window"),
        },
        "decision": "NEW-1 with one rule: for every abort arc sampled at edge j (code 2, LP-10, en and core_rst_n "
                    "High), sts_abort_tgl changes exactly once, at j + 1 or j + 2, whatever en does after j; it "
                    "changes at no other edge; en Low neither causes nor cancels a change; a fall of core_rst_n "
                    "clears it at once and cancels a pending change. 'Exactly once' is a count of changes over the "
                    "two-edge window, never ##[0:1] $changed. SVA-009 measures CL_STOP between the arcs. The "
                    "reference model keeps an expected value E: for an arc at j it accepts E or not E at j + 1, "
                    "requires not E at j + 2, then E = not E; E at every other edge",
        "basis": "decision",
        "votes": "NEW-1: the 3a author and critics A, B, C and D (5 of 5)",
        "rests_on": ["l.333 (§4.1: a one-cycle event inverts a flip-flop in the source clock)",
                     "l.1125 (§5.4: a status toggle inverts at each event)",
                     "l.324 (§4.1, Table 4-2: status toggles to Block No. 8, no cycle given)",
                     "l.893-906 (§4.10: every event counted; a disable does not clear the clock-lane toggle)"],
        "summary": "for every abort arc sampled at edge j, sts_abort_tgl changes exactly once, at j + 1 or j + 2, and "
                   "at no other edge; en Low neither causes nor cancels a change; a fall of core_rst_n clears it and "
                   "cancels a pending change",
        "explanation": "The HAS defines the abort toggle by count and spacing, not by cycle (§4.1, §5.4), and Block "
                       "No. 8 counts every change whatever its cycle (§4.10). The contract checks exactly one "
                       "inversion at the first or the second edge after each abort arc computed from the sampled "
                       "inputs, also when the lane is disabled in that window (§4.10: a disable does not clear the "
                       "clock-lane toggle), and none elsewhere; a reset clears it and cancels a pending change. This "
                       "is everything the HAS defines and Block No. 8 can observe, without depending on how the RTL "
                       "times the toggle.",
        "has_v0_23": [],
    },
    "D8": {
        "open_point": "OP-8",
        "topic": "structural check of registered outputs (outputs_registered)",
        "question": "REQ-098: 'The outputs are registers, so the AFE controls are glitch-free' (§4.4, l.499-501, "
                    "the outputs of Table 4-4); §4.1 and §5.4 make the status toggle a flip-flop (l.333, l.1125); "
                    "for o_sts_state the HAS demands no register (the convention of §5.4, l.1118-1121, 'through "
                    "combinational logic or not'; Block No. 8 reads it without a synchronizer, l.915). The shared "
                    "check of RD-20 reports one row per output port of the top, o_sts_state included, and plants "
                    "its positive control only on an output written as assign port = reg_x; zero-delay simulation "
                    "cannot tell a register from a decode of registers",
        "options": {
            "A": opt("outputs_registered on REQ-098 for every output port",
                     "RD-20 allows it where the HAS demands registered outputs",
                     "the HAS is silent on o_sts_state (l.1118-1121, l.915): an o_sts_state built as a decode, "
                     "which meets the HAS, fails REQ-098 with no waiver route (false fail)",
                     "a failure that needs a change of scope after the result is known"),
            "B": opt("no structural check: REQ-098 by SVA-010 and lint only",
                     "no kit change and no RTL style assumed",
                     "l.500-501 and l.432-434: o_term_en or o_byteclk_en decoded from the state code passes SVA-010 "
                     "and lint in zero-delay simulation (false pass), and the byte-clock enable feeds a "
                     "synchronizer that is cleared at once (l.321)",
                     "the sentence of the HAS is never checked"),
            "C": opt("A, with a failure on o_sts_state excused in advance",
                     "the scope is recorded before any result",
                     "the tools have no path to record the exemption (records only through the import)",
                     "a FAIL of REQ-098 that cannot be signed"),
            "NEW-1": opt("a script of the unit checks exactly the demanded ports: the seven outputs of Table 4-4 "
                         "under REQ-098 and o_sts_abort_tgl under REQ-446, with its own positive control; "
                         "o_sts_state not verified",
                         "uses the unit_script mechanism the kit already has; no kit change",
                         "a check that other core units need too (dl_ctrl has the same split) is written once per "
                         "unit",
                         "a script under src/verification/ with its selftest and control before Phase 5"),
            "NEW-2": opt("per-port scope in the shared inspect_rtl.py: REQ-098 on the seven outputs of Table 4-4, "
                         "REQ-446 on o_sts_abort_tgl, o_sts_state not verified with its reason",
                         "the same scope as NEW-1, once for every core unit, and the defect of the positive control "
                         "of the kit is fixed with it",
                         "a kit change: its own plan, a LOCK entry, selftests, toy_e2e and the re-approval of RD-20 "
                         "before Phase 5",
                         "unit.json gets a per-port key (registered_ports in work/unit_draft.json)"),
        },
        "decision": "NEW-2: per-port scope in the shared inspect_rtl.py. REQ-098 on the seven outputs of Table 4-4 "
                    "(o_stopstate, o_ulpsactivenot, o_ulpsclknot, o_rxclkactivehs, o_hs_en, o_term_en, "
                    "o_byteclk_en); REQ-446 on o_sts_abort_tgl; o_sts_state not verified, with its reason. The kit "
                    "change gets its own plan, approved by the owner, and lands before Phase 5 of cl_ctrl; it "
                    "carries a positive control planted on a named port, independent of the RTL style, and requires "
                    "a reg_-named driver to be written in an always_ff, or drops the naming dependency. Fallback, "
                    "accepted by all: NEW-1 (a script of the unit with the same scope and the acceptance rule recorded in "
                    "decisions.D8.acceptance_rule) "
                    "if the kit change is refused or cannot land before Phase 5",
        "acceptance_rule": "a named port passes if it is written by a non-blocking assignment in an always_ff of its "
                           "module, labelled or not; or it is assigned from a bare identifier, with a constant bit "
                           "or part select or none, that is itself written that way; or it is connected by name to a "
                           "child output that passes by the same rule. Anything else fails, and the row quotes the "
                           "expression. Positive control: in a copy of the top held in memory, one named port is "
                           "routed through a new internal signal and driven with its inverse; the check must fail on "
                           "that port, and if it cannot plant the control it reports a failing row, never a silent "
                           "pass",
        "kit_change": "the kit change is implemented in verification/flow/inspect_rtl.py and not yet committed. It "
                      "reads inspection.registered_ports {REQ: [ports]} under that name and place, the key of "
                      "work/unit_draft.json (no longer provisional); for each named port it gives one driver row by "
                      "the acceptance rule; it adds a row that requires every output left out of every list to be "
                      "named in not_verified of a requirement that uses the check; a malformed key exits 2. The "
                      "positive control is planted on the first named port that passes before the plant and is "
                      "caught only by the row of that port; when it cannot plant, the row is not caught and the run "
                      "exits 1. Its selftest is part of L0-flow-selftest, it has a single LOCK entry, and RULE_DELTA "
                      "RD-20 0.8 was approved by the hardware owner with the plan on 2026-12-05. Gate: Phase 5 of "
                      "cl_ctrl runs only with this change landed in the kit; otherwise unit.json switches to NEW-1 "
                      "before Phase 5",
        "basis": "decision",
        "votes": "NEW-2: the 3a author and critics A, B and C; critic D: NEW-1 now and NEW-2 later, marking NEW-2 "
                 "acceptable; NEW-1 accepted by all as the fallback",
        "rests_on": ["l.499-501 (§4.4: the outputs are registers, the AFE controls glitch-free)",
                     "l.432-434 (§4.3: cl_hs_en and cl_term_en pass to the AFE without a further register)",
                     "l.990-991 (§5.1: the clock-lane outputs are registers in core_clk)",
                     "l.321 (§4.1, Table 4-2: the byte-clock synchronizer is cleared at once when the enable falls)",
                     "l.333 (§4.1: the toggle is a flip-flop)", "l.1125 (§5.4: a status toggle)",
                     "l.1118-1121 (§5.4: the clock of a signal, through combinational logic or not)",
                     "l.915 (§4.10: Block No. 8 reads the FSM states without a synchronizer)",
                     "RD-20: outputs_registered only where the HAS demands registered outputs"],
        "summary": "outputs_registered per port: the seven outputs of Table 4-4 under REQ-098, o_sts_abort_tgl under "
                   "REQ-446; o_sts_state not inspected (the HAS demands no register there)",
        "explanation": "The HAS demands registers for the seven outputs of Table 4-4 (§4.4, restated in §4.3 and "
                       "§5.1) and a flip-flop for the status toggle (§4.1, §5.4); it says nothing structural about "
                       "sts_state, which Block No. 8 reads synchronously (§4.10). Zero-delay simulation cannot tell "
                       "a register from a decode of registers, so the inspection checks a register driver on exactly "
                       "those eight ports and lists o_sts_state as not verified with that reason. This matters on "
                       "the clock path because the byte-clock enable feeds a synchronizer that is cleared at once "
                       "(Table 4-2).",
        "has_v0_23": [7, 8],
    },
    "D9": {
        "open_point": "new",
        "topic": "line states a row of Table 4-4 does not list",
        "question": "Table 4-4 lists the exits of each state in its 'Exit condition' column, and its 'Line state' "
                    "column (l.488-490) names what the line shows; the first draft read a line state that no row "
                    "lists (LP-01 or LP-10 in CL_HS_PRPR and CL_HS_TERM, LP-00, LP-01 or LP-10 in CL_HS_CLK, any "
                    "but LP-11 in CL_HS_END, LP-01 in CL_ULPS, LP-00 or LP-01 in CL_ULPS_EXIT) as no exit, and "
                    "recorded that reading in some rows only",
        "options": {
            "no exit": opt("a line state a row does not list keeps the state; only LP-11 (§4.4) and en Low or reset "
                           "end a visit early",
                           "the HAS writes 'other' where it means a catch-all exit (Table 4-5, l.529, 533, 537, "
                           "550), and the clock-lane rows and Figure 4-4 write none",
                           "a robustness question stays with the owner: CL_HS_END has no way back to CL_HS_CLK when "
                           "the clock resumes",
                           "recorded in every row that uses it; TC-006, TC-008 and TC-011 check it"),
            "condition": opt("the 'Line state' column is a condition: another line state leads to CL_WAIT or an "
                             "error",
                             "an unexpected line state would be reported",
                             "Table 4-4, Figure 4-4 and the legal arcs give no such target: any invented target "
                             "rejects an RTL that follows the exit column (false fail)",
                             "new arcs the HAS lacks"),
            "unchecked": opt("leave these line states unchecked",
                             "no reading imposed",
                             "an RTL that leaves CL_HS_CLK on LP-01, dropping rxclkactivehs and the byte clock in "
                             "the middle of HS, would pass (false pass)",
                             "a hole in SVA-005"),
        },
        "decision": "keep 'no exit': a line state a row of Table 4-4 does not list keeps the state; only LP-11 "
                    "(§4.4) and en Low or reset end a visit early. Recorded in every row that uses it (REQ-086, "
                    "REQ-088, REQ-089, REQ-090, REQ-091, REQ-093, REQ-094) and in the reading of TC-006 that the "
                    "block has no filter of its own (§4.3, l.409-417)",
        "basis": "derived from the HAS",
        "votes": "no exit: the 3a author and critics A, B, C and D (5 of 5)",
        "rests_on": ["l.485-495 (Table 4-4: the exit condition column)",
                     "l.498 (§4.4: LP-11 from every state but CL_INIT)",
                     "l.529, l.533, l.537, l.550 (Table 4-5 and §4.5: 'other' where a catch-all exit is meant)",
                     "l.409-417 (§4.3: the clock activity is filtered in Block No. 1)"],
        "summary": "a line state a row of Table 4-4 does not list keeps the state; only LP-11, en Low or reset end a "
                   "visit early",
        "explanation": "Table 4-4 lists the exit conditions of each state in its own column; its 'Line state' column "
                       "names what the line shows, such as 'HS clock' and 'HS-0 / trail', not conditions on the LP "
                       "state. Where the HAS wants another line state to be an exit it writes 'other', as in Table "
                       "4-5 (§4.5), and the clock-lane rows and Figure 4-4 write none. So a line state a row does "
                       "not list keeps the state, and only LP-11 (§4.4), en Low or reset end a visit early.",
        "has_v0_23": [],
    },
    "D10": {
        "open_point": "process",
        "topic": "how the decisions become sources of the contract, and when the HAS is corrected",
        "question": "the decisions D1 to D9 settle readings of HAS v0.22 or fill its silences; the flow accepts "
                    "recorded user decisions as golden sources of a contract, and the specification of a unit stays "
                    "at its approved baseline from Gate 3a to Gate 5",
        "options": {
            "(a)": opt("record each decision now as a user decision in golden_sources with the HAS lines it rests on "
                       "and its date; the HAS errata follow in HAS v0.23 after the Gate 5 sign-off of cl_ctrl and "
                       "before Gate 1 of the next core unit",
                       "allowed by the flow, as this contract already does for Gate 2; no rebuild before Gate 3a; "
                       "one refresh later for all the errata; the baseline of cl_ctrl stays fixed to its Gate 5",
                       "for a while the HAS text and the contract differ on the sentences to be corrected",
                       "the records of cl_ctrl are refreshed once after HAS v0.23"),
            "(a) early": opt("as (a), with HAS v0.23 before the Gate 5 sign-off of cl_ctrl",
                             "the unit is signed against a HAS that states what was verified",
                             "the baseline would change between Gate 3a and Gate 5",
                             "a refresh of the records in the middle of the verification of the unit"),
            "(b)": opt("HAS v0.23 first, then Gate 3a",
                       "the contract cites HAS text only",
                       "regenerates the unit specification, rebuilds and re-approves Phases 1 and 2 and reruns the "
                       "requirement flow of the IP before Gate 3a, for wording that changes no verdict",
                       "Gate 3a waits for the HAS release"),
        },
        "decision": "(a): every decision is recorded now as a user decision in golden_sources, with the HAS lines it "
                    "rests on and the date. HAS v0.23 carries the errata after the Gate 5 sign-off of cl_ctrl and "
                    "before Gate 1 of the next core unit; the baseline of cl_ctrl stays HAS v0.22 from Gate 3a to "
                    "Gate 5. Then the cl_ctrl unit specification is regenerated and diffed, its records refreshed "
                    "and L1-cl_ctrl-full rerun; if a recorded oracle changes, Gate 3a is reopened",
        "basis": "decision",
        "votes": "(a): the 3a author and critics A, B, C and D (5 of 5); on the milestone, critics A, B and D as "
                 "decided, the 3a author and critic C preferred v0.23 before the Gate 5 of cl_ctrl, without a "
                 "blocking objection",
        "rests_on": ["verification_contract.md l.7 (the sources of a contract include recorded user decisions)",
                     "verification_contract.md l.10 (a missing specification-defined behaviour is an open gap that "
                     "keeps Gate 3a closed until it is resolved)",
                     "verification_contract.md l.27 (approval is recommended only when no unresolved item can "
                     "change expected behaviour)",
                     "verification.md l.7 (the specification and configuration revisions and the file lists match "
                     "the approved baseline)"],
        "summary": "the HAS sentences this row rests on are corrected in HAS v0.23 after the Gate 5 sign-off of "
                   "cl_ctrl; the baseline stays v0.22, the record is refreshed then, and Gate 3a reopens if the "
                   "oracle changes",
        "explanation": "The flow accepts recorded user decisions as golden sources of a contract, so each Gate 3a "
                       "decision is recorded now with the HAS lines it rests on and its date. The HAS errata follow "
                       "in HAS v0.23 after the Gate 5 sign-off of cl_ctrl and before Gate 1 of the next core unit, so "
                       "the specification of cl_ctrl stays at v0.22 from Gate 3a to Gate 5. The unit specification "
                       "is then regenerated and diffed, its records refreshed and its full regression rerun, and "
                       "Gate 3a is reopened if a recorded oracle changes.",
        "has_v0_23": [1, 2, 3, 4, 5, 6, 7, 8],
        "carried_out": "2026-12-07, after the Gate 5 sign-off of cl_ctrl of the same day: HAS DRAFT v0.23 carries the "
                       "errata 1 to 8 (errata_made_in); the unit specification was regenerated from it and Phase 1 "
                       "rebuilt (44 requirements with the new REQ-549 to REQ-552, Gate 1 delta approved 2026-12-07, "
                       "Gate 2 kept); this record is refreshed to it as contract revision 0.3 with no change of a "
                       "recorded oracle, and Gate 3a asks the hardware owner to approve the delta; the rerun of "
                       "L1-cl_ctrl-full follows",
    },
}
CHOSEN = {"D1": "A", "D2": "A", "D3": "A", "D4": "NEW-2", "D5": "A", "D6": "A", "D7": "NEW-1", "D8": "NEW-2",
          "D9": "no exit", "D10": "(a)"}
DEC_FIELDS = ("open_point", "topic", "question", "options", "decision", "basis", "votes", "rests_on", "summary",
              "explanation", "has_v0_23")
BASIS_HEADS = ("derived from the HAS", "fixed by the HAS", "decision")

COMMON_PRE = [
    "core_clk free-running with a period of 5 ns (200 MHz, Table 4-1) from time 0; core_rst_n Low at time 0 for at "
    "least 2 rising edges and released at a falling edge of core_clk (asynchronous assertion, synchronous release, "
    "Table 4-3)",
    "the one configuration of Gate 2 (the module has no parameter); cfg_clk_settle_cyc at 33 unless the test names "
    "other run-time values (cfg_clk_settle_cyc of the test in selected_testplan.json)",
    "every input other than core_rst_n changes at a falling edge of core_clk, so that it is stable at the rising "
    "edge that samples it; TC-012 also changes lp_state, clk_active and init_done for part of a cycle, never within "
    "0.5 ns of a rising edge",
    "lp_state uses the codes of §5.4: LP-11 = 2'b11, LP-10 = 2'b10, LP-01 = 2'b01, LP-00 = 2'b00 (bit 1 = Dp, "
    "bit 0 = Dn)",
    "init_done comes from a model of Block No. 6 (§4.7): it falls 0, 1 or 2 edges after a fall of en, also when en "
    "is High again by then (lag 0 unless the test names another; each lag in TC-002 and TC-003, random per disable "
    "in TC-013), and rises again only when en is High and lp_state has been LP-11 for 16 to 64 consecutive cycles "
    "(a short tinit: the block never sees tinit_cyc), then stays High until en falls or core_rst_n is asserted; "
    "TC-002 drives init_done directly in the cases of user decision D4",
    "cfg_clk_settle_cyc changes only while en is Low (quasi-static, Table 4-2, REQ-057)",
    "in the regular sequences each value of lp_state is held at least 3 cycles, as the glitch filter of Block No. 1 "
    "gives (PARA_LP_FILTER_CYC + 1 = 3, §4.3); the stress parts of TC-007, TC-009, TC-010, TC-011 and TC-013, and "
    "the CL_HS_PRPR case of the REQ-550 part of TC-003, change it at any edge, since the block follows Table 4-4 at "
    "every edge",
]
ASSUMED = "the HAS marks this rule as a proposal (warning sign); it is verified as written"
ASSUMED_P1 = ("Phase 1 records this rule as assumed: the warning sign stands in its bullet of §4.4, on a neighbouring "
              "sentence; it is verified as written")
INSPECT = "inspection: verification/flow/inspect_rtl.py, the checks of unit.json for this requirement"
INSPECT_PORTS = (INSPECT + "; outputs_registered on the ports that inspection.registered_ports names for it (user "
                 "decision D8)")
ONE_CYCLE = ("one-cycle reaction to the line state: §5.1 (the clock-lane outputs follow the line state one cycle "
             "after the LP detection latency) and Appendix B (each FSM state adds 5 ns)")
INACTIVE = ("inactive value 0 for hs_en, term_en and byteclk_en: Table 4-3 (AFE enables off) and Table 4-2 "
            "(byte-clock enable High in CL_HS_CLK); §5.1 gives the four PPI outputs: 0 for stopstate and "
            "rxclkactivehs, 1 for ulpsactivenot and ulpsclknot")
TGL_EN = ("sts_abort_tgl is not part of the hold of en: a disabled lane clears only the three toggles of its Block "
          "No. 4, and Block No. 8 keeps counting the clock-lane toggle while cl_enable is Low (§4.10), so en Low "
          "neither causes nor cancels a change: a change owed to an abort arc sampled before en is sampled Low is "
          "still made in its window, and no other change is made")
HAS = f"{HAS_DOC} {HAS_REV}"
D10_DONE = ("; carried out on 2026-12-07: HAS v0.23 carries the errata, and this record is refreshed to it "
            "(decisions.D10.carried_out)")


def row(tests, props, cov, obs, timing, pre=(), assume=(), disp=None, dec=(), rec=(), src=()):
    return {"tests": list(tests), "props": list(props), "cov": list(cov), "obs": obs, "timing": timing,
            "pre": list(pre), "assume": list(assume), "disp": disp, "dec": list(dec), "rec": list(rec),
            "src": list(src)}


ROWS = {
    "REQ-047": row(FUNC, ["SVA-010", "SVA-006"], ["COVBIN every test run with core_clk at 5 ns"],
                   "every flip-flop of the block runs on core_clk: the outputs change only in the time step of a "
                   "rising edge of core_clk (or of a fall of core_rst_n); en acts at the edges of core_clk only; the "
                   "settle time is counted in core_clk cycles", "rising edges of core_clk, period 5 ns",
                   disp=INSPECT, dec=["D5"], src=[f"{HAS}, Table 4-1"]),
    "REQ-057": row(["TC-003", "TC-005", "TC-013"], ["SVA-006", "SVA-012"],
                   ["COVBIN cfg_clk_settle_cyc changed while en is Low to each of 33, 1, 255 and 0",
                    "COVBIN an HS entry in the first LP sequence after the change"],
                   "a value of cfg_clk_settle_cyc written while en is Low sets the length of every later CL_HS_TERM",
                   "the first CL_HS_TERM after en rises again",
                   assume=["the bench changes cfg_clk_settle_cyc only while en is Low and SVA-012 reports any other "
                           "change as a fault of the bench; the behaviour for a change while en is High is not "
                           "specified and not stimulated"], dec=["D2"], src=[f"{HAS}, Table 4-2, Table 3-2"]),
    "REQ-061": row(["TC-007", "TC-009", "TC-011", "TC-013"], ["SVA-008", "SVA-009"],
                   ["COVBIN two aborted HS requests three edges apart (lp_state changed at every edge)",
                    "COVBIN two aborted HS requests with lp_state held 3 cycles"],
                   "two changes of sts_abort_tgl lie in the windows of two different abort arcs, are at least three "
                   "rising edges of core_clk apart, and CL_STOP is shown between the arcs: one aborted request per "
                   "LP sequence", "three core_clk cycles at least",
                   assume=[ASSUMED, "at this block the rule is a guarantee of the FSM: an abort needs CL_STOP and "
                           "CL_HS_RQST again before the next one; Block No. 8, the destination, runs on core_clk "
                           "too (§4.10)",
                           "§5.4 (Part 3 of the unit specification, l.1134: a status toggle is the source half of a "
                           "toggle synchronizer) brings in the toggle synchronizer of §4.1 by reference, so the rule "
                           "binds this block although §4.1 is informative in the unit specification"],
                   dec=["D6", "D7"], src=[f"{HAS}, §5.4 l.1134", f"{HAS}, §4.1 toggle synchronizer"]),
    "REQ-063": row(["TC-002", "TC-003", "TC-013"], ["SVA-007", "SVA-003", "SVA-010"],
                   ["COVBIN en Low in each of the 11 states", "COVBIN en Low for one cycle and for 10 to 100 cycles",
                    "COVBIN en Low with sts_abort_tgl at 1",
                    "COVBIN en sampled Low at the first and at the second edge after an HS abort arc, with "
                    "sts_abort_tgl at 0 and at 1",
                    "COVBIN a one-cycle en Low right after an HS abort arc",
                    "COVBIN a one-cycle en Low from CL_STOP, CL_HS_CLK, CL_ULPS and CL_WAIT with init_done held "
                    "High"],
                   "while en is sampled Low: sts_state 0 (CL_INIT, FSM held in reset), hs_en and term_en 0 (AFE "
                   "enables off), stopstate 0, rxclkactivehs 0, ulpsactivenot 1, ulpsclknot 1 (inactive values of "
                   "§5.1), byteclk_en 0; sts_abort_tgl keeps its value, except the one change owed to an abort arc "
                   "sampled before en (user decision D7)",
                   "from the edge after the first rising edge at which en is sampled Low (synchronous hold, user "
                   "decision D5) until the edge after en is sampled High again, then CL_INIT until the edge after "
                   "the first edge where en and init_done are both sampled High (user decision D4)",
                   assume=[ASSUMED, INACTIVE, TGL_EN], dec=["D4", "D5", "D7", "D10"],
                   rec=["after en rises again, the FSM waits in CL_INIT for init_done and restarts from CL_STOP"],
                   src=[f"{HAS}, Table 4-3, §4.10, Table 5-1"]),
    "REQ-084": row(FUNC, ["SVA-003", "SVA-004", "SVA-005", "SVA-006"],
                   ["COVBIN every state code 0 to 10", "COVBIN every arc of reference_model.legal_arcs"],
                   "the clock-lane FSM of Table 4-4: HS entry and exit, ULPS entry and exit and the aborted requests, "
                   "seen at sts_state and at the outputs", "one-edge model of reference_model",
                   dec=["D1", "D10"], src=[f"{HAS}, Table 2-1, Figure 4-4"]),
    "REQ-085": row(["TC-001", "TC-002", "TC-003", "TC-011"], ["SVA-003", "SVA-005"],
                   ["COVBIN every lp_state value in CL_INIT with init_done Low",
                    "COVBIN LP-11 in CL_INIT for longer than the bench tinit with init_done Low"],
                   "in CL_INIT sts_state stays 0 for every value and duration of lp_state and clk_active while "
                   "init_done is Low, with every output at its inactive value", "every rising edge in CL_INIT",
                   assume=["the count of LP-11 cycles (tinit_cyc) belongs to Block No. 6 (§4.7): at this block "
                           "CL_INIT ends on init_done only, whatever lp_state is at that edge", INACTIVE],
                   dec=["D1", "D4"], src=[f"{HAS}, §4.7"]),
    "REQ-086": row(["TC-002", "TC-004", "TC-008", "TC-010", "TC-011"], ["SVA-003", "SVA-004", "SVA-005"],
                   ["COVBIN CL_STOP to CL_HS_RQST", "COVBIN CL_STOP to CL_ULPS_RQST",
                    "COVBIN LP-00 and LP-11 in CL_STOP (no exit)"],
                   "stopstate = 1 exactly while sts_state = 1; LP-01 gives code 2 and stopstate 0 at the next edge, "
                   "LP-10 gives code 7; LP-11 and LP-00 keep CL_STOP", ONE_CYCLE,
                   assume=["LP-00 in CL_STOP is no listed exit: CL_STOP is kept"], dec=["D9"]),
    "REQ-087": row(["TC-004", "TC-007", "TC-010", "TC-011"], ["SVA-003", "SVA-004", "SVA-005", "SVA-008"],
                   ["COVBIN CL_HS_RQST to CL_HS_PRPR", "COVBIN CL_HS_RQST to CL_STOP", "COVBIN CL_HS_RQST to CL_WAIT",
                    "COVBIN LP-01 held in CL_HS_RQST"],
                   "from code 2: LP-00 gives 3, LP-11 gives 1, LP-10 gives 10 with one change of sts_abort_tgl and "
                   "no other output change (no PPI error: every output inactive in CL_HS_RQST and in CL_WAIT); LP-01 "
                   "keeps 2", ONE_CYCLE + "; the toggle changes at the first or the second edge after the abort arc "
                   "(user decision D7)", assume=[ASSUMED], dec=["D6", "D7"],
                   rec=["aborted request: CL_WAIT until LP-11, then CL_STOP (REQ-095); no PPI error output"]),
    "REQ-088": row(["TC-004", "TC-005", "TC-010", "TC-011"], ["SVA-003", "SVA-005"],
                   ["COVBIN CL_HS_PRPR for one cycle then CL_HS_TERM", "COVBIN LP-11 in CL_HS_PRPR",
                    "COVBIN LP-01 and LP-10 sampled in CL_HS_PRPR"],
                   "term_en rises at the edge where sts_state becomes 3; code 3 lasts exactly one cycle, then 4, "
                   "whatever lp_state is except LP-11 (code 1, user decision D3)",
                   "CL_HS_PRPR lasts one core_clk cycle: Appendix B (l.1777-1778: each FSM state adds 5 ns, a lane "
                   "enters its HS_PRPR state 25-30 ns and its HS_TERM state 30-35 ns after the start of LP-00) and "
                   "the design note of §4.3 (the termination enable is issued by the register of the state entered "
                   "on LP-00)",
                   assume=["'termination enable issued' read as the one cycle in which the register of CL_HS_PRPR "
                           "drives term_en (Appendix B)",
                           "LP-01 or LP-10 sampled in CL_HS_PRPR is no listed exit: CL_HS_TERM follows as for LP-00"],
                   dec=["D3", "D9"], src=[f"{HAS}, Appendix B l.1777-1778, §4.3 design note"]),
    "REQ-089": row(["TC-004", "TC-005", "TC-010", "TC-011", "TC-013"], ["SVA-003", "SVA-006", "SVA-011"],
                   ["COVBIN CL_HS_TERM to CL_HS_CLK at each of the four run-time values",
                    "COVBIN lp_state LP-01 and LP-10 sampled in CL_HS_TERM",
                    "COVBIN clk_active first sampled High at f + a for a = M - 2, M - 1, M and M + 1",
                    "COVBIN LP-11 sampled at the settle-end decision edge with clk_active High"],
                   "hs_en and term_en 1 while sts_state = 4; with f the first edge of the visit at which code 4 is "
                   "sampled, n(k) = k - f + 1 and M = max(cfg_clk_settle_cyc, 1): at an edge k with code 4, en and "
                   "core_rst_n High and lp_state not LP-11, code 5 at k + 1 if and only if n(k) >= M and clk_active "
                   "is sampled High at k", "settle rule of SVA-006",
                   assume=[ASSUMED, "lp_state other than LP-11 does not change the exit of CL_HS_TERM"],
                   dec=["D1", "D2", "D3", "D9"], src=[f"{HAS}, Table 3-2, Appendix B, Figure 5-7"]),
    "REQ-090": row(["TC-004", "TC-006", "TC-011", "TC-013"], ["SVA-003", "SVA-005", "SVA-011"],
                   ["COVBIN CL_HS_CLK to CL_HS_END", "COVBIN clock lost after 1 cycle and after 20000 cycles of "
                    "CL_HS_CLK", "COVBIN LP-00, LP-01 and LP-10 sampled in CL_HS_CLK"],
                   "rxclkactivehs and byteclk_en 1 exactly while sts_state = 5, with hs_en and term_en 1; at the "
                   "edge after clk_active is sampled Low, code 6 and rxclkactivehs, byteclk_en and hs_en 0",
                   "one core_clk cycle from clk_active sampled Low (§4.3: cl_rxclkactivehs falls one core_clk cycle "
                   "later)",
                   assume=["LP-00, LP-01 and LP-10 in CL_HS_CLK are no listed exit: CL_HS_CLK is kept while "
                           "clk_active is High"],
                   dec=["D3", "D9"], src=[f"{HAS}, §4.3, Table 4-2"]),
    "REQ-091": row(["TC-004", "TC-006", "TC-010", "TC-011"], ["SVA-003", "SVA-005"],
                   ["COVBIN CL_HS_END to CL_STOP", "COVBIN clk_active High again in CL_HS_END (no exit)",
                    "COVBIN LP-00, LP-01 and LP-10 in CL_HS_END (no exit)"],
                   "in code 6: hs_en 0 (HS-RX disabled), term_en 1, rxclkactivehs 0, byteclk_en 0; LP-11 gives code "
                   "1 with term_en 0 and stopstate 1; no other input leaves CL_HS_END", ONE_CYCLE,
                   assume=["term_en stays 1 in CL_HS_END: 'from CL_HS_PRPR to CL_HS_END' (§4.4) read inclusive, as "
                           "Figure 4-4 writes cl_term_en = 1 beside CL_HS_END and Figure 5-7 drops afe_cl_term_en "
                           "with LP-11",
                           "any line state but LP-11, and clk_active High again, keep CL_HS_END"],
                   dec=["D9"], src=[f"{HAS}, Figure 4-4, Figure 5-7"]),
    "REQ-092": row(["TC-008", "TC-009", "TC-010", "TC-011"], ["SVA-003", "SVA-004", "SVA-005", "SVA-008"],
                   ["COVBIN CL_ULPS_RQST to CL_ULPS", "COVBIN CL_ULPS_RQST to CL_STOP",
                    "COVBIN CL_ULPS_RQST to CL_WAIT", "COVBIN LP-10 held in CL_ULPS_RQST",
                    "COVBIN aborted ULPS entry with sts_abort_tgl at 0 and at 1",
                    "COVBIN CL_WAIT of one cycle and of more after an aborted ULPS entry"],
                   "from code 7: LP-00 gives 8, LP-11 gives 1, LP-01 gives 10 (aborted entry), LP-10 keeps 7; every "
                   "output inactive in CL_ULPS_RQST; sts_abort_tgl unchanged by the aborted entry (user decision D6)",
                   ONE_CYCLE, dec=["D6", "D10"],
                   rec=["aborted entry: CL_WAIT until LP-11, then CL_STOP (REQ-095)"]),
    "REQ-093": row(["TC-008", "TC-010", "TC-011", "TC-013"], ["SVA-003", "SVA-005"],
                   ["COVBIN CL_ULPS held more than 1000 cycles", "COVBIN LP-00 and LP-01 in CL_ULPS (no exit)",
                    "COVBIN CL_ULPS to CL_ULPS_EXIT", "COVBIN clk_active toggling in CL_ULPS"],
                   "ulpsclknot 0 and ulpsactivenot 0 exactly while sts_state = 8; LP-10 (Mark-1) gives code 9, LP-11 "
                   "gives 1 (REQ-096); LP-00 and LP-01 keep 8", ONE_CYCLE,
                   assume=["LP-01 in CL_ULPS is no listed exit: CL_ULPS is kept"], dec=["D9"],
                   src=[f"{HAS}, Figure 5-7"]),
    "REQ-094": row(["TC-008", "TC-010", "TC-011"], ["SVA-003", "SVA-005"],
                   ["COVBIN CL_ULPS_EXIT to CL_STOP", "COVBIN LP-00, LP-01 and LP-10 in CL_ULPS_EXIT (no exit)"],
                   "ulpsclknot 0 and ulpsactivenot 1 while sts_state = 9; LP-11 gives code 1 with ulpsclknot 1 and "
                   "stopstate 1; LP-10, LP-00 and LP-01 keep 9", ONE_CYCLE,
                   assume=["LP-00 and LP-01 in CL_ULPS_EXIT are no listed exit: CL_ULPS_EXIT is kept"], dec=["D9"],
                   src=[f"{HAS}, Figure 5-7"]),
    "REQ-095": row(["TC-007", "TC-009", "TC-010", "TC-011"], ["SVA-003", "SVA-005"],
                   ["COVBIN CL_WAIT to CL_STOP", "COVBIN LP-00, LP-01 and LP-10 in CL_WAIT for 200 cycles",
                    "COVBIN CL_WAIT of one cycle and of more after an aborted HS request and after an aborted ULPS "
                    "entry"],
                   "code 10 with every output inactive; LP-10, LP-01 and LP-00 for any duration keep it; LP-11 gives "
                   "code 1", ONE_CYCLE, rec=["the only way out of CL_WAIT is LP-11 (or en Low, reset)"]),
    # REQ-549 to REQ-552: sentences of HAS v0.23 (errata 2 and 6) that the decisions D1, D4, D5, D6 and D7 already
    # verify; each row names the tests, properties and coverage points that check it, none new
    "REQ-549": row(["TC-002", "TC-004", "TC-005", "TC-006", "TC-007", "TC-008", "TC-009", "TC-010", "TC-011",
                    "TC-013"], ["SVA-005", "SVA-006", "SVA-011"],
                   ["COVBIN every arc of reference_model.legal_arcs"],
                   "for every exit of Table 4-4 (a line state, init_done in CL_INIT, clk_active in CL_HS_TERM after "
                   "the settle count and in CL_HS_CLK), the code of the new state and its outputs are sampled at edge "
                   "k + 1 when the condition is sampled at edge k: the one-edge model of SVA-005 at every edge, with "
                   "the settle rule of SVA-006 in CL_HS_TERM and the clock indication of SVA-011",
                   "one edge: the condition sampled at edge k, the new code at edge k + 1 (user decision D1)",
                   dec=["D1", "D10"], src=[f"{HAS}, §4.4 l.499"]),
    "REQ-096": row(["TC-010", "TC-011", "TC-013"], ["SVA-004", "SVA-005"],
                   ["COVBIN LP-11 in each of the 10 states other than CL_INIT",
                    "COVBIN LP-11 at the edge that ends CL_HS_PRPR, at the settle end with the clock active, and "
                    "with the clock lost in CL_HS_CLK"],
                   "LP-11 sampled in any state but CL_INIT gives code 1 and stopstate 1 at the next edge, before "
                   "every other exit of that edge (user decision D3)", ONE_CYCLE, assume=[ASSUMED],
                   dec=["D3", "D10"]),
    "REQ-550": row(["TC-002", "TC-003", "TC-013"], ["SVA-005", "SVA-007"],
                   ["COVBIN en Low in each of the 11 states",
                    "COVBIN a one-cycle en Low from CL_STOP, CL_HS_CLK, CL_ULPS and CL_WAIT with init_done held "
                    "High", COV_550],
                   "en sampled Low at edge k (core_rst_n High) gives code 0 (CL_INIT) and the inactive values at "
                   "edge k + 1 also when lp_state LP-11 is sampled at edge k, where LP-11 alone would give code 1 "
                   "(reference_model.priority: en sampled Low above LP-11); while en stays Low, LP-11 never gives "
                   "code 1",
                   "from the edge after the first edge that samples en Low (user decision D5)",
                   assume=[ASSUMED_P1], dec=["D4", "D5", "D10"], src=[f"{HAS}, §4.4 l.500-501, Table 5-6 l.1170"]),
    "REQ-097": row(FUNC, ["SVA-003", "SVA-001", "SVA-007"], ["COVBIN every state code with all seven outputs sampled"],
                   "each output has the value of reference_model.outputs_per_state for the code at sts_state: the "
                   "values of Table 4-4, term_en 1 in codes 3 to 6, hs_en 1 in codes 4 and 5, every other output at "
                   "its inactive value", "at every rising edge",
                   assume=[ASSUMED, INACTIVE, "term_en 1 in CL_HS_END (Figure 4-4)"], dec=["D5"],
                   src=[f"{HAS}, Figure 4-4, Table 5-1"]),
    "REQ-098": row(FUNC, ["SVA-010"],
                   ["COVBIN each of lp_state, clk_active and init_done glitched inside a cycle in every state",
                    "COVBIN en falling between two edges in every state"],
                   "no output changes between two rising edges of core_clk, except at the fall of core_rst_n "
                   "(asynchronous reset): SVA-010 sees every change of an output at any time step; the seven outputs "
                   "of Table 4-4 are driven by registers (inspection outputs_registered on those ports, user "
                   "decision D8)",
                   "outputs change in the time step of a rising edge of core_clk or of a fall of core_rst_n",
                   disp=INSPECT_PORTS, dec=["D5", "D8", "D10"], src=[f"{HAS}, §4.4 l.503-504"]),
    "REQ-551": row(["TC-007", "TC-009", "TC-013"], ["SVA-005", "SVA-003", "SVA-008"],
                   ["COVBIN CL_HS_RQST to CL_WAIT", "COVBIN sts_abort_tgl from 0 to 1 and from 1 to 0"],
                   "an abort arc (code 2 and LP-10 sampled at edge j, en and core_rst_n High) gives code 10 at j + 1 "
                   "and exactly one change of sts_abort_tgl, at j + 1 or j + 2 (the status event, SVA-008 (a)); no "
                   "other output changes, every output inactive in CL_HS_RQST and in CL_WAIT (no PPI error, SVA-003); "
                   "no other exit changes the toggle (SVA-008 (b))",
                   "the first or the second edge after the abort arc (user decision D7)",
                   assume=[ASSUMED_P1], dec=["D6", "D7", "D10"], src=[f"{HAS}, §4.4 l.505-506, Table 4-4 l.488"]),
    "REQ-552": row(["TC-007", "TC-009", "TC-013"], ["SVA-005", "SVA-008"],
                   ["COVBIN CL_HS_RQST to CL_STOP", "COVBIN CL_ULPS_RQST to CL_WAIT",
                    "COVBIN aborted ULPS entry with sts_abort_tgl at 0 and at 1"],
                   "sts_abort_tgl does not change when CL_HS_RQST ends on LP-11 (code 1 at the next edge) nor when "
                   "CL_ULPS_RQST is left on LP-01 (code 10 at the next edge, the aborted ULPS entry): SVA-008 (b), "
                   "no change outside the window of an abort arc",
                   "at no edge (SVA-008 (b))",
                   assume=[ASSUMED], dec=["D6", "D7", "D10"], src=[f"{HAS}, §4.4 l.506-507, Table 4-4 l.493"]),
    "REQ-099": row(["TC-002", "TC-003", "TC-013"], ["SVA-005"],
                   ["COVBIN init_done rising after en with lp_state LP-11",
                    "COVBIN init_done High across the rise of en (stale rise)",
                    "COVBIN init_done falling at the edge where en rises",
                    "COVBIN a one-cycle en Low with init_done held High from CL_STOP, CL_HS_CLK, CL_ULPS and "
                    "CL_WAIT",
                    "COVBIN init_done rising with lp_state LP-01, LP-10 and LP-00"],
                   "at the first edge k where en and init_done are both sampled High in CL_INIT, also when init_done "
                   "stayed High through a short disable (user decision D4), code 1 and stopstate 1 at edge k + 1",
                   "one edge (user decision D1)", dec=["D1", "D4", "D10"], src=[f"{HAS}, §4.7, Figure 5-8"]),
    "REQ-100": row(["TC-003", "TC-005", "TC-013"], ["SVA-006"],
                   ["COVBIN CL_HS_TERM length with the clock active from the entry at 33, 1, 255 and 0",
                    "COVBIN clk_active first sampled High at f + a for a = M - 2, M - 1, M and M + 1",
                    "COVBIN clk_active first sampled High after a = M + 1, beyond 256 for 255",
                    "COVBIN CL_HS_TERM cut by LP-11 and by en Low, then a new entry",
                    "COVBIN en sampled Low at n(k) = M - 1, then a new entry"],
                   "each visit of CL_HS_TERM counts from its own f (the first edge with code 4 sampled); with "
                   "clk_active first sampled High at f + a and staying High, code 5 is first sampled at "
                   "f + max(M, a + 1), M = max(cfg_clk_settle_cyc, 1): exactly M cycles of CL_HS_TERM when the clock "
                   "is active from the entry",
                   "M = max(cfg_clk_settle_cyc, 1) cycles when the clock is active from the entry (user decision D2, "
                   "fixed by the HAS)",
                   assume=[ASSUMED, "for 0 the oracle of Gate 2: at least 0 cycles and ends once the clock is "
                           "active; a state lasts at least one cycle, so M = 1"], dec=["D1", "D2", "D10"],
                   src=[f"{HAS}, Table 3-2, Table 6-2, Appendix B (Table B-1), Figure 4-4"]),
    "REQ-101": row(["TC-004", "TC-005", "TC-013"], ["SVA-006", "SVA-011"],
                   ["COVBIN clock active before, at and after the settle end", "COVBIN clock never active",
                    "COVBIN clock active pulse that ends before the settle end",
                    "COVBIN the regular late rise: clk_active first High 55 to 120 edges after LP-00 at 33"],
                   "rxclkactivehs is 0 at k and 1 at k + 1 only if code 4 and clk_active High are sampled at k, with "
                   "n(k) >= M; with the clock not active, CL_HS_TERM and rxclkactivehs 0 last until LP-11 or en Low",
                   "the edge after the first edge k with n(k) >= M and clk_active sampled High (user decision D1)",
                   assume=[ASSUMED], dec=["D1", "D2"], src=[f"{HAS}, §5.1 clock lane, Figure 5-7"]),
    "REQ-102": row(["TC-004", "TC-005", "TC-006"], ["SVA-003", "SVA-011"],
                   ["COVBIN byteclk_en rise and fall with CL_HS_CLK"],
                   "clk_active is the only input that starts and ends CL_HS_CLK; byteclk_en is 1 exactly in CL_HS_CLK",
                   "the edges of the change of state", src=[f"{HAS}, Table 4-2, §4.3"]),
    "REQ-103": row(["TC-006", "TC-013"], ["SVA-011"],
                   ["COVBIN clock lost in CL_HS_CLK after 1, 2, 3 and more cycles"],
                   "the part of this block: rxclkactivehs and byteclk_en fall at the edge after the first edge at "
                   "which clk_active is sampled Low", "one core_clk cycle (5 ns) of the 60 ns of TCLK-MISS (§4.3)",
                   assume=[ASSUMED, "clk_active sampled Low at a single edge in CL_HS_CLK gives CL_HS_END: the block "
                           "has no filter of its own (the activity window of 8 core_clk cycles is in Block No. 1, "
                           "§4.3 l.410-418)"],
                   dec=["D9"], src=[f"{HAS}, §4.3, Appendix B TCLK-MISS"]),
    "REQ-442": row(FUNC, [], [], "the 16 ports of Part 3 with the prefixes i_ and o_ and the names of Table 5-6, in "
                   "one module file with no foreign instance; the bench connects each port by name", None,
                   disp=INSPECT),
    "REQ-444": row(["TC-004", "TC-008", "TC-011"], ["SVA-005"],
                   ["COVBIN each of the four codes of lp_state in CL_STOP"],
                   "2'b01 in CL_STOP gives CL_HS_RQST and 2'b10 gives CL_ULPS_RQST, 2'b00 in CL_HS_RQST gives "
                   "CL_HS_PRPR, 2'b11 gives CL_STOP: a swap of Dp and Dn would exchange the HS and ULPS paths",
                   ONE_CYCLE, assume=[ASSUMED]),
    "REQ-445": row(FUNC, ["SVA-002", "SVA-003", "SVA-005"], ["COVBIN every state code 0 to 10"],
                   "sts_state carries the code of Table 6-3: 0 CL_INIT, 1 CL_STOP, 2 CL_HS_RQST, 3 CL_HS_PRPR, 4 "
                   "CL_HS_TERM, 5 CL_HS_CLK, 6 CL_HS_END, 7 CL_ULPS_RQST, 8 CL_ULPS, 9 CL_ULPS_EXIT, 10 CL_WAIT; "
                   "11 to 15 never appear", "at every rising edge"),
    "REQ-446": row(["TC-001", "TC-003", "TC-007", "TC-009", "TC-013"], ["SVA-001", "SVA-008", "SVA-009"],
                   ["COVBIN sts_abort_tgl from 0 to 1 and from 1 to 0", "COVBIN reset with sts_abort_tgl at 1",
                    "COVBIN a fall of core_rst_n inside the window of an abort arc",
                    "COVBIN the window edge where the change lands, first or second (informational, not a goal)"],
                   "sts_abort_tgl inverts exactly once per aborted HS request (CL_HS_RQST left on LP-10, user "
                   "decision D6), at the first or the second edge after the abort arc, and at no other edge; 0 after "
                   "reset, a fall of core_rst_n cancelling a pending change; en Low neither causes nor cancels a "
                   "change (user decision D7); its driver is a flip-flop (inspection, user decision D8)",
                   "the first or the second edge after the abort arc (user decision D7)",
                   assume=["reset value 0: §4.10, phy_core_rst clears every source toggle to 0", TGL_EN],
                   disp=INSPECT_PORTS, dec=["D6", "D7", "D8", "D10"],
                   src=[f"{HAS}, §4.1, §4.10, §5.4 l.1134"]),
    "REQ-469": row(FUNC, ["SVA-010"], [], "the input i_core_clk, 1 bit, the clock of every flip-flop of the block",
                   "rising edges", disp=INSPECT, dec=["D5"]),
    "REQ-470": row(["TC-001", "TC-013"], ["SVA-001"],
                   ["COVBIN core_rst_n falling between edges in each of the 11 states"],
                   "core_rst_n Low, also between edges, gives at once code 0, sts_abort_tgl 0 and the inactive "
                   "values; after its release at a falling edge, CL_INIT until en and init_done",
                   "asynchronous assertion: Table 4-3 ('asynchronous assert, synchronous release per domain') and "
                   "§4.2 (the reset synchronizer clears its flip-flops asynchronously)", disp=INSPECT,
                   src=[f"{HAS}, Table 4-3, §4.2"]),
    "REQ-471": row(["TC-002", "TC-003", "TC-013"], ["SVA-007"], ["COVBIN en Low in each of the 11 states"],
                   "the input i_en, 1 bit: Low holds the FSM in CL_INIT from the edge after the first edge that "
                   "samples it Low (user decision D5); en sampled Low wins over init_done and LP-11 (user decision "
                   "D4)", "SVA-007", disp=INSPECT, dec=["D4", "D5", "D10"]),
    "REQ-472": row(["TC-002", "TC-013"], ["SVA-005"], ["COVBIN init_done rise in CL_INIT"],
                   "the input i_init_done, 1 bit, a level: CL_INIT ends one edge after the first edge where en and it "
                   "are both sampled High; no effect in any other state", "one edge (user decision D1)",
                   disp=INSPECT, dec=["D1", "D4"]),
    "REQ-473": row(["TC-004", "TC-011"], ["SVA-005"], ["COVBIN each code of lp_state in each state"],
                   "the input i_lp_state, 2 bits, {Dp, Dn}", ONE_CYCLE, disp=INSPECT),
    "REQ-474": row(["TC-005", "TC-006"], ["SVA-006", "SVA-011"], ["COVBIN clk_active rise in CL_HS_TERM and fall in "
                                                                  "CL_HS_CLK"],
                   "the input i_clk_active, 1 bit: ends CL_HS_TERM (with the settle) and CL_HS_CLK (when Low)",
                   "SVA-006, SVA-011", disp=INSPECT, dec=["D1"]),
    "REQ-475": row(["TC-001", "TC-004", "TC-008", "TC-011"], ["SVA-001", "SVA-003"],
                   ["COVBIN each of the four outputs at 0 and at 1"],
                   "the outputs o_stopstate, o_ulpsactivenot, o_ulpsclknot, o_rxclkactivehs, 1 bit each, with the "
                   "values of Table 4-4", "at every rising edge", disp=INSPECT),
    "REQ-476": row(FUNC, ["SVA-002", "SVA-003"], ["COVBIN every state code 0 to 10"],
                   "the output o_sts_state, 4 bits, the code of Table 6-3", "at every rising edge", disp=INSPECT),
    "REQ-477": row(["TC-007", "TC-009", "TC-013"], ["SVA-008", "SVA-009"],
                   ["COVBIN sts_abort_tgl from 0 to 1 and from 1 to 0"],
                   "the output o_sts_abort_tgl, 1 bit, one inversion per aborted HS request",
                   "the first or the second edge after the abort arc (user decision D7)",
                   assume=["the driver of o_sts_abort_tgl is inspected under REQ-446 (outputs_registered on that "
                           "port); this row checks the name, the direction and the width"],
                   disp=INSPECT, dec=["D6", "D7", "D8", "D10"]),
    "REQ-478": row(["TC-004", "TC-005", "TC-006"], ["SVA-003"], ["COVBIN hs_en and term_en at 0 and at 1"],
                   "the outputs o_hs_en and o_term_en, 1 bit each: hs_en 1 in codes 4 and 5, term_en 1 in codes 3 "
                   "to 6", "at every rising edge", disp=INSPECT),
    "REQ-479": row(["TC-004", "TC-006"], ["SVA-003", "SVA-011"], ["COVBIN byteclk_en at 0 and at 1"],
                   "the output o_byteclk_en, 1 bit, 1 exactly in code 5", "at every rising edge", disp=INSPECT),
    "REQ-480": row(["TC-003", "TC-005"], ["SVA-006", "SVA-012"], ["COVBIN cfg_clk_settle_cyc at 33, 1, 255 and 0"],
                   "the input i_cfg_clk_settle_cyc, 8 bits, an unsigned count 0 to 255 (TC-005 at 255 shows the "
                   "unsigned compare)", "SVA-006", disp=INSPECT, dec=["D2"]),
}

STATES = ["CL_INIT", "CL_STOP", "CL_HS_RQST", "CL_HS_PRPR", "CL_HS_TERM", "CL_HS_CLK", "CL_HS_END",
          "CL_ULPS_RQST", "CL_ULPS", "CL_ULPS_EXIT", "CL_WAIT"]
OUTS = ["o_stopstate", "o_rxclkactivehs", "o_ulpsactivenot", "o_ulpsclknot", "o_hs_en", "o_term_en",
        "o_byteclk_en"]
INACT = dict(zip(OUTS, [0, 0, 1, 1, 0, 0, 0]))
SET = {"CL_STOP": {"o_stopstate": 1}, "CL_HS_PRPR": {"o_term_en": 1},
       "CL_HS_TERM": {"o_term_en": 1, "o_hs_en": 1},
       "CL_HS_CLK": {"o_term_en": 1, "o_hs_en": 1, "o_rxclkactivehs": 1, "o_byteclk_en": 1},
       "CL_HS_END": {"o_term_en": 1}, "CL_ULPS": {"o_ulpsclknot": 0, "o_ulpsactivenot": 0},
       "CL_ULPS_EXIT": {"o_ulpsclknot": 0}}
REF = {
    "sources": "Table 4-4 and its bullets, Figure 4-4, Table 6-3, §5.4, §5.1, Table 4-3, §4.3, §4.10, Table 3-2, "
               "Appendix B; the user decisions D1 to D9 of Gate 3a (decisions) where the text gives no cycle or two "
               "readings",
    "convention": "a value 'at edge k' is the value sampled at the rising edge k of core_clk, that is the value set "
                  "after edge k - 1; the FSM samples its inputs at edge k and shows the new code and its outputs at "
                  "edge k + 1",
    "settle_notation": "f is the first edge of a visit of CL_HS_TERM at which code 4 is sampled; n(k) = k - f + 1; "
                       "M = max(cfg_clk_settle_cyc, 1); a is the offset of the first edge f + a from which clk_active "
                       "is sampled High and stays High until code 5 is shown, and then code 5 is first sampled at "
                       "f + max(M, a + 1); when clk_active does not stay High, only the rule of SVA-006 applies: code "
                       "5 at k + 1 if and only if n(k) >= M and clk_active is sampled High at k (user decisions D1, "
                       "D2)",
    "priority": "at one edge, highest first: core_rst_n Low (asynchronous, at once); en sampled Low (CL_INIT at the "
                "next edge, D5); LP-11 in every state but CL_INIT (D3), or init_done in CL_INIT only (D4); the exit "
                "of the row of Table 4-4",
    "line_state_codes": {"LP-11": "2'b11", "LP-10": "2'b10", "LP-01": "2'b01", "LP-00": "2'b00"},
    "state_codes": {str(i): s for i, s in enumerate(STATES)},
    "inactive_values": INACT,
    "reset_values": dict(INACT, o_sts_state=0, o_sts_abort_tgl=0),
    "outputs_per_state": {s: dict(INACT, **SET.get(s, {})) for s in STATES},
    "next_state": [
        "core_rst_n Low: CL_INIT at once (asynchronous), sts_abort_tgl 0, a pending change of the toggle cancelled",
        "en sampled Low at edge k (core_rst_n High): CL_INIT at edge k + 1 (synchronous hold, D5)",
        "CL_INIT: en and init_done sampled High at edge k: CL_STOP at edge k + 1; otherwise CL_INIT (lp_state and "
        "clk_active ignored; init_done read as a level, also after a short disable, D4)",
        "every state but CL_INIT: lp_state LP-11: CL_STOP, before the rules below (D3)",
        "CL_STOP: LP-01: CL_HS_RQST; LP-10: CL_ULPS_RQST; LP-00: CL_STOP (D9)",
        "CL_HS_RQST: LP-00: CL_HS_PRPR; LP-10: CL_WAIT, an abort arc (abort_toggle, D6, D7); LP-01: CL_HS_RQST",
        "CL_HS_PRPR: any line state but LP-11: CL_HS_TERM (one cycle, D9)",
        "CL_HS_TERM: n(k) >= M and clk_active sampled High at k: CL_HS_CLK at k + 1; otherwise CL_HS_TERM "
        "(settle_notation; LP-00, LP-01 and LP-10 no exit; D1, D2, D9)",
        "CL_HS_CLK: clk_active Low: CL_HS_END; otherwise CL_HS_CLK (LP-00, LP-01 and LP-10 no exit, D9)",
        "CL_HS_END: otherwise CL_HS_END (any line state but LP-11, and clk_active, no exit, D9)",
        "CL_ULPS_RQST: LP-00: CL_ULPS; LP-01: CL_WAIT, sts_abort_tgl unchanged (D6); LP-10: CL_ULPS_RQST",
        "CL_ULPS: LP-10: CL_ULPS_EXIT; LP-00, LP-01: CL_ULPS (D9)",
        "CL_ULPS_EXIT: otherwise (LP-00, LP-01, LP-10) CL_ULPS_EXIT (D9)",
        "CL_WAIT: otherwise CL_WAIT",
        "init_done is read only in CL_INIT; clk_active only in CL_HS_TERM and CL_HS_CLK",
    ],
    "legal_arcs": ["CL_INIT to CL_STOP", "CL_STOP to CL_HS_RQST", "CL_STOP to CL_ULPS_RQST",
                   "CL_HS_RQST to CL_HS_PRPR", "CL_HS_RQST to CL_WAIT", "CL_HS_RQST to CL_STOP",
                   "CL_HS_PRPR to CL_HS_TERM", "CL_HS_PRPR to CL_STOP", "CL_HS_TERM to CL_HS_CLK",
                   "CL_HS_TERM to CL_STOP", "CL_HS_CLK to CL_HS_END", "CL_HS_CLK to CL_STOP", "CL_HS_END to CL_STOP",
                   "CL_ULPS_RQST to CL_ULPS", "CL_ULPS_RQST to CL_WAIT", "CL_ULPS_RQST to CL_STOP",
                   "CL_ULPS to CL_ULPS_EXIT", "CL_ULPS to CL_STOP", "CL_ULPS_EXIT to CL_STOP", "CL_WAIT to CL_STOP",
                   "any state to CL_INIT, only as SVA-004 allows: en sampled Low at k, or core_rst_n Low at some "
                   "time in (k, k + 1]"],
    "abort_toggle": "an abort arc is an edge j at which core_rst_n and en are sampled High, sts_state is 2 and "
                    "lp_state is LP-10 (the arc from CL_HS_RQST to CL_WAIT only, D6). The model keeps an expected "
                    "value E, 0 at reset and set to 0 at every fall of core_rst_n, which cancels a pending change. "
                    "For an arc at j it accepts E or not E at j + 1, requires not E at j + 2, then E = not E; it "
                    "requires E at every other edge. en Low neither causes nor cancels a change (D7)",
}

ABS_RE = re.compile(r"(?:^|[\s\"'(\[,;:=])(?:/home/|/tmp/|/opt/|/usr/|/proj/|/mnt/|/var/|~/)")


def fail(msg):
    raise SystemExit(f"build_contract.py: {msg}")


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z§'])", text.strip()) if s]


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield str(k)
            yield from strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v)


def build():
    """The three records as {relative path: text}; every check of the inputs and the records runs here."""
    ss = json.load(open(os.path.join(ROOT, "schemas", "structured_spec.json"), encoding="utf-8"))
    fc = json.load(open(os.path.join(ROOT, "schemas", "final_config.json"), encoding="utf-8"))
    if ss["metadata"]["gate_status"] != "approved" or fc["metadata"]["gate_status"] != "approved" \
            or not fc["metadata"].get("gate_2_approved"):
        fail("Gate 1 and Gate 2 must be approved first")
    if ss["metadata"]["spec_revision"] != fc["metadata"]["spec_revision"]:
        fail("the revisions of the records of Phase 1 and 2 differ")
    spec = ss["source_spec"]
    spec_raw = open(os.path.join(ROOT, spec["file"]), "rb").read()
    if hashlib.sha256(spec_raw).hexdigest() != spec["sha256"]:
        fail(f"{spec['file']} changed since Phase 1: parse it again first")
    ids = [r["req_id"] for r in ss["requirements"]]
    if sorted(ids) != sorted(ROWS) or len(ids) != len(set(ids)):
        fail(f"Phase 1 has {sorted(set(ids) - set(ROWS))} without a row, rows {sorted(set(ROWS) - set(ids))} "
             f"without a requirement")
    for rid, rw in ROWS.items():
        bad = [t for t in rw["tests"] if t not in TESTS] + [p for p in rw["props"] if p not in PROPS] \
            + [d for d in rw["dec"] if d not in DECISIONS]
        if bad:
            fail(f"{rid} names {bad}")
    unused = [t for t in TESTS if not any(t in rw["tests"] for rw in ROWS.values())] \
        + [p for p in PROPS if not any(p in rw["props"] for rw in ROWS.values())] \
        + [d for d in DECISIONS if not any(d in rw["dec"] for rw in ROWS.values())]
    if unused:
        fail(f"{unused} used by no requirement")
    # every decision carries its fields, its options and a standalone explanation
    for d, v in DECISIONS.items():
        missing = [f for f in DEC_FIELDS if not v.get(f) and f != "has_v0_23"] \
            + (["has_v0_23"] if not isinstance(v.get("has_v0_23"), list) else [])
        if missing:
            fail(f"{d} lacks {missing}")
        for label, o in v["options"].items():
            if sorted(o) != ["against", "for", "impact", "rule"] or not all(o.values()):
                fail(f"{d} option {label} needs rule, for, against and impact")
        if CHOSEN.get(d) not in v["options"] or CHOSEN[d] not in v["decision"]:
            fail(f"{d} decides {CHOSEN.get(d)}, which is not one of its options or not in its decision text")
        if v["basis"].split(";")[0] not in BASIS_HEADS:
            fail(f"{d} has the basis {v['basis']!r}")
        if d in ("D1", "D2", "D3", "D9") and not v["basis"].startswith(("derived from the HAS", "fixed by the HAS")):
            fail(f"{d} must be recorded as derived from or fixed by the HAS")
        n = len(sentences(v["explanation"]))
        if not 2 <= n <= 4:
            fail(f"{d} explanation has {n} sentences, not 2 to 4")
        if any(e not in ERRATA for e in v["has_v0_23"]):
            fail(f"{d} cites an erratum that is not in the list")
    # step B of Gate 3a: the reset rule of E2 in the toggle properties, the flow lines D10 rests on
    if E2_TGL not in PROPS["SVA-008"] or E2_TGL not in PROPS["SVA-009"] \
            or "ends at a fall of core_rst_n" not in PROPS["SVA-007"]:
        fail("SVA-007, SVA-008 and SVA-009 must end at a fall of core_rst_n (E2)")
    cited = " ".join(DECISIONS["D10"]["rests_on"])
    if not all(c in cited for c in ("verification_contract.md l.7 ", "verification_contract.md l.10 ",
                                    "verification_contract.md l.27 ", "verification.md l.7 ")):
        fail("D10 must cite verification_contract.md l.7, l.10, l.27 and verification.md l.7")
    # the delta of decision D10: each erratum is in HAS v0.23 where LANDED says (text and figures)
    if sorted(LANDED) != sorted(ERRATA) or not DECISIONS["D10"].get("carried_out"):
        fail("every erratum needs its place in HAS v0.23 (LANDED), and D10 its carried_out")
    norm = {}
    for e, (_, found) in sorted(LANDED.items()):
        absent = LANDED_ABSENT.get(e, {})
        for f in list(found) + list(absent):
            if f not in norm:
                norm[f] = " ".join(html.unescape(open(os.path.join(IP, f), encoding="utf-8").read()).split())
        miss = [p for f, ps in found.items() for p in ps if " ".join(p.split()) not in norm[f]]
        if miss:
            fail(f"erratum {e} is not in HAS {HAS_REV}: {miss}")
        if any(p.lower() in norm[f].lower() for f, ps in absent.items() for p in ps):
            fail(f"erratum {e}: {sorted(absent)} still names {sorted(absent.values())}")
    if f"**{HAS_REV}**" not in norm[SPEC_MD]:
        fail(f"{HAS_DOC} is not {HAS_REV}")
    # E10 closed: Phase 1 flags the rows of Gate 3a decisions, and HAS v0.23 states REQ-092, REQ-477 and REQ-098
    decided = ss["metadata"].get("decided_at_gate_3a") or {}
    if sorted(decided) != sorted(E10_ROWS) or any(
            (re.match(r"decision (D\d+):", decided[r]) or [None, None])[1] not in ROWS[r]["dec"] for r in decided):
        fail(f"E10: metadata.decided_at_gate_3a of Phase 1 names {sorted(decided)}, expected {sorted(E10_ROWS)}, "
             f"each with a decision of its row")
    req_text = {r["req_id"]: r["text"] for r in ss["requirements"]}
    if any(p not in req_text.get(r, "") for r, p in E10_STATED.items()):
        fail(f"E10: {sorted(E10_STATED)} must carry the wording of HAS {HAS_REV} (errata 6 and 7)")
    # second delta of 2026-12-07: REQ-550 stimulated and covered in each of the 10 states other than CL_INIT, with
    # the expected values of reference_model (en sampled Low above LP-11)
    pri = REF["priority"]
    if COV_550 not in ROWS["REQ-550"]["cov"] or "TC-003" not in ROWS["REQ-550"]["tests"] \
            or not TESTS["TC-003"][2].endswith(TC003_EN_LP11) \
            or any(f"{s} (" not in TC003_EN_LP11 for s in STATES[1:]) \
            or "the CL_HS_PRPR case of the REQ-550 part of TC-003" not in " ".join(COMMON_PRE) \
            or not pri.index("en sampled Low") < pri.index("LP-11"):
        fail("REQ-550: TC-003 must reach each of the 10 states other than CL_INIT with en Low and LP-11 at one edge, "
             "the row must carry its coverage point, and reference_model must put en sampled Low above LP-11")
    rt = fc["runtime_values"]["cfg_clk_settle_cyc"]
    rt_values = [v["value"] for v in rt["values"]]
    used_values = {v for t in TESTS.values() for v in t[3]}
    if not used_values <= set(rt_values) or set(rt_values) - used_values:
        fail(f"run-time values of the tests {sorted(used_values)} against Gate 2 {rt_values}")

    reqs = []
    for r in ss["requirements"]:
        rw = ROWS[r["req_id"]]
        note = [f"user decision {d}, {DATE}: {DECISIONS[d]['summary']}" + (D10_DONE if d == "D10" else "")
                for d in rw["dec"]]
        reqs.append({"req_id": r["req_id"], "sources": [f"{spec['file']}, {r['source_section']}"] + rw["src"],
                     "preconditions": COMMON_PRE + rw["pre"],
                     "stimulus": [f"{t}: {TESTS[t][2]}" for t in rw["tests"]],
                     "observable_behavior": rw["obs"], "timing": rw["timing"], "error_recovery": rw["rec"],
                     "test_ids": rw["tests"], "property_ids": rw["props"], "coverage_points": rw["cov"],
                     "assumptions": rw["assume"] + note, "status": "reviewed", "disposition": rw["disp"]})
    ncl = [r["req_id"] for r in reqs if r["status"] == "needs_clarification"]
    if ncl:
        fail(f"rows still needs_clarification: {ncl}")
    for r in reqs:
        for a in r["assumptions"]:
            if a.startswith("user decision") and not re.match(rf"user decision D\d+, {DATE}: ", a):
                fail(f"{r['req_id']} cites a decision without its date: {a[:60]}")

    text = spec_raw.decode("utf-8")
    ports = re.findall(r"^\| `(\w+)` \| (input|output) \| ([^|]+?) \| ([^|]+?) \|",
                       text[text.index("### Ports of the block"):], re.M)
    if len(ports) != 16 or not any(p[0] == "i_core_clk" for p in ports) \
            or not any(p[0] == "i_core_rst_n" for p in ports):
        fail(f"{len(ports)} ports in the table 'Ports of the block', expected 16")
    outputs = [p[0] for p in ports if p[1] == "output"]
    src_ports = ["Part 3, Ports of the block", "Part 3, Table 5-6"]
    role = {"i_en": "lane_enable", "i_init_done": "init_done", "i_lp_state": "line_state",
            "i_clk_active": "clock_activity", "o_sts_state": "fsm_state", "o_sts_abort_tgl": "status_toggle",
            "o_hs_en": "afe_control", "o_term_en": "afe_control", "o_byteclk_en": "byte_clock_enable",
            "i_cfg_clk_settle_cyc": "quasi_static_config"}
    has_raw = open(os.path.join(IP, "doc", "spec.md"), "rb").read()
    fc_raw = open(os.path.join(ROOT, "schemas", "final_config.json"), "rb").read()
    draft = GATE[0] != "approved"

    decision_sources = [
        {"kind": "user_decision", "document": f"Gate 3a of cl_ctrl, decision {d} (decisions.{d} of this contract)",
         "revision": f"Gate 3a, {DATE}", "clauses": v["rests_on"],
         "errata": [made(e) for e in v["has_v0_23"]],
         "profile": None, "sha256": None, "item": d, "decision": v["decision"], "date": DATE, "taken_by": TAKEN,
         "basis": v["basis"]}
        for d, v in DECISIONS.items()]
    e10 = ("E10, closed on 2026-12-07: Phase 1, rebuilt from HAS v0.23 (Gate 1 delta approved 2026-12-07), flags "
           "REQ-446 (decision D7) and the rows of decision D9 (REQ-086, REQ-088, REQ-090, REQ-091, REQ-093, REQ-094) "
           "in metadata.decided_at_gate_3a, and REQ-092, REQ-477 and REQ-098 are now stated by HAS v0.23 (errata 6 "
           "and 7), so no row rests on a reading that Phase 1 does not record; final_config.json keeps its Gate 2 "
           "approval of 2026-12-05 and the configurations and run-time values this contract uses, at spec revision "
           "0.23")
    delta = (f"Delta of contract revision {REVISION} ({DELTA_DATE}, decision D10): HAS {HAS_REV} carries the errata "
             f"1 to 8 (errata_made_in), and Phase 1 was rebuilt from it ({len(ids)} requirements, Gate 1 delta "
             f"approved {DELTA_DATE}, Gate 2 kept); rows are added for REQ-549 to REQ-552, each mapped to tests, "
             f"properties and coverage points that already exist; the decisions D1 to D10 of {DATE} are unchanged, "
             f"the rows cite lines of HAS {HAS_REV} (decision_line_citations), and no expected value, property, "
             f"test stimulus or inspection check changes. "
             f"Second delta of {DELTA_DATE}, decided by the hardware owner after approving the first one that day "
             f"with the condition that REQ-550 be measured in Phase 5, where a probe on the ports found en sampled Low "
             f"at the same edge as LP-11 only in CL_STOP: TC-003 gains a directed part for the 10 states other than "
             f"CL_INIT, REQ-550 gains the coverage point '{COV_550[len('COVBIN '):]}', and the hold precondition names "
             f"the CL_HS_PRPR case of that part as a stress part; the expected values are those of reference_model, "
             f"unchanged, and no property, decision or inspection check changes. ")
    record = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "contract_revision": REVISION,
                           "spec_revision": ss["metadata"]["spec_revision"], "config_revision": "0.1",
                           "status": "draft" if draft else "approved", "created_at": DELTA_DATE},
              "golden_sources": [
                  {"kind": "design_spec", "document": spec["file"], "revision": ss["metadata"]["spec_revision"],
                   "clauses": ["Part 2", "Part 3", "Part 4", "Part 5", "Part 6 (clock and reset of the block)",
                               "Part 7"],
                   "errata": [], "profile": None, "sha256": spec["sha256"]},
                  {"kind": "design_spec", "document": HAS_DOC, "revision": HAS_REV,
                   "clauses": ["2.1 (Table 2-1)", "Table 3-2", "4.1 (Table 4-2, toggle synchronizer)",
                               "4.2 (Table 4-3)", "4.3 (clock activity, design note on the termination enable)",
                               "4.4 (Table 4-4 and the bullets after it, l.499-507)", "4.5 (Table 4-5)", "4.7", "4.9",
                               "4.10", "5.1 (Table 5-1, LP outputs, clock lane)", "5.3 (Table 5-4)",
                               "5.4 (Tables 5-5, 5-6 and 5-9, conventions l.1127-1134)", "Table 6-1", "Table 6-2",
                               "Table 6-3", "Chapter 8", "Table 9-1 (K6, K9)", "Appendix A", "Appendix B (Table B-1)",
                               "Figure 2-2", "Figure 4-4", "Figure 5-7", "Figure 5-8"],
                   "errata": [], "profile": None, "sha256": hashlib.sha256(has_raw).hexdigest()},
                  {"kind": "approved_config", "document": "schemas/final_config.json", "revision": "Gate 2",
                   "clauses": ["verification_configurations", "runtime_values"], "errata": [], "profile": None,
                   "sha256": hashlib.sha256(fc_raw).hexdigest()},
                  {"kind": "user_decision", "document": "schemas/final_config.json", "revision": "Gate 2, 2026-12-05",
                   "clauses": ["runtime_values.cfg_clk_settle_cyc: 0 kept; oracle: CL_HS_TERM lasts at least "
                               "clk_settle_cyc cycles and ends once the clock is active"],
                   "errata": [], "profile": None, "sha256": None}] + decision_sources,
              "interface_contract": {
                  "interface_name": "cl_ctrl_dut",
                  "description": "the ports of m_ftel_dphy_rx_cl_ctrl (Part 3, Table 5-6), single clock core_clk; "
                                 "line states and state codes as in reference_model",
                  "clocks_resets": [{"name": "i_core_clk", "role": "clock", "polarity": None, "sources": src_ports},
                                    {"name": "i_core_rst_n", "role": "reset", "polarity": "active_low",
                                     "sources": src_ports + ["Table 4-3: asynchronous assertion, synchronous "
                                                             "release"]}],
                  "signals": [{"name": n, "direction": d, "width": w.strip(),
                               "protocol_role": role.get(n, "ppi_status"), "sources": src_ports}
                              for n, d, w, _ in ports if n not in ("i_core_clk", "i_core_rst_n")],
                  "parameters": []},
              "requirements": reqs,
              "reference_model": REF,
              "decision_line_citations": DEC_LINES,
              "decisions": {d: {**v, "option": CHOSEN[d], "date": DATE, "taken_by": TAKEN,
                                "has_v0_23": [made(e) for e in v["has_v0_23"]],
                                "affects": [r for r in ids if d in ROWS[r]["dec"]]}
                            for d, v in DECISIONS.items()},
              "errata_made_in": {str(e): f"HAS {HAS_REV}, {LANDED[e][0]}" for e in sorted(LANDED)},
              "approval": {"status": GATE[0], "approved_at": GATE[1],
                           "decision_note": ("Gate 3a asked of the hardware owner. " if draft
                                             else f"Gate 3a, approved {GATE[1]}. ") + delta + GATE_HISTORY + e10}}
    jsonschema.validate(record, json.load(open(SCH)))
    gs = [g for g in record["golden_sources"] if g["kind"] == "user_decision" and g.get("item")]
    if sorted(g["item"] for g in gs) != sorted(DECISIONS) or any(
            not (g["decision"] and g["date"] == DATE and g["taken_by"] == TAKEN and g["clauses"] and g["basis"])
            for g in gs):
        fail("every decision needs exactly one complete user_decision entry in golden_sources")

    per_test = {t: v[3] for t, v in TESTS.items()}
    configs = [dict(c, runtime_values={"cfg_clk_settle_cyc": {
        "width": rt["width"], "default": rt["default"], "primary": 33, "quasi_static": rt["quasi_static"],
        "values": rt["values"],
        "how": "written while en is Low (never while it is High); a test with several values takes them in the "
               "order given, each for its own part of the stimulus; a test with one value keeps it for the whole run",
        "per_test": per_test}}) for c in fc["verification_configurations"]]
    plan = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "contract_revision": REVISION, "approved_at": GATE[1],
                         "configurations": configs, "environment": COMMON_PRE},
            "tests": [{"tc_id": t, "file": f"src/tb/tests/{f}.svh", "title": title, "stimulus": stim,
                       "cfg_clk_settle_cyc": vals, "req_ids": [r for r in ids if t in ROWS[r]["tests"]]}
                      for t, (f, title, stim, vals) in TESTS.items()],
            "properties": [{"id": p, "check": what, "req_ids": [r for r in ids if p in ROWS[r]["props"]]}
                           for p, what in PROPS.items()]}

    # ---- work/unit_draft.json: the inspection of unit.json for Phase 4 ----
    checks = {"REQ-047": ["one_clock_domain", "clock_edges"],
              "REQ-098": ["outputs_registered", "no_other_process", "lint_clean"],
              "REQ-442": ["module_files", "no_foreign_instance", "port_names", "ports_match_spec"],
              "REQ-446": ["outputs_registered"],
              "REQ-469": ["ports_match_spec", "clock_edges"],
              "REQ-470": ["ports_match_spec", "clock_edges", "no_reset_sync"]}
    for rid in ("REQ-471", "REQ-472", "REQ-473", "REQ-474", "REQ-475", "REQ-476", "REQ-477", "REQ-478", "REQ-479",
                "REQ-480"):
        checks[rid] = ["ports_match_spec"]
    # port names as the table "Ports of the block" of the unit specification gives them (decision D8)
    registered_ports = {"REQ-098": [p for p in outputs if p in OUTS],
                        "REQ-446": [p for p in outputs if p == "o_sts_abort_tgl"]}
    not_verified = {
        "REQ-047": ["the frequency of 200 MHz and the free-running system clock are properties of the clock source "
                    "and of timing closure: the bench runs core_clk at 5 ns and the block counts cycles only; the "
                    "other blocks the requirement names (No. 1, 3, 6 and 8) and the oversampling of escape reception "
                    "are outside this unit"],
        "REQ-057": ["the rule binds the software and Block No. 8: the bench changes cfg_clk_settle_cyc only while en "
                    "is Low (SVA-012), so the behaviour of the block for a change while en is High, which the HAS "
                    "does not specify, is not checked"],
        "REQ-061": ["the three destination cycles are a constraint of the toggle synchronizer of Block No. 8, checked "
                    "with that block (cfg_status); at the level of the IP not verified by the flow (no chapter 8 "
                    "item names it); this unit checks its own toggle: changes in the windows of different abort "
                    "arcs, at least three edges apart, with CL_STOP between the arcs (SVA-009)"],
        "REQ-063": ["the PPI outputs of the clock lane while it is disabled pass through the gating of Block No. 7 "
                    "(§4.9): they are exercised at the level of the IP by the chapter 8 scenario 'Enables, also "
                    "changed during a burst', and the HAS does not state whether the PPI monitor of chapter 8 checks "
                    "their inactive values (Table 4-3); this unit checks its own part, CL_INIT and the inactive "
                    "values of its outputs while en is Low",
                    "the AFE enables at the AFE ports pass through Block No. 1 (§4.3): no chapter 8 item checks them "
                    "while the lane is disabled, so that part of the shutdown is not verified by the flow; HAS v0.23 "
                    "added to chapter 8 only the re-initialization at the PPI (erratum 8), and no item for the AFE "
                    "enables"],
        "REQ-084": ["conformance of Table 4-4 to the CIL-SCNN of D-PHY [1] is a review of the HAS, not a check of the "
                    "RTL: this unit is checked against Table 4-4"],
        "REQ-085": ["the count of tinit_cyc cycles of LP-11 is made by Block No. 6 (§4.7) and checked with that "
                    "block; this unit checks that CL_INIT ignores the line state until init_done"],
        "REQ-098": ["Block No. 1 passes cl_hs_en and cl_term_en to the AFE pins without a further register (§4.3, "
                    "Table 5-5), and Block No. 7 gates the PPI flags combinationally (§4.9): glitch-freedom at the "
                    "AFE pins and at the PPI is outside this unit and no chapter 8 item checks it, so it is not "
                    "verified by the flow; it is to be checked with afe_adapter and ppi_out; HAS v0.23 added no "
                    "IP-level item for it (erratum 8 was made without the optional structural or glitch item)",
                    "o_sts_state: the HAS demands no register (§5.4 l.1127-1130; Block No. 8 reads it without a "
                    "synchronizer, §4.10 l.923); its driver is not inspected (user decision D8, 2026-12-05); its "
                    "value is checked at every edge by SVA-002, SVA-003 and SVA-005",
                    "zero-delay simulation cannot tell a register from a decode of registers: the structure of the "
                    "seven outputs rests on the per-port inspection (outputs_registered on the ports of "
                    "registered_ports)"],
        "REQ-101": ["the start of rxbyteclkhs within about one byte clock after cl_rxclkactivehs rises is made by the "
                    "clock gate of Block No. 1 (§4.3), checked with that block, and at the level of the IP by the "
                    "PPI monitor of chapter 8 (the relations of Figure 5-7, HS clock start and stop)"],
        "REQ-102": ["the clock-activity detection (two toggles of the DDR clock, a window of 8 core_clk cycles) and "
                    "the clock gate of rxbyteclkhs are in Block No. 1, checked with that block"],
        "REQ-103": ["the bound of 60 ns from the last DDR clock edge at every rate (TCLK-MISS) needs the detection of "
                    "Block No. 1 and the DDR clock: checked at the level of the IP (chapter 8, clock-activity "
                    "detection at 80, 800 and 1600 Mb/s); this unit checks its part, one core_clk cycle from "
                    "clk_active Low to cl_rxclkactivehs Low (SVA-011)"],
        "REQ-446": ["the turning of each change of sts_abort_tgl into one event is made by Block No. 8 (§4.10), "
                    "checked with that block; this unit checks the source half, exactly one inversion per aborted HS "
                    "request, and that its driver is a flip-flop (user decision D8)"],
        "REQ-551": ["the status event itself, a change of sts_abort_tgl turned into the sticky bit cl_abort and the "
                    "counter CNT_CL_ABORT (Table 6-2), is made by Block No. 8 (§4.10), checked with that block; this "
                    "unit checks the source half: exactly one change of sts_abort_tgl per aborted HS request and none "
                    "on any other exit (SVA-008), with no other output change (SVA-003)"],
        "REQ-552": ["that Block No. 8 counts nothing while sts_abort_tgl does not change is checked with that block "
                    "(§4.10); this unit checks that the toggle does not change when CL_HS_RQST ends on LP-11 or "
                    "CL_ULPS_RQST is left on LP-01 (SVA-008 (b))"],
        "ports": ["the other end of each port (column From / to of Table 5-6) is a connection of the receiver core: "
                  "not verified by the flow (no chapter 8 item checks the connections of the core); this unit "
                  "checks the name, the direction and the width (ports_match_spec) and the behaviour at the port"],
    }
    unit_draft = {"tests": [TESTS[t][0] for t in TESTS],
                  "inspection": {"checks": dict(sorted(checks.items())),
                                 "registered_ports": registered_ports,
                                 "not_verified": not_verified}}
    # RD-20: only allowed checks, outputs_registered only where the HAS demands registers, per port
    named = {c for cs in checks.values() for c in cs}
    if named - RD20_ALLOWED or named & RD20_NEVER:
        fail(f"checks outside RD-20: {sorted((named - RD20_ALLOWED) | (named & RD20_NEVER))}")
    with_or = sorted(r for r, cs in checks.items() if "outputs_registered" in cs)
    if with_or != sorted(registered_ports) or with_or != ["REQ-098", "REQ-446"]:
        fail(f"outputs_registered on {with_or}, registered_ports on {sorted(registered_ports)}")
    if sorted(registered_ports["REQ-098"]) != sorted(OUTS) or registered_ports["REQ-446"] != ["o_sts_abort_tgl"] \
            or any(p not in outputs for ps in registered_ports.values() for p in ps) \
            or "o_sts_state" in {p for ps in registered_ports.values() for p in ps}:
        fail("registered_ports must name the seven outputs of Table 4-4 and o_sts_abort_tgl, ports of the unit")
    insp = sorted(r for r in ids if (ROWS[r]["disp"] or "").startswith(INSPECT))
    if insp != sorted(checks):
        fail(f"rows with inspection {insp} against unit_draft checks {sorted(checks)}")
    if any(ROWS[r]["disp"] != INSPECT_PORTS for r in registered_ports):
        fail("the rows of registered_ports must carry the per-port disposition")
    if set(not_verified) - set(ids) - {"ports"}:
        fail(f"not_verified names {sorted(set(not_verified) - set(ids) - {'ports'})}")
    for k, texts in not_verified.items():
        for t in texts:
            if "level of the IP" in t and "chapter 8" not in t and "not verified by the flow" not in t:
                fail(f"not_verified {k} claims the level of the IP without a chapter 8 item")

    out = {}
    recorded = {v["decision"] for v in DECISIONS.values()}
    for name, data in zip(OUT_FILES, (record, plan, unit_draft)):
        txt = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        if chr(0x2014) in txt or chr(0x2013) in txt:
            fail(f"an em or en dash in {name}")
        home = os.path.expanduser("~")
        for s in strings(data):
            if ABS_RE.search(s) or ROOT in s or IP in s or (home not in ("", "/") and home in s) \
                    or "gate3a_review" in s:
                fail(f"an absolute path or a review-folder path in {name}: {s[:80]}")
            if "f + max(M, a + 1)" in s and "stay" not in s:
                fail(f"f + max(M, a + 1) without 'staying High' in {name}: {s[:80]}")
            if "stays High" in s and "f + a" in s and "until code 5 is shown" not in s:
                fail(f"a definition of a without 'until code 5 is shown' in {name}: {s[:80]}")
            if "is provisional" in s:
                fail(f"a stale 'is provisional' in {name}: {s[:80]}")
            # the delta of HAS v0.23: no erratum left as planned, the v0.22 lines named only by the one statement;
            # the decision texts are kept as recorded on 2026-12-05
            if s not in recorded and (any(w in s for w in ("planned HAS v0.23", "proposed for HAS v0.23",
                                                           "erratum 8 proposes", "not fixed now"))
                                      or ("DRAFT v0.22" in s and s != DEC_LINES)):
                fail(f"a stale reference to HAS v0.22 or to a planned v0.23 in {name}: {s[:80]}")
        out[name] = txt
    summary = (f"schemas/verification_contract.json: {len(reqs)} requirements, "
               f"{sum(1 for r in reqs if r['status'] == 'reviewed')} reviewed, {len(ncl)} needs_clarification, "
               f"{len(TESTS)} tests, {len(PROPS)} properties, {sum(1 for r in reqs if r['assumptions'])} with "
               f"assumptions, {len(DECISIONS)} decisions on "
               f"{sum(1 for r in ids if ROWS[r]['dec'])} rows ({len(gs)} user_decision sources), inspection {insp}, "
               f"gate {GATE[0]}; schemas/selected_testplan.json; work/unit_draft.json: "
               f"{len(checks)} requirements by inspection, registered_ports "
               f"{ {k: len(v) for k, v in registered_ports.items()} }")
    return out, summary


first, summary = build()
second, _ = build()
if first != second:
    fail("two builds in one run differ: the records are not reproducible")
for name, txt in first.items():
    with open(os.path.join(ROOT, name), "w", encoding="utf-8") as fh:
        fh.write(txt)
print(summary + "; two builds identical")
