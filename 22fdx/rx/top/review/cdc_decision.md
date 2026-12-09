# CDC decision: finding C1 and the dl_enable item (critic round, 2026-12-09)

Inputs: `explore/cdc_rdc_review.md` (C1, note B1), `explore/rtl_review.md` (items 4, 9), RTL `logical/m_ftel_dphy_rx_top_gpio_out.sv`,
`logical/m_ftel_dphy_rx_top_wrap.sv`, `logical/m_ftel_dphy_rx_top_regs.sv`; core (read only) `m_ftel_dphy_rx_ppi_out.sv`,
`m_ftel_dphy_rx_dl_ctrl.sv`, `m_ftel_dphy_rx_timing_init.sv`, `m_ftel_dphy_rx.sv`, `m_ftel_dphy_rx_wrap.sv`; macro HAS
`spec.md` of the RX top in the fu3_dphy repository (working-tree v0.6 draft). Push mode: this recommendation is taken.

Result: **dl_enable item: (a), a software rule in the macro HAS. C1: (c), accept with a Table 4-2 line and a CDC waiver; no
RTL change.** Confidence: HIGH on the claim check (RTL read line by line), MED on the glitch size and probability (inferred,
no gate-level run), HIGH on the choices.

## 1. Claim check

**C1** [verified]
- Path: `dl_ctrl` flip-flops `reg_stopstate`, `reg_ulpsactivenot`, `reg_rxulpsesc`, `reg_rxtriggeresc`, `reg_erresc`,
  `reg_errcontrol` (dl_ctrl.sv:245-292, outputs :309-314) -> one 2-input gate each with `w_dl_en` (ppi_out.sv:107-112;
  `w_dl_en` is the flip-flop `u_timing_init_0.g_lane[x].u_sync_0.reg_sync[1]`) -> core wrapper, no logic -> top wrapper
  :433-438 -> synchronizer inputs gpio_out.sv:137-160. The claim is right: the synchronizers see one gate of two `core_clk`
  flip-flops, 9 per lane, 36.
- When it can glitch (both gate inputs change on one `core_clk` edge; a change of one input alone is clean):
  - `dl_en` rises: no. On that edge the flags are loaded from `w_state_nxt` computed with the old enable (Low), which
    holds the lane in DL_INIT (dl_ctrl.sv:162-163), so they do not change.
  - `dl_en` falls: yes. On that edge the flags still follow the line (computed with the old enable, High), so a flag
    change of the lane can land on the same edge: an AND flag rising while `dl_en` falls (static-0 hazard), or
    `ulpsactivenot` falling (ULPS entry) while `dl_en` falls (static-1 hazard).
  - `rst_n` or a PHY reset: no. Both inputs move to the inactive value, so the output is monotonic.
- So the only trigger is **software clearing `dl_enable_x` on the `core_clk` edge where that lane's FSM changes a flag**.
  The review's "at a lane enable change" is narrower in fact: only at a disable.
- What can reach the pins [inferred]: a pulse of the order of the clock skew plus clock-to-output difference of the two
  flip-flops (sub-ns). The first synchronizer flip-flop takes it with a probability of about pulse width / byte period
  (below 1 % at the byte clock of at most 50 MHz used with the GPIO output). Then one byte clock of a wrong value on one LP
  data pin (only while the code is not 100, 101 or 110) or on the Stop pin, `PARA_SYNC_STAGES` + 2 byte clocks after the
  disable. Debug pins only; `PPI_STATUS` is not affected (same-domain path, timed by STA).

**dl_enable item (note B1)** [verified]
- ppi_out.sv:119-125 gates the byte-clock outputs of Block No. 4 with `w_dl_en` (`core_clk`); gpio_out.sv:172-174
  registers them on `rxbyteclkhs` with no synchronizer (8 Ac_unsync02).
- It changes apart from the byte clock when `dl_en` falls during a burst. When `dl_en` rises nothing changes: Block No. 4
  of the lane has been held cleared (timing_init.sv:179, :201), so the gated inputs are 0 on both sides.
- Not in the review: `cl_enable` = 0 also clears Block No. 4 of every lane asynchronously (`reg_hs_lane_en` =
  `w_dl_en` AND `w_cl_en`, timing_init.sv:201) while `dl_en` stays High, so the ungated HS outputs change apart from the
  byte clock too. `cl_enable` = 0 also stops the byte clock, with the short last High phase of rtl_review item 9.
  `forcerxmode_x` does not clear Block No. 4, so it is not concerned.
- Effect at the pins: one sample of that lane's code and data can be wrong (mixed old and new bits, for example code 111
  or a partial byte). It comes at the cut of a burst that the disable destroys anyway. `reg_flags` has one byte clock to
  settle before `reg_lane_*` (at least 20 ns at GPIO rates, minus the decode).
- **C1 can happen only on a write of `PPI_CTRL` that clears `dl_enable_x`, which also triggers the dl_enable item.**
  A rule that covers the dl_enable item at the pins also covers C1.

