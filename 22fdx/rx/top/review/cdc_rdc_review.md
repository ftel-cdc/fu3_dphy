# CDC and RDC review of the DPHY-RX macro top (before the first PD netlist)

Date: 2026-12-09. Design: `$FTEL_RTL_WORK/rx_top` (top `m_ftel_dphy_rx_top_wrap`, simulation/lint view `logical/filelist_sim.f`,
receiver core from the `22fdx/rx/digital` working tree). Constraints: `sdc/m_ftel_dphy_rx_top_wrap.sdc` v0.2. Spec: HAS of the macro
`22fdx/rx/top/doc/spec.md` v0.6 draft (4.1 Table 4-2, 4.2, 4.6, 4.7, Table B-1; line numbers below are those of that file).
Tool: SpyGlass X-2025.06-SP2, methodology block/rtl_handoff, `spyglass -shell -tcl` as the core's tool flow does. One job at a
time; no license wait was needed. Decision on C1 and the dl_enable item: `explore/cdc_decision.md` (no RTL change).
Confidence: MED (see section 7).

## 1. Setup used

| Item | Value |
|---|---|
| Core reference | `22fdx/rx/digital/cdc/cdc.sgdc` + `cdc_waiver.sgdc`, `rdc/rdc.sgdc` + `rdc_waiver.sgdc` (read only). Core goals: `cdc/cdc_verify`, `rdc/rdc_verify_struct` (IP tool flow config). Core waiver files hold no waiver ("none yet"). Last core reports: 2026-11-27, before the m_ftel_ rename |
| Macro goals run | `cdc/cdc_setup_check`, `cdc/cdc_verify_struct`, `cdc/cdc_verify` (one job, `work/cdc/run_cdc.tcl`); `rdc/rdc_verify_struct` (`work/rdc/run_rdc.tcl`) |
| sgdc | `work/cdc/cdc.sgdc`, `work/rdc/rdc.sgdc` (same content): `current_design m_ftel_dphy_rx_top_wrap`, `sdc_data` of the macro sdc, plus the macro constraints below |
| AFE placeholder | `set_option stop m_ftel_dphy_rx_top_afe_core` (black box, ports kept). `o_hs` of `u_afe_pair_cl/u_dont_touch_afe_core` = ddr_clk (create_clock of the sdc, propagated, domain d0). `o_lp_dp/o_lp_dn`: `abstract_port -clock lp_async` (virtual clock, own domain). Data-lane `o_hs`: `abstract_port -clock ddr_vclk` (virtual, domain d0). `i_hs_en/i_term_en`: `abstract_port -clock core_vclk` (virtual, domain d1) |
| SPI pins | `input -clock spi_async` (virtual clock, own domain) |
| Virtual clocks | period and `-edge` (50 % duty), sdc time unit: spi_async 40000 (Table B-1 SCK minimum 40 ns), lp_async 100000 (⚠️ assumption: LP state at least 50 ns, TLPX minimum of D-PHY), ddr_vclk 1116.071411 (= ddr_clk), core_vclk 5000 |
| Reset | `reset -name i_dphy_rx_top_rst_n -value 0 -async` (4.2) |
| Domains seen | d1 = pll_clk + core_clk (core_clk derived through the divider flip-flop), d0 = ddr_clk + byte_clk + forwarded clock, lp_async, spi_async |
| Waivers | `work/cdc/cdc_waiver_core.sgdc` (carried from the core: empty, the core has none), `work/cdc/cdc_waiver_top.sgdc` (10 waive lines, W1-W8, section 5), `work/rdc/rdc_waiver_core.sgdc` (empty), `work/rdc/rdc_waiver_top.sgdc` (none) |
| Reports | `work/cdc/cdc_setup_check.rpt`, `work/cdc/cdc_verify_struct.rpt`, `work/cdc/cdc_verify.rpt`, `work/rdc/rdc_verify_struct.rpt`; logs `work/cdc/sg_cdc.log`, `work/rdc/sg_rdc.log` |

Setup fixes made during the work (class d): the virtual clocks first had no period, which failed the fast-to-slow data-hold
check on the three SPI pins (Ac_cdc01a x3) and gave Ac_clockperiod01; periods, then edges, were added. abstract_port cannot
take an sdc clock tag, so ddr_vclk and core_vclk are put in the sdc domains d0/d1 by name (depends on the sdc2sgdc domain
naming ⚠️).

## 2. Goal results

Final run (2026-12-09, after the decision of `cdc_decision.md`): before = messages generated, after = messages reported
after the waivers. E/W = Errors/Warnings; Infos are counted in the totals only.

| Goal | Before: total (E / W) | Waived (E / W / I) | After: total (E / W) | After, owned by the top |
|---|---|---|---|---|
| cdc/cdc_setup_check | 53 (14 / 5) | 0 | 53 (14 / 5) | 0 design items; 19 tool-setup items (section 6) |
| cdc/cdc_verify_struct | 299 (62 / 76) | 113 (48 / 65 / 0) | 186 (14 / 11) | 0 design items; 19 tool-setup items |
| cdc/cdc_verify | 345 (29 / 140) | 137 (12 / 113 / 12) | 208 (17 / 27) | 0 design items; 20 tool-setup items |
| rdc/rdc_verify_struct | 336 (302 / 5) | 0 | 336 (302 / 5) | 0 design items; 19 tool-setup items |

Earlier runs of the same day, for the record:

| Run | cdc_verify_struct | cdc_verify | rdc_verify_struct |
|---|---|---|---|
| 1: virtual clocks without period, no waiver | 299 (62 E / 76 W), 0 waived | 309 (31 E / 114 W), 0 waived | not run |
| 2: periods, W1-W5 | 299, 57 waived, 242 reported (58 E / 23 W) | 346, 57 waived, 289 reported (26 E / 85 W) | 336, 0 waived (302 E / 5 W) |
| 3 (final): edges, W5 extended, W6-W8 | 299, 113 waived, 186 reported (14 E / 11 W) | 345, 137 waived, 208 reported (17 E / 27 W) | 336, 0 waived (302 E / 5 W) |

Everything left after the final run is either inside the receiver core or a tool-setup item: section 6. The core's own
cdc_verify run (2026-11-27) had 188 messages, none waived.

## 3. Classification of every violation found (all runs)

| Goal(s) | Rule | Count | Where | Class | Outcome |
|---|---|---|---|---|---|
| all | SDC_35, SDC_36 (E) | 10 + 4 | sdc lines 119-120, 123 | (d) | Carried, section 6 |
| all | Setup_blackbox01 (W) | 5 | afe_pair.sv:83 | (d) | Carried, section 6 |
| verify | Ac_clockperiod01 (E) | 2, then 1 | cdc.sgdc | (d) | Fixed in the setup (period, then `-edge`) |
| verify | Ac_cdc01a on the SPI pins (E) | 3 | top spi synchronizers | (d) | Fixed in the setup (spi_async period) |
| verify | Ac_clockperiod03 (W) | 1 | top | (d) | Carried, section 6 |
| struct, verify | Ac_conv01 (W) | 36 + 1 + 11 | gpio_out.sv:234, :236; spi.sv:201; csr.sv:1030 | (a) | Waived W1, W3a, W4 |
| struct, verify | Ac_coherency06 (W) | 4 | sync.sv:48 (gpio_out LP synchronizers) | (a) | Waived W2 |
| struct, verify | Ac_conv02 (W) | 1 | spi.sv:127 | (a) | Waived W3b |
| struct, verify | Ac_unsync02 (E) | 4 | core eot.sv:200 from Block No. 3 eot_skip_bytes | (a) | Waived W5 |
| verify | Ac_datahold01a (W) | 24 | core eot.sv:197-202, hs_datapath.sv:191, sync_search.sv:102 from Block No. 3 eot_skip_bytes and lane_pol | (a) | Waived W5b |
| struct (E), verify (W/I) | Ac_glitch03 | 36 | gpio_out.sv:137-160 | (c) C1, accepted | Waived W6 (decision: no RTL change, HAS v0.6 rule) |
| struct, verify | Ac_unsync02 (E) | 8 | gpio_out.sv:172, :174 from the core's synchronized dl_enable | (b) with a top effect, accepted | Waived W7 (HAS v0.6 Table 4-2 last row and the 4.7 rule) |
| struct, verify | Reset_sync04 (W) | 12 | rst_sync.sv:47, sync.sv:48 | (a) 4.2 | Waived W8 |
| verify | Ac_cdc01a (2 E, 16 W) | 18 | core sync.sv:48 | (b) | Carried, section 6 |
| struct, verify | Ac_conv02 | 6 | core clk_act.sv:67, lp_filter.sv:57, ppi_out.sv:129 | (b) | Carried, section 6 |
| rdc | Ar_resetcross01 (E) | 288 | core afe_adapter.sv:174-175, eot.sv:172-174, hs_deser.sv:68, :80 | (b), new visibility | Carried, section 6 |