## 2. Matrix: dl_enable item (decided first, C1 depends on it)

Weights: correctness at the GPIO pins 0.35, CDC sign-off at the SoC level 0.20, change size and risk 2 days before the
netlist 0.25, latency or spec impact 0.10, area 0.10. Scores 1 (worst) to 5.

| Criterion | W | (a) software rule in the macro HAS | (b) change in the top | (c) core change by its owner |
|---|---|---|---|---|
| Pins | 0.35 | 4: clean when the rule is kept; else one wrong sample of a burst already cut | 3: a mask driven by a byte-clock copy of `PPI_CTRL` races the core's own enable synchronizer (two synchronizers, two clocks); it needs a timed window and new tests | 5 |
| CDC sign-off | 0.20 | 4: 8 Ac_unsync02 waived on a written rule, the same kind as W5 (quasi-static) | 2: the gated path stays unsynchronized to the tool, plus a new qualifier | 5 |
| Change and risk | 0.25 | 5: text only, netlist unchanged | 2: new logic in Block No. 6, new verification | 1: the core is signed off (Gate 5, full regression) and on the FPGA branch; breaks "used unchanged" (4.4) |
| Latency, spec | 0.10 | 4: one sentence that extends the existing `PHY_RST` rule; 2 more SPI frames per `PPI_CTRL` write | 4 | 4: core HAS 4.9 changes |
| Area | 0.10 | 5 | 4 | 4 |
| **Score** | | **4.35** | 2.75 | 3.80 |

**Choice (a).** The rule covers every `PPI_CTRL` write (one sequence for software, and it covers `cl_enable` as well as
`dl_enable_x`). Timing [inferred from the RTL]: after a `PPI_CTRL` write, the pins settle within 3 `core_clk` cycles plus
`PARA_SYNC_STAGES` + 1 byte clocks, at most 0.32 us at 80 Mb/s. One SPI write frame is 40 SCK cycles, at least 1.6 us
(Table 5-3, Table B-1). So "in a later SPI frame" is enough in both directions.
(c) stays a later item for the core owner, after the hand-over: gate the HS outputs with a byte-clock copy of `dl_en`.

## 3. Matrix: C1

| Criterion | W | (a) one `core_clk` flip-flop per flag in Block No. 6 | (b) the stage in Block No. 5 (new 36 flip-flops, or its existing PPI-status flip-flops, regs.sv:220-224, 263-273) | (c) accept: Table 4-2 line + waiver |
|---|---|---|---|---|
| Pins | 0.35 | 5 | 5 | 4.5: with rule 2(a) the only trigger falls inside a `gpio_out_en` = 0 window, so the output registers hold 0. Without the rule, the same write already spoils one sample through the dl_enable item, so (a) and (b) do not improve what the HAS can promise |
| CDC sign-off | 0.20 | 5 | 5 | 3: 36 Ac_glitch03 waived, with a reason that names the one trigger and the rule |
| Change and risk | 0.25 | 3: Block No. 6 gets `core_clk` and its reset (two domains, 4.2 text), rerun lint, simulation, CDC, synthesis and LEC | 2.5: two blocks plus 36 new wrapper nets, the Figure 2-1 arrow, and the status path tied to the GPIO path | 5: no netlist change |
| Latency, spec | 0.10 | 4: +1 `core_clk` (5 ns) on the LP and Stop latency, 3 text places | 3: +2 `core_clk` (10 ns) with the reuse, 4 text places and a figure | 5 |
| Area | 0.10 | 4: 36 flip-flops | 5 (reuse) / 4 | 5 |
| **Score** | | 4.30 | 4.18 | **4.43** |

Gate from the working contract ("RTL change only for a bug or a function change"): once rule 2(a) is in the HAS, C1 has no
effect at the pins. An RTL stage would then only satisfy the tool. That gate agrees with the score.
**Choice (c).** Fallback: if the SoC CDC owner rejects an Ac_glitch03 waiver, apply (a) as sketched in section 5.

## 4. Edits (chosen): no RTL edit

**Macro HAS `spec.md` of the RX top (fu3_dphy, v0.6 draft):**
1. Line 167, Table 4-2 row 2, Method column, replace with:
   "`PARA_SYNC_STAGES` flip-flops each; levels. The receiver core gates each LP flag and `stopstate_x` with its
   synchronized `dl_enable_x`, so a flag can glitch on the `core_clk` edge where `dl_enable_x` falls; the rule of
   section 4.7 holds the pins at 0 then"
2. After line 171, new Table 4-2 row:
   "| Receiver core → `rxbyteclkhs` registers of Block No. 6 | HS flags and `rxdatahs_x`: gated inside the receiver core
   with its `core_clk` copy of `dl_enable_x`, and cleared when `cl_enable` or `dl_enable_x` falls | None: they change apart
   from `rxbyteclkhs` only after a write of `PPI_CTRL`; the rule of section 4.7 holds the pins at 0 then |"