Clean at the macro level (synchronized, nothing left): SPI pins into core_clk, gpio_out_en into rxbyteclkhs and the clock
gate, status toggles of the core into Block No. 3, PPI status into Block No. 5 (same clock domain as its source, so no
crossing), the three reset synchronizers of 4.2. No Ar_resetcross01 reaches a register of Block No. 6 (checked: none of the
288 names u_gpio_out_0), so the `[check]` of `cdc_decision.md` section 4 for W7 needs no extra waiver.

## 4. Class (c) and the dl_enable item: found, then accepted (no RTL change)

| ID | File:line | Crossing | Finding | Decision (`cdc_decision.md` sections 3-4) |
|---|---|---|---|---|
| C1 | `logical/m_ftel_dphy_rx_top_gpio_out.sv`:137-138 (w_lp), 142-149 (u_sync_0 per LP flag), 153-160 (u_sync_stop_0) | core_clk -> rxbyteclkhs, LP flags and stopstate_x of each lane (Table 4-2 row 2) | The synchronizers take one gate of two core_clk flip-flops each (core ppi_out.sv:107-112). A hazard can be captured only when dl_enable_x falls on the edge where the lane changes a flag: one byte clock of a wrong value on one LP data pin or the Stop pin (Ac_glitch03, 36) | Accept: HAS v0.6 Table 4-2 row 2 (line 167) and the 4.6/4.7 rule (lines 276, 300-303: software writes PPI_CTRL only with gpio_out_en = 0, the output registers hold 0). Waiver W6. Fallback if the SoC CDC owner rejects W6: one core_clk flip-flop per flag in Block No. 6 (`cdc_decision.md` section 5) |
| B1 | `logical/m_ftel_dphy_rx_top_gpio_out.sv`:172, :174 | core (core_clk dl_enable gating, also the cl_enable clear) -> rxbyteclkhs registers reg_flags and reg_data | Root cause in the core (ppi_out.sv:119-125); one wrong sample of a lane's code and data when its enable falls during a burst (Ac_unsync02, 8) | Accept: HAS v0.6 Table 4-2 new last row (line 172) and the same 4.6/4.7 rule. Waiver W7. A core change stays a later item for the core owner |

No class (c) item is left open.

## 5. Waivers of the macro top (`work/cdc/cdc_waiver_top.sgdc`)

| ID | Rule | Matches | Count | Reason (HAS of the macro v0.6) |
|---|---|---|---|---|
| W1 | Ac_conv01 | LP flag / Stop synchronizer + gpio_out_en synchronizer converge on reg_lane_data/reg_lane_stop | 36 | Table 4-2 row 2 and 4.7: levels, each through its own PARA_SYNC_STAGES synchronizer |
| W2 | Ac_coherency06 | dl_enable seen by the 9 LP flag / Stop synchronizers of a lane | 4 | Table 4-2 row 2: per-bit synchronizers of levels |
| W3a | Ac_conv01 | SCK/CS_N/MOSI synchronizers converge on reg_bit_cnt | 1 | Table 4-2 row 1, Table B-1 (equal stages, edges at least 2 core_clk cycles apart) |
| W3b | Ac_conv02 | SCK/CS_N synchronizers converge on w_bit_take | 1 | Table 4-2 row 1, Table B-1 (CS_N to SCK at least 20 ns) |
| W4 | Ac_conv01 | status synchronizers converge on the read mux of Block No. 3 | 11 | Table 4-2 row 4 and 4.5: independent toggle synchronizers, one word per access |
| W5 | Ac_unsync02 | eot_skip_bytes (Block No. 3) -> core eot reg_sotsyncerr | 4 | Table 4-2 row 5 (line 170) and 4.5: quasi-static timing field; the macro sdc has the same false path |
| W5b | Ac_datahold01a | any reg_cfg_* of Block No. 3 as source (eot_skip_bytes, lane_pol) | 24 | Table 4-2 row 5 (line 170) and 4.5: quasi-static timing fields, lane map and polarity |
| W6 | Ac_glitch03 | destination u_gpio_out_0 g_lp_sync / u_sync_stop_0 | 36 | Source is one gate of a core_clk flag flip-flop and the synchronized dl_enable_x; both change on one edge only when dl_enable_x falls; 4.6 (line 276), 4.7 (lines 300-303): PPI_CTRL is written only with gpio_out_en = 0, so the output registers hold 0; Table 4-2 row 2 (line 167) |
| W7 | Ac_unsync02 | core timing_init g_lane u_sync_0 (synchronized dl_enable) -> u_gpio_out_0 reg_flags, reg_data | 8 | 4.7 rule (lines 300-303), 4.6 (line 276); Table 4-2 new last row (line 172) |
| W8 | Reset_sync04 | rst_n synchronized more than once per tool domain | 12 | 4.2 (lines 176-183): one reset synchronizer per clock, the core synchronizes its own release; pll_clk and core_clk share one tool domain (core_clk derived) |