3. Lines 274-275, section 4.6, `PPI_CTRL` bullet, append: "Software writes it only while `gpio_out_en` = 0 (section 4.7)."
4. Lines 299-300, section 4.7, replace "Before it writes `PHY_RST`, software clears `gpio_out_en`, so the GPIO output stops
   without a glitch first." with:
   "Before it writes `PHY_RST` or `PPI_CTRL`, software clears `gpio_out_en`, so the GPIO output stops without a glitch
   first, and it sets `gpio_out_en` again in a later SPI frame. A write of `PPI_CTRL` while `gpio_out_en` = 1 can give
   one wrong sample on the pins of a lane whose enable falls (Table 4-2)."
5. Line 15, v0.6 revision row, append: "; software writes `PPI_CTRL` only while `gpio_out_en` = 0, and Table 4-2 lists the
   two crossings of the receiver core into Block No. 6 that this rule covers (§4.6, §4.7, Table 4-2)".

**CDC flow (`work/cdc/cdc_waiver_top.sgdc`; not RTL):**
- W6, Ac_glitch03, 36: to `u_gpio_out_0.g_lane[*].g_lp_sync[*].u_sync_0` and `u_gpio_out_0.g_lane[*].u_sync_stop_0`. Reason:
  "Source is one gate of a `core_clk` flag flip-flop and the synchronized `dl_enable_x` (core ppi_out). Both change on one
  edge only when `dl_enable_x` falls. Macro HAS 4.7: `PPI_CTRL` is written only with `gpio_out_en` = 0, so the output
  registers hold 0. Table 4-2 row 2."
- W7, Ac_unsync02, 8: from `u_rx_core_0.u_dphy_rx_0.u_timing_init_0.g_lane[*].u_sync_0.reg_sync[1]` to
  `u_gpio_out_0.g_lane[*].reg_flags` and `reg_data`. Reason: "Macro HAS 4.7 rule, Table 4-2 new row." If a rerun with the
  core resets declared shows Ar_resetcross01 into the same registers (the `cl_enable` clear of Block No. 4), give it the same
  reason [check].

## 5. Fallback sketch for C1 (only if W6 is rejected)

- gpio_out.sv after line 47: `input logic i_core_clk, input logic i_core_rst_n,`. Per lane after line 138:
  `logic [C_LP_W-1:0] reg_lp_core; logic reg_stop_core;` and an `always_ff @(posedge i_core_clk or negedge i_core_rst_n)`
  that loads `reg_lp_core <= w_lp; reg_stop_core <= i_stopstate[gl];` (reset `'0`). Line 147 takes `reg_lp_core[gb]`, line 158
  takes `reg_stop_core`. Header line 22: `core, byte`.
- wrap.sv after line 424: `.i_core_clk (w_core_clk), .i_core_rst_n (w_core_rst_n),`.
- HAS: 4.2 (Block No. 6 has `core_clk` flip-flops on the `core_clk` reset), 4.7 lines 293-294 and 5.2 line 375 (latency
  1 `core_clk` + `PARA_SYNC_STAGES` + 2 byte clocks), Table 4-2 row 2 ("one `core_clk` flip-flop, then ...").
- Then the full retest: lint, the macro bench, CDC, synthesis, LEC.

## 6. Anything else before the netlist goes to physical design

**No other RTL fix.** Flow and documentation items for the hand-over:
1. The HAS edits of section 4 go in before W6 and W7, so that the waivers cite text that exists.
2. sgdc: `-edge` for the 4 virtual clocks (Ac_clockperiod01). Extend W5 to Ac_datahold01a (24). Add W6 and W7. Waive
   Reset_sync04 (12) under 4.2 (one reset synchronizer per clock; `pll_clk` and `core_clk` share one tool domain).
3. One rerun of cdc_setup_check, cdc_verify_struct, cdc_verify and rdc_verify_struct. Target: 0 unwaived items owned by
   the top. Record the counts in cdc_rdc_review.md. If the rerun misses the hand-over, the D2 note says so.
4. The hand-over lists the core-owned items as carried, not blocking: Ac_cdc01a 18, Ac_conv02 6, Ar_resetcross01 288 and
   the tool-setup items (SDC_35/36 14, Setup_blackbox01 5, Ac_clockperiod03 1).
   Ar_resetcross01 is new to the core, whose RDC run declared no reset. It goes to the core owner as a review item, not a
   change [inferred benign: the datapath registers without reset are overwritten before the next valid byte].
5. Tell the FPGA team the `PPI_CTRL` rule with the hand-over: it changes their bring-up sequence. This is a notice, not a
   decision made for them.
6. Bench [check]: tb_top writes `PPI_CTRL` with `gpio_out_en` = 1 (lines 347, 551-560, 586, 886). That is harmless while
   the byte clock is stopped. Confirm that no test clears an enable during a burst with the GPIO output on, or mark that
   test as the documented exception.