Carried core waivers: none (the core waiver files are empty). W5, W5b and W7 waive crossings without a synchronizer; Table
4-2 lists each of them with its method (quasi-static, or "None" plus the 4.7 rule). W6 and W7 cite text of the v0.6 draft
in the fu3_dphy working tree; they hold only once that draft is committed as written.

## 6. Carried from the core, not blocking

Owned by the receiver core (unchanged, 4.4) or by the tool setup; none of them is a crossing of the macro top.

| Item | Count | Goal | One line |
|---|---|---|---|
| Ac_cdc01a | 18 (2 E, 16 W) | cdc_verify | Core fast-to-slow crossings: byte_clk reg_toggle_cnt -> clk_act synchronizers, hs_datapath reg_busy -> dl_ctrl synchronizers; in the core report of 2026-11-27 |
| Ac_conv02 | 6 (1 E + 5 W in verify, 6 W in struct) | cdc_verify_struct, cdc_verify | Core synchronizer convergence: clk_act.sv:67 (core report), lp_filter.sv:57 x4 and ppi_out.sv:129 (Dp/Dn of each lane, newly visible because the AFE LP outputs now carry an async clock; ppi_out:129 is rxclkesc_x, unconnected at the macro) |
| Ar_resetcross01 | 288 (E) | rdc_verify_struct | Core: byte-clock reset synchronizer and reg_load/reg_load_fall to datapath registers without reset (reg_hs_pre, reg_hs_word, eot reg_data, hs_deser reg_half_*); new because the core RDC run declared no reset; a review item for the core owner [inferred benign: overwritten before the next valid byte] |
| SDC_35, SDC_36 | 14 (E) per goal | all four | Tool setup: black-box pins are not accepted as false-path start/end points (sdc lines 119-120, 123); intent kept by lp_async and the constant i_dly_tap; DC accepts them, no sdc change |
| Setup_blackbox01 | 5 (W) per goal | all four | Tool setup: i_ana_p/i_ana_n of the AFE placeholder are analog pad nets, no clock by nature |
| Ac_clockperiod03 | 1 (W) | cdc_verify | Tool setup: common period of 1116.07 ps and 2500 ps exceeds the tool's cycle limit; the core run has the same |

Note: `22fdx/rx/digital/logical/m_ftel_dphy_rx_eot.sv` had an uncommitted change in the fu3_dphy working tree during these
runs; the eot.sv items (W5, W5b, Ar_resetcross01 in eot.sv) were found on that working-tree version.

## 7. Limits

- The data-lane HS input and the AFE enables use virtual clocks placed in the sdc domains by name (d0, d1).
- RTL view only (no FTEL_SIGNOFF): the pad cells and the SoC clock cells are not in the analysis.
- W6 and W7 rest on a software rule (HAS v0.6 4.6, 4.7); the FPGA team gets it as a notice with the hand-over
  (`cdc_decision.md` section 6, item 5).
- Nothing under logical/, sdc/ or the fu3_dphy repository was changed by this work.
