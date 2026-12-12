# ftel_dphy_rx - RTL Design Notes (HAS ↔ RTL bridge and decisions)

> Companion to `spec.md` (the RTL follows HAS draft v0.16 in Block No. 4 and the configuration package, v0.14 elsewhere; v0.15 changes timing figures only) and `rtl_rule.md` (v1.2). It records which HAS section each RTL block implements and why each RTL-level decision was
> made, so a reviewer can trace the RTL back to the HAS and a later change stays in one place. Same
> role as `ftel_intctl/doc/rtl_notes.md`.
> Markers: ✅ checked by a tool · ⚠️ assumption · 🔍 to confirm. Each decision states its confidence.

## 1. Status

- **Draft RTL, 2026-10-03.** Written against HAS v0.11 before HAS v1.0, by decision of 2026-10-03:
  every open item takes the default of the HAS and carries `// OPEN <id> REQ-xxx: <default>` at the
  single place that implements it. Such REQs are provisional and cannot be signed off.
- **HAS v0.12, same day.** It only states the AFE boundary explicitly, as announced by the AFE team:
  the AFE cuts the HS bit stream into 8-bit words at an arbitrary boundary, and Block No. 4 finds the
  byte boundary, which completes the deserialization. The RTL already worked this way. Only the
  `HAS` header field (v0.12) and the tag of the new REQ-324 at the barrel shifter of
  `m_ftel_dphy_rx_sync_search` changed.
- **HAS v0.13, 2026-10-06.** v0.13 corrects the AFE boundary to option A, as announced by the AFE
  team: the AFE has the HS-RX, the LP-RX and the switched termination only. Block No. 1 gains the
  samplers on both edges of the DDR clock `afe_cl_hs_clk`, the 1:8 deserializer, the byte clock
  (divider by 4 and clock gate) and the clock-activity detection; the AFE ports `afe_byteclk`,
  `afe_hs_word_x` and `afe_cl_clk_active` give way to `afe_cl_hs_clk` and `afe_hs_bit_x`.
- **RTL to HAS v0.14, 2026-10-07** (plan approved the same day). Designing the RTL of Block No. 1
  found errata, corrected in HAS v0.14 before the RTL was written:
  - one half-period path for the load phase of the falling-edge half, D-17;
  - the divider held in reset while the gate is closed, D-19;
  - both toggles in the DDR clock, D-20;
  - the two-stage HS path that sets Λ, D-18.

  The simulation of Block No. 1 (§8) found one more erratum: the loss of the clock is an upper bound
  of 60 ns, not a range of 50-60 ns (N-6).
  - New modules: `_byte_clk`, `_hs_deser` and `_clk_act`, plus copies of two fu2 clock cells,
    `_cg` and `_clk_inv` (D-23). `_afe_adapter` is rewritten for the HS part.
  - Small changes: `_cl_ctrl` (byte-clock enable, D-21), `_timing_init` (reset synchronizer of the
    DDR domain), the ports of the core and the wrapper, and the package (clock-activity window).
  - rtl_rule v1.2 allows exactly the clock structure of HAS §4.3, in `_byte_clk` only (K2, K12).
- **Constraints and trial synthesis, 2026-10-10.** `sdc/m_ftel_dphy_rx_wrap.sdc` replaces the stub of
  the common flow, and `syn/` runs Design Compiler on the library of the target (`.env`). Timing is
  met at 1792 and 1500 Mb/s in the slow corners before layout (§6). Two constraints listed in §6
  before are corrected: the hold multiplier of the DDR → byte transfer is 3, not 2, and the byte clock
  is defined at the clock gate, not at the divider flip-flop.
- **HAS v0.15, 2026-10-10.** The timing figures of the HAS move from the 130 nm cells to 22 nm cells,
  the node of the target: sampler window, half-period path (from the trial synthesis of §6),
  standard-cell delay line. The samplers stay hand-placed. No behaviour change: the RTL is unchanged
  and its headers keep HAS v0.14; only the configuration package was regenerated (header v0.15), and
  both lints were rerun (§7).
- **HAS v0.16, 2026-10-19** (`fpga/PLAN_TN1_FIX.md`, approved the same day). The first simulation of
  the whole receiver, pads to PPI, against AMD's D-PHY RX (TN1 of the FPGA plan, XSIM, `fpga/exp1`,
  §9) found two faults in Block No. 4, fixed together with HAS v0.16:
  - the synchronized fall of the sync-search start reached Block No. 4 before the bytes of the same
    moment, so the sync search cleared them and the cut lost the last bytes below about 800 Mb/s.
    `_hs_datapath` now holds the fall three byte clocks (D-26), and `eot_skip_bytes` gained the data
    path latency it lacked (Table 3-2, Table 4-7; its constant refitted on 2026-10-20 with LP-11 at
    every phase of `core_clk`, D-26);
  - in every burst, one `rxvalidhs_x` pulse left after `rxactivehs_x` fell (against REQ-249).
    `_sync_search` sets valid, sync and SoT error only while the start is High (D-27).

  EoT done now leaves `_hs_datapath` at the synchronized fall, so `_eot` lost its `o_eot_done` port.
  The headers of the three files and the package say HAS v0.16; the other files keep v0.14.
- **HAS v0.17, 2026-11-03** (`fpga/PLAN_EOT_NOWAIT.md`, approved the same day). At the minimum
  THS-EXIT + TLPX the lane missed bursts below about 170 Mb/s, while waiting in DL_HS_EOT for EoT
  done: 16 of 32 per lane at 80 and 120 Mb/s, 24 of 32 at 160 Mb/s (TN1 `lowgap`, §9). The lane no
  longer waits, and EoT done is gone (D-28):
  - `_dl_ctrl`: DL_HS_EOT lasts one cycle; new parameter `PARA_STOP_DRAIN_EN` (default 0, Table
    3-1 #11) with the HS busy synchronizer that holds `stopstate_x` Low when it is 1;
  - `_hs_datapath`: `o_eot_done`, the toggle synchronizer and the `core_clk` ports removed; the HS
    busy register added. `_eot` gives the OR of its active and skew-calibration flags;
  - `m_ftel_dphy_rx_tsync.sv` stays in `logical/` but left `filelist.f` (no instance, user decision
    of 2026-11-03).

  The headers of the changed files (`_dl_ctrl`, `_hs_datapath`, `_eot`, `_sync`, the core and the
  wrapper) and the package say HAS v0.17.
- **HAS v0.18, 2026-11-04** (`fpga/PLAN_RENAME_FPT.md`, approved the same day). Every module takes the
  prefix `m_fpt_` of the naming rules of the PD team, the wrapper is `m_fpt_dphy_rx_wrap`, and
  `sdc/constraint.sdc` links to `sdc/m_fpt_dphy_rx_wrap.sdc` (D-29). No technical change; the
  package header says HAS v0.18, the headers of the other files keep the version they were written
  against.
- **Sign-off view for the PD flow, 2026-11-04** (`fpga/PLAN_PD_SIGNOFF.md`, approved the same day). The
  compile order moves to `logical/filelist_rtl.f`, `logical/filelist.f` becomes the filelist of the PD
  flow, the folder variable is `DPHY_RX_PATH`, and the two clock cells gain a branch for the define
  `FTEL_SIGNOFF` (D-30). Simulation and lint read the behavioural branch, whose code is unchanged. No
  HAS change.
- **HAS v0.19, 2026-11-26** (`22fdx/rx/top/PLAN_RX_TOP.md`, approved the same day). Block No. 8 is
  decided (ADR-005 B): an APB subordinate on `core_clk` in `logical/`, outside the wrapper,
  instantiated by the receiver macro of `22fdx/rx/top` (D-31). The wrapper and the blocks keep their
  ports and code. `PARA_CNT_WIDTH` comes from the config YAML (`C_CNT_WIDTH`, CFG-18). The req flow
  was resynced to v0.19: answer key, delta chunk `40_v19_delta` (15 ids kept, 26 new,
  REQ-049/213/267/268 retired). An RTL of Block No. 8 written by hand the same day was withdrawn on
  2026-11-27: Block No. 8 comes from the in-house flow and enters `logical/` only through its import
  with a signed Gate 5 (`22fdx/rx/verification/PLAN_VERIF_FLOW.md`, P4). Until then `rtl_scope`
  leaves No.8 out and excludes REQ-054, REQ-055 and REQ-394, the Block No. 8 side of the core's
  status and clear signals.
- **HAS v0.20, 2026-11-27** (`22fdx/rx/verification/PLAN_RENAME_FTEL.md`, approved the same day). The
  modules take the FX1 prefix `m_ftel_` again, the sign-off define is `FTEL_SIGNOFF` and the two clock
  cells call `m_ftel_lib_cg` and `m_ftel_lib_clk_inv`, as the PD flow and the library of fu3 do since
  2026-11-25 and 2026-11-20 (D-32). No technical change.
- **Checked:** VCS `+lint=all`, SpyGlass `lint_rtl` (one waiver, D-19), `check_rtl_rules.py`,
  `flow_check.py --phase P1|P2|P3a` (§7). **Simulated:** Block No. 1 with a directed TB at five line
  rates (§8), and the whole receiver behind an AFE model in XSIM by TN1 (§9): dummy bursts, not
  CSI-2 packets, and no escape, ULPS or deskew traffic; since v0.17 also back-to-back bursts at the
  minimum THS-EXIT + TLPX, with both values of `PARA_STOP_DRAIN_EN`. The unit testbenches (M3) and the CDC/RDC runs
  (M4) are the next steps. STA after layout
  comes with the target technology (M7).
- **Release R1 only.** Block No. 5 (deskew calibration, R2, ADR-004) is absent: `PARA_DESKEW_EN` is
  locked to 0 and the delay taps are tied to 0. Block No. 8 (configuration and status, K3/ADR-005)
  is absent: see D-2.

## 2. Module hierarchy

```
m_ftel_dphy_rx_wrap                      wrapper: ports <dir>_dphy_rx_<name>, reset inverter (K6)
└─ m_ftel_dphy_rx  (u_dphy_rx_0)         core
   ├─ m_ftel_dphy_rx_timing_init         Block No. 6
   │  ├─ m_ftel_dphy_rx_rst_sync ×(3+N)  core, DDR, byte, Block No. 4 of each lane
   │  └─ m_ftel_dphy_rx_sync ×(1+2N)     cl_enable, dl_enable_x, forcerxmode_x
   ├─ m_ftel_dphy_rx_afe_adapter         Block No. 1
   │  ├─ m_ftel_dphy_rx_sync ×(2N+2)     LP lines, clock-lane LP lines
   │  ├─ m_ftel_dphy_rx_lp_filter ×(N+1)
   │  ├─ m_ftel_dphy_rx_hs_deser ×N      samplers and 1:8 deserializer of each physical lane
   │  ├─ m_ftel_dphy_rx_byte_clk         clock structure (rtl_rule K2): DDR clock inverted, divider,
   │  │  │                                load phases, clock gate, clock-activity toggles
   │  │  ├─ m_ftel_dphy_rx_rst_sync      byte-clock enable core -> DDR (gate enable, divider reset)
   │  │  ├─ m_ftel_dphy_rx_clk_inv       u_dont_touch_clk_inv_0
   │  │  └─ m_ftel_dphy_rx_cg            u_dont_touch_cg_0, rxbyteclkhs
   │  └─ m_ftel_dphy_rx_clk_act          clock activity in core_clk
   │     └─ m_ftel_dphy_rx_sync ×2       toggles DDR -> core
   ├─ m_ftel_dphy_rx_cl_ctrl             Block No. 2
   ├─ g_lane[x] (x = 0..N-1)
   │  ├─ m_ftel_dphy_rx_dl_ctrl          Block No. 3
   │  │  ├─ m_ftel_dphy_rx_esc_decoder
   │  │  └─ m_ftel_dphy_rx_sync          HS busy byte -> core (used with PARA_STOP_DRAIN_EN = 1)
   │  └─ m_ftel_dphy_rx_hs_datapath      Block No. 4
   │     ├─ m_ftel_dphy_rx_sync          sync-search start core -> byte
   │     ├─ m_ftel_dphy_rx_sync_search
   │     └─ m_ftel_dphy_rx_eot
   └─ m_ftel_dphy_rx_ppi_out             Block No. 7
packages: ftel_dphy_rx_config_pkg (generated from config/ftel_dphy_rx.yaml), ftel_dphy_rx_pkg
```

## 3. HAS ↔ RTL

| HAS | RTL | Notes |
|---|---|---|
| §3 Table 3-1, 3-2 | `ftel_dphy_rx_config_pkg` (generated), `PARA_*` of the core and wrapper | `config/validate_config.py` checks the values against §4.3, §4.6 and Appendix B |
| §4.1 crossings, Figure 4-1 | `m_ftel_dphy_rx_sync`, `_rst_sync`; tags `CDC_CROSSING`, `CDC_QUASI_STATIC`, `CDC_GATING` | Every instance of a cell carries its crossing. `_tsync` has no instance since v0.17 (D-28): the status toggles cross inside Block No. 8, which is absent (D-2) |
| §4.2 reset | `_timing_init` (reset synchronizers), `_wrap` (inverter) | D-4 |
| §4.3 Block No. 1 | `_afe_adapter`, `_lp_filter`, `_hs_deser`, `_byte_clk`, `_clk_act`, `_cg`, `_clk_inv` | D-5, D-6, D-17 - D-25 |
| §4.4 Block No. 2 | `_cl_ctrl` | D-8, D-9 |
| §4.5 Block No. 3 | `_dl_ctrl`, `_esc_decoder` | D-7, D-8, D-9, D-28 |
| §4.6 Block No. 4 | `_hs_datapath`, `_sync_search`, `_eot` | D-12, D-13, D-15, D-26, D-27, D-28 |
| §4.7 Block No. 6 | `_timing_init` | D-10, D-11 |
| §4.9 Block No. 7 | `_ppi_out` | - |
| §4.10, §5.3, ch. 6 Block No. 8 | pending: from the in-house flow, outside the wrapper (`22fdx/rx/verification/PLAN_VERIF_FLOW.md` P4) | D-2, D-31 |
| §5.1, §5.2 | ports of `m_ftel_dphy_rx` (HAS names) and `m_ftel_dphy_rx_wrap` (`dphy_rx` token) | Per-lane signals are packed arrays: PPI ports by logical lane, AFE ports by physical lane |

The REQ-level trace is generated: `req/rtm.json` (`flow_check.py --phase P3a`) lists, for every REQ,
whether it is in the RTL scope (`req/rtl_scope.json`), the files that tag it and its OPEN tag.

## 4. RTL decisions

**D-1 Field widths of the run-time timing fields** (confidence HIGH). `hs_settle_cyc` 8, `clk_settle_cyc`
8, `tinit_cyc` 16, `hs_rx_timeout_cyc` 20, `esc_timeout_cyc` 20, `eot_skip_bytes` 6 bits (YAML
`runtime.*.width`). Each holds its reset value and the Appendix B value at every rate of the release
(80 Mb/s needs `hs_settle_cyc` = 70); the timeouts reach 5.2 ms, four times the default, for K8.
`validate_config.py` (CFG-08, CFG-09, CFG-14) rejects a width that is too small.

**D-2 Block No. 8 absent** (HIGH; since HAS v0.19 Block No. 8 sits beside the wrapper, D-31, its RTL
comes from the in-house flow, and the ports below are its connection). The configuration path is open (K3, ADR-005), so the core takes the
fields as inputs (`i_cfg_timing`, `i_cfg_lane_map`, `i_cfg_lane_pol`, quasi-static) and exports the
status: the FSM states and, per event, the source half of a toggle synchronizer (a level that inverts
on each event). Block No. 8 will add the configuration registers (reset values: config package and
`C_LANE_MAP_RST` / `C_LANE_POL_RST`), the destination halves and the counters, without touching the
blocks. The wrapper ports `i_dphy_rx_cfg_*` and `o_dphy_rx_sts_*` are placeholders.

**D-3 No configuration-clock reset synchronizer** (HIGH). HAS §4.2 gives each domain a reset
synchronizer; the configuration clock exists only with Block No. 8, so its synchronizer comes with it.

**D-4 Reset of Block No. 4 of a lane** (MEDIUM). The asynchronous input of its reset synchronizer is
the byte-domain reset AND a core register holding `dl_enable_x & cl_enable` (both synchronized). The
register keeps the clear free of glitches; the AND sits on the reset path, which an RDC run (M4) has
to accept as intended. Release: second byte-clock edge after the enable, as HAS §4.2 requires.

**D-5 LP filter** (HIGH). Run-length counter saturating at `PARA_LP_FILTER_CYC + 1`; the state changes
when the last `PARA_LP_FILTER_CYC + 1` samples agree, which gives the latency (S + F) cycles plus the
sampling delay of §4.3. Reset value LP-11, so the zeros of the synchronizers right after reset are
filtered out; the TINIT counter restarts on any other state anyway.

**D-6 Lane-map field** (MEDIUM). Width `f_lane_sel_w(N)` = max(1, log2 N), so every value selects an
existing physical lane for N = 2 and 4. With one lane the LP and HS paths read physical lane 0; the
field still enters the AFE-enable rule of §4.3, so a value other than 0 leaves the lane's AFE
disabled ("a physical lane that no logical lane selects has its enables off").

**D-7 Escape decoder** (HIGH). The decoder keeps its own previous-state register; the eighth bit and
the command are decoded in the cycle the Space starts, so the lane FSM moves on the same edge as for
any other line-state decision and the trigger or ULPS output follows the line like every LP output.

**D-8 FSM coding and precedence** (HIGH for the coding, MEDIUM for the precedence). State and outputs
are registered together, the outputs computed from the next state (glitch-free AFE controls, no
extra latency). Precedence in Block No. 3: disable or rising `forcerxmode_x` → DL_INIT; then the
explicit rows of Table 4-5, with LP-11 → DL_ERR rows before the general LP-11 → DL_STOP rule; then the
escape watchdog. A line state not named for a state keeps the state (e.g. LP-01 in DL_LP_RQST).

**D-9 Settle counters** (HIGH). The counter runs in the HS_TERM state and restarts outside it; the
state lasts exactly `hs_settle_cyc` (data lane) cycles, and at least `clk_settle_cyc` cycles until the
clock is active (clock lane), which is the timing of Appendix B.

**D-10 Initialization flag** (MEDIUM, K6). A lane is initialized when its LP-11 counter reaches
`tinit_cyc`; the flag stays set until the next lane reset (disable, rising `forcerxmode_x`,
`phy_core_rst`), so `init_done` does not drop during HS bursts.

**D-11 Watchdogs** (HIGH). Expiry when the count of cycles in the watched states equals the field
value; the expiry is a one-cycle pulse because the lane leaves the state on it, and it inverts the
status toggle.

**D-12 Block No. 4 pipeline** (MEDIUM). The window registers load the AFE word while the synchronized
start is High; each byte clock the sync search produces one delay-line entry from the window
(combinational), whose active flag is the synchronized start of that cycle. The EoT request is the
cycle in which the synchronized start is first Low: the backward scan runs on the line contents of
that cycle (combinational) and its result is applied as the line shifts. Margin: the entry of the last
payload byte is written Λ + 2 byte clocks after its last bit at the line (No. 1 register, window,
line), later than the depth estimate of §4.6 assumes, which covers the cycle that applies the cut.
An `eot_skip_bytes` beyond the line is clamped to its oldest entry. The cut clears the SoT sync error
flag with the active flag; a search-limit flag that it removes is put on the last active entry, as
the flag of a burst ended before the limit (N-7, since 2026-12-09).

**D-13 Deskew detection** (HIGH). The first non-zero word gives the position f of the first 1 and
whether bits f..7 are ones; the next word must be all ones; for f > 0 the low f bits of the third
word must be ones: 16 bits in total (`C_DESKEW_RUN`), detected 1 or 2 words after the possible lock on
`00011111`. The detection clears the flags of the entry being written and of the three newest entries.

**D-14 Status events** (MEDIUM). SoT and SoT sync errors are counted when their flags leave the delay
line (as the PPI sees them, after a possible deskew cancellation); the EoT sync error when the cut is
decided. "Aborted clock-lane requests" counts the aborted HS requests only (CL_HS_RQST left for CL_WAIT
on LP-10): Table 4-4 gives the status flag to that row alone, and calls the other one an aborted ULPS
"entry" (HAS v0.4 flagged only the HS abort; v0.6 added CL_WAIT to the ULPS row for the wait for LP-11,
not a flag). Until 2026-12-07 the RTL counted any entry into CL_WAIT, the ULPS one too (N-5); the
verification of Block No. 2 in place found it (Phase 5 of P5.4: 6 of 13 tests failed on the toggle
alone, all 13 pass with the one-line fix). Only the status toggle and the counter of Block No. 8
change; the PPI and the AFE outputs do not. HAS v0.23 states the rule (§4.4, Table 4-4, §4.10, Tables
5-4, 5-6, 6-1 and 6-2: aborted HS requests of the clock lane; an HS request ended by LP-11 and an
aborted ULPS entry are not counted).

**D-15 Priority encoders without loops** (HIGH). The lowest set bit is isolated as a one-hot vector
(`v & (~v + 1)`) and encoded by OR-reduction in generate blocks. Loops that assign a variable several
times in one always block (SpyGlass W415a) are not used, so the IP needs no lint waiver.

**D-16 Byte clock** (superseded on 2026-10-07 by D-19 and D-25). Until HAS v0.12 `afe_byteclk` was
forwarded by Block No. 1; since HAS v0.13 Block No. 1 generates `rxbyteclkhs` from the DDR clock.

**D-17 Deserializer structure** (HIGH for the structure, MEDIUM for the margin). Per physical lane,
each edge of the DDR clock has a sampler, a 4-bit shift register (newest bit at the top) and a 4-bit
parallel register (`_hs_deser`). The rising-edge parallel register loads at a strobe of the divider;
the falling-edge one takes that strobe through one flip-flop on the inverted DDR clock
(`reg_load_fall` in `_byte_clk`, shared by the lanes), half a period later. That arc is the only
path shorter than one DDR period (HAS v0.14 REQ-342, REQ-365). The word interleaves the halves,
bit 0 from the rising edge.
- Margin of the arc: half a period, plus the clock-inverter delay, minus clock-to-output and setup.
  From the 130 nm library assumed up to HAS v0.14, at 1.35 V/125 °C, before wiring, this leaves
  about +110 ps at 1500 Mb/s and about 0 at 1792 Mb/s.
- Trial synthesis on the library of the target, slow corner (0.72 V, 125 °C), ideal clocks (§6):
  +361 ps at 1792 Mb/s and +470 ps at 1500 Mb/s. ✅ These are the figures of HAS v0.15.
- Rejected alternative: retime the falling-edge sample to the rising edge right after the sampler.
  The inverter delay then counts against the arc: about +10 ps at 1500 Mb/s and −100 ps at 1792 Mb/s.

**D-18 Load phase, byte-clock phase and Λ** (HIGH). The divider counts 0..3 and the divided clock is
its top bit. The load strobe is High in the DDR period after the rising edge of the divided clock.
- Timing of one word: the rising-edge half loads 1 period after a byte-clock edge, the falling-edge
  half 0.5 period after that. The first `rxbyteclkhs` stage takes the word 3 periods after the
  rising-edge half loads, while both halves are stable. The HS path register takes it one byte clock
  later.
- Latency: from the end of the last bit at the line to the HS path register, 8.25 DDR periods =
  2.0625 byte clocks, plus fixed delays. That is the Λ = 2 of HAS §5.2, measured in §8.
- Why 3 periods and not 2: it keeps Λ near 2 at 80 Mb/s, where a byte clock is 100 ns and the
  window of `hs_settle_cyc` is narrowest. The price is the DDR → byte hold margin, about one DDR
  period minus the insertion delay of `rxbyteclkhs` (§6).

**D-19 Divider held in reset while the gate is closed** (HIGH; HAS v0.14 REQ-364). The reset synchronizer
of the byte-clock enable (core → DDR) drives both the enable of the clock gate and the asynchronous
reset of the divider and of the two load-phase flip-flops.
- What a free-running divider would allow:
  - When the DDR clock stops in the high half of the divided clock, the latch of the gate holds 1
    and `rxbyteclkhs` stays High.
  - A pulse at the HS-RX output at the next start could then glitch the divided clock while the gate
    passes it.
  - In zero-delay RTL, the enable and the divided clock can change on the same DDR edge (a race at
    the latch).
- With the reset: `rxbyteclkhs` is Low while the gate is closed, and the first pulse after it opens
  is whole. It starts 3-4 DDR periods after `cl_rxclkactivehs`, 5 when the synchronizer resolves
  late.
- SpyGlass reports the reset used as data (STARC05-1.3.1.3). The waiver names this decision
  (`lint/lint_waiver.tcl`, rtl_rule K2 (4)).

**D-20 Clock-activity toggles** (HIGH). A free-running 3-bit counter in the DDR clock, reset by the DDR
reset synchronizer of Block No. 6, gives both toggles:
- bit 0 changes on every rising edge (line rate / 4);
- bit 2 changes on every fourth rising edge (line rate / 16).

They do not use the divider, which is held in reset before CL_HS_CLK, while the detection must see
the clock in CL_HS_TERM. `_clk_act` synchronizes each toggle (2 flip-flops) and restarts a 3-bit
window counter on every change; the clock is active while a change is seen or the counter is not 0
(`C_CLK_ACT_WIN_CYC` = 8). `o_clk_active` is not registered: one more cycle would let
`cl_rxclkactivehs` fall after TCLK-MISS when a synchronizer resolves late.

**D-21 Byte-clock enable of Block No. 2** (HIGH). A register of its own, set from the next state like
`cl_rxclkactivehs` (High in CL_HS_CLK). The PPI output and the asynchronous clear of the gate-enable
synchronizer near the AFE do not share a net.

**D-22 Scan enable of the clock gate tied Low** (MEDIUM). The IP has no scan plan yet; at integration the
DFT flow connects the scan enable of the `m_fpt_lib_cg` cell.

**D-23 Clock cells** (HIGH). `m_ftel_dphy_rx_cg` and `m_ftel_dphy_rx_clk_inv` keep the ports of
`m_fpt_lib_cg` and `m_fpt_lib_clk_inv` of the fu2 lib and their behavioural model. At integration only
the module name changes, as for the synchronizer cells. The instances are named `u_dont_touch_*`, the
fu2 convention that keeps synthesis from optimizing them (rtl_rule K10, K12). In the PD flow of fu3 the
define `FTEL_SIGNOFF` selects the cells of the library instead (D-30).
- For synthesis, `syn/run_syn.sh` replaces the two files with `syn/cells/`, which instantiate the
  clock-gating cell and the clock inverter of the library with the same ports; the cell and pin names
  come from `.env` (`FTEL_LIB_CG_*`, `FTEL_LIB_CKINV_*`). The script stops if either file is not
  replaced.
- fu3 (checked 2026-11-04, then named `m_fpt_lib_cg` and `FPT_SIGNOFF`): its `m_ftel_lib_cg` has no
  `i_scan_en` (test enable tied Low inside), so
  there the port list differs by `i_scan_en`. Its PD flow analyzes `logical/filelist.f` as it is, with
  the define `FTEL_SIGNOFF` and without the replacement that `syn/run_syn.sh` makes, and sets
  `dont_touch` on `u_dont_touch*`. Behavioural models stayed unmapped there, so the cells have a
  `FTEL_SIGNOFF` branch since 2026-11-04 (D-30).
- Do not use `m_fpt_lib_dff_falling_edge_async_reset_n` for the falling-edge flip-flops: in its
  GF130 branch it maps to `DFFRQ`, a rising-edge flip-flop.

**D-24 Polarity inversion after the HS path register** (MEDIUM). As in Figure 4-2, the word is inverted
after the second `rxbyteclkhs` stage and before the lane-map multiplexer. Up to v0.12 the RTL inverted
it before its single register. Same function; the XOR now sits in front of Block No. 4 (§6).

**D-25 rxbyteclkhs returns through the core** (HIGH). `_byte_clk` generates `rxbyteclkhs` inside
`_afe_adapter`, whose output goes to the core net `w_byte_clk`. That net comes back as the input
`i_byte_clk` of the HS path registers (rtl_rule N11: a block clocks its flip-flops from inputs) and
goes to Blocks No. 4, 6 and 7.

**D-26 Hold of the EoT request** (HIGH, HAS v0.16 §4.6, REQ-367, REQ-368, REQ-379). `_hs_datapath`
keeps the synchronized sync-search start High for `C_EOT_HOLD_BYTES` = 3 byte clocks after it falls:
a 3-bit shift register of the synchronized level, ORed with it. The sync search, the active flag and
the EoT request follow the held level.
- Why: at the line the bytes of the LP-11 detection reach the delay line 4-5 byte clocks after their
  last bit (Λ = 2.06, the window and the entry register), while the synchronized fall arrives 2-3
  byte clocks after the core detection. Without the hold, the sync search cleared its window and lock
  on the fall, so at 80 Mb/s the last 5-6 bytes of a burst were lost for every `eot_skip_bytes`, and
  at 260 Mb/s only `eot_skip_bytes` = 0 was exact.
- Why 3: measured windows of exact values at 260 Mb/s, minimum trail: {0} without a hold, {1, 2}
  with 2, {2, 3} with 3. With 3 the crossing and the data path latency cancel to within one byte
  clock, and the edge where the cut reaches the payload is ⌊(THS-TRAIL,min + 24 ns) / byte period⌋
  at every rate from 260 to 1500 Mb/s (Table 3-2), measured with LP-11 at every phase of the byte
  clock and of `core_clk` (`fpga/exp1/run_exp1.sh window`). The first fit, 27 ns, came from runs with
  `core_clk` in a fixed ratio to the line and left no margin at 600, 800 and 1440 Mb/s.
- A rise of the start during the hold forces one Low cycle, the EoT request of the previous burst, and
  delays the new start by one byte clock. With the `hs_settle_cyc` of Appendix B the start is Low for
  at least THS-EXIT + TLPX + (1 + `hs_settle_cyc`) × 5 ns, 505 ns at 80 Mb/s, so 4 byte clocks after
  the crossing: the hold always ends first, and the forced Low cycle needs a smaller `hs_settle_cyc`
  (HAS v0.17; v0.16 had written "only below 260 Mb/s at the minimum THS-EXIT").
- Up to v0.17, EoT done was the synchronized fall, before the hold, so the hold did not lengthen the
  round trip of ADR-006: no missed burst at 80 Mb/s from THS-EXIT + TLPX ≥ 315 ns (the low-gap runs
  of v0.17 on the v0.16 RTL: bursts missed at 300 ns, none at 350 ns). EoT done is removed by D-28.
- The hold length is the default of the open ADR-006 decision: tag `// OPEN ADR-006 REQ-379`.

**D-27 Valid, sync and SoT error only while the search has started** (HIGH, HAS v0.16 §4.6, REQ-366).
In the cycle where the start fell, `reg_locked` was still 1, so the entry of that cycle had valid = 1
and active = 0. `_eot` shifts the entry of the cycle into the line without the cut, so one
`rxvalidhs_x` pulse, a byte after the trail, left after `rxactivehs_x` in every burst on every lane
(TN1, against REQ-249). `_sync_search` now ANDs valid, sync and SoT error with the start; the
skew-calibration flag is kept, as §4.6 asks.

**D-28 No wait for the EoT; `PARA_STOP_DRAIN_EN`** (HIGH, HAS v0.17 §4.5, §4.6, ADR-006; REQ-111,
REQ-147, REQ-381 to REQ-391).
- `_dl_ctrl`: DL_HS_EOT lasts one cycle, LP-00 (the line still in HS after the HS RX timeout) to
  DL_HS_WAIT, any other line state to DL_STOP. `i_eot_done` and `reg_eot_lp00` are removed.
- Why: any wait passes through the byte clock domain, at least two byte clocks (200 ns at 80 Mb/s),
  more than the minimum THS-EXIT + TLPX of 150 ns. With the wait the lane missed bursts below about
  170 Mb/s at that gap (§9), against the 80 Mb/s of HAS Table 1-3. The tester of the FPGA team raised
  the gap between the two; the user chose the fix in the RX and option C on 2026-11-03.
- `stopstate_x` cannot mark both moments, because the delay line separates the return to Stop from
  the last byte at the PPI by up to about 35 byte clocks at 80 Mb/s. `PARA_STOP_DRAIN_EN` selects:
  - 0, the default: the Stop state of the lane, as D-PHY defines it;
  - 1: also Low while HS busy is High. `_eot` drives `o_line_busy`, the OR of its active and
    skew-calibration flags; `_hs_datapath` registers HS busy = held start OR `o_line_busy`
    (`p_busy`, the source of the crossing); `_dl_ctrl` synchronizes it with `m_ftel_dphy_rx_sync`
    (2 flip-flops, tag `CDC_CROSSING`), and `w_stop_hold` holds `reg_stopstate` Low. The lane FSM does
    not use HS busy.
- No `generate`: with 0 the AND is constant and synthesis removes the synchronizer and the register.
  DC against v0.16: 5 flip-flops fewer per lane, cell area −0.7 %, timing unchanged (§6). VCS lints
  both values (`sim/vcs_lint.sh`, run `wrap_lanes4_drain`); SpyGlass lints the default.
- OPEN tags: `OPEN ADR-006 REQ-147, REQ-391` and `OPEN S12 REQ-386` at `w_stop_hold` (with 1,
  `stopstate_x` waits for the byte clock to drain the lane, like the tail of the burst);
  `OPEN ADR-006 REQ-390` at DL_HS_EOT; `OPEN ADR-006, S12 REQ-381` in the package.
- Measured (TN1 `lowgap` and `drain`, §9): every burst received in 24 settings from 80 to 1792 Mb/s
  with both values; the PPI captures of the two values differ only in `stopstate_x`. With 0 it rises
  before the last byte by 34-35 byte clocks at 80 Mb/s and 11-13 at 1792 Mb/s; with 1 it rises 2 byte
  clocks after the last cycle of `rxactivehs_x` at 80-400 Mb/s and 18-22 ns after it from 1440 Mb/s,
  with no Stop pulse between bursts at the minimum gap up to 1500 Mb/s. The order of `stopstate_x`
  and `rxskewcalhs_x` with 1 follows from the structure (busy includes the skew-calibration flags);
  no deskew burst was simulated with 1.

**D-29 Module prefix `m_fpt_`** (HIGH, HAS v0.18, rtl_rule 1.3 N1; `fpga/PLAN_RENAME_FPT.md`).
- Why: the naming rules of the PD team (2026-11-04) ask for `logical/m_fpt_<ip>_wrap.sv`,
  `logical/filelist.f` and `sdc/constraint.sdc`. The DC flow of fu3 reads
  `$<IP>_PATH/logical/filelist.f` and `$<IP>_PATH/sdc/constraint.sdc` and takes the top from a table
  of `m_fpt_<ip>_wrap` names. The user chose to rename every module rather than the wrapper only: a
  name, no function, and one command.
- `<ip>` = `dphy_rx`, the token of the wrapper ports (N8) and of `--ip dphy_rx` in tool_flow; the
  IP name `ftel_dphy_rx` stays on the folder, the packages and the documents. The folder variable is
  `DPHY_RX_PATH`, the `<IP>_PATH` of the PD flow (D-30).
  tool_flow would derive the top `m_ftel_dphy_rx_wrap` (FX1 default), so `ip_config.yaml` sets
  `top_module`.
- `sdc/constraint.sdc` is a link to `sdc/m_fpt_dphy_rx_wrap.sdc`, as in the IPs of fu2 and fu3;
  `syn/`, `cdc/` and `rdc/` keep reading the file by its own name.
- Same function, checked: `rtm.json` and the DC reports and netlists equal to the previous ones once
  the old prefix is replaced (whitespace and run dates aside); the 507 runs of TN1 and TN2 made again
  equal to the earlier ones byte for byte, `stopstate` included, with the evidence of TN1 (9/9), TN2a
  (10/10) and TN2b (12/12).
- The open points of plan §6 are settled by D-30, except how the IP folder enters fu3.
- Superseded on 2026-11-27 by D-32.

**D-30 Sign-off view for the PD flow** (HIGH, measured; `fpga/PLAN_PD_SIGNOFF.md`, rtl_rule 1.4 F9, K10).
- Why: the PD flow of fu3 reads `$<IP>_PATH/logical/filelist.f` with `analyze -define {FTEL_SIGNOFF}
  -vcs "-f ..."`, sources `$<IP>_PATH/sdc/constraint.sdc`, sets `dont_touch` on `u_dont_touch*` and
  runs `compile_ultra -gate_clock`; its Formality step reads the same filelist with the same define.
  Its DC flow, run on this IP on 2026-11-04 as it is (one row added to its table of IPs, the defaults
  of its launcher), gave:

  | Run | Setting | Result |
  |---|---|---|
  | A | only `<IP>_PATH` set; filelist with `${FTEL_DPHY_RX_PATH}` | `analyze` reads no file |
  | B | `FTEL_DPHY_RX_PATH` set as well | the same: `analyze -vcs` does not expand `${...}`, only `$VAR` |
  | B2 | `$DPHY_RX_PATH`; clock cells unchanged | flow completes with 8 unmapped cells (LINT-61) in the two clock cells: `dont_touch` keeps their behavioural models from being mapped |
  | C | B2 and the `FTEL_SIGNOFF` branch, `-y $LIB_PATH/gate` | 0 unmapped cells; setup slack 248 ps (`ddr_clk`), 940 ps (`byte_clk`), 2852 ps (`core_clk`) before clock-tree synthesis; 6 removal violations of -2.8 to -6.6 ps |

- Checked from this folder after the change (2026-11-04): the PD DC flow, with only `DPHY_RX_PATH`
  and `LIB_PATH` set, gives 0 unmapped cells and the QoR of run C; its LEC step (RTL with
  `FTEL_SIGNOFF` against that netlist, with the SVF of the run) succeeds: 2854 compare points (209
  ports, 2645 flip-flops) equivalent, 0 failing, 0 aborted. The 46 latches of the clock gates that DC
  inserted are implementation-only points, as usual for inserted clock gating.
- Simulation unchanged, checked the same day: the 507 runs of TN1 and TN2, made again from scratch,
  equal those of D-29 byte for byte in every column, `stopstate` included (the `sources` line
  aside), with the evidence of TN1 (9/9), TN2a (10/10) and TN2b (12/12).
- Change: `<ip_name>` = `dphy_rx` (our choice), so the variable is `DPHY_RX_PATH`, written without
  braces. The compile order is in `logical/filelist_rtl.f`, which every flow of ours reads;
  `logical/filelist.f` is the filelist of the PD flow: `+libext+.v+.sv`, `-y $LIB_PATH/gate`,
  `-f $DPHY_RX_PATH/logical/filelist_rtl.f`. One filelist with `-y $LIB_PATH/gate` would break the
  SpyGlass lint of a checkout without the SoC library: unset `LIB_PATH` is fatal, a missing folder a
  Warning (checkCMD_dirfile03).
- The clock cells: under `` `ifdef FTEL_SIGNOFF `` `m_ftel_lib_cg u_lib_cg_0` and
  `m_ftel_lib_clk_inv u_lib_clk_inv_0`; the `` `else `` branch is the behavioural model, its code
  unchanged. `m_ftel_lib_cg` of fu3 has no `i_scan_en` (test enable tied Low inside); the only
  instance of `m_ftel_dphy_rx_cg` ties `i_scan_en` Low, so the branch is equivalent.
- The branch depends on the ports of the two cells of the fu3 library. A change there breaks only
  this branch, which no simulation reads; a run of the PD flow finds it.
- Seen in the PD flow, for the PD team: `-gate_clock` also gates the parallel registers of the DDR
  clock (`reg_half_rise`, `reg_half_fall`; enable slack 971 ps setup, 44 ps hold before clock-tree
  synthesis); the removal checks above, on the asynchronous resets of the divider and the toggle
  counter of Block No. 1 (its flow enables recovery and removal arcs, `syn/` of this IP does not);
  its `setup_lib.tcl` sets `ROM`, which its `user_setup.tcl` uses as an array (an error in every run).
- `` `ifndef SYNTHESIS `` guards only simulation checks (`initial` with `$fatal`); the RTL of fu3 uses
  the same guard. No conflict with `FTEL_SIGNOFF`.
- Open with the PD team: how the IP folder enters fu3 (each IP is a submodule whose root is the IP
  folder; here it is `22fdx/rx/digital` of this repository); dont-touch for the hand-placed samplers
  (HAS §4.3).

**D-31 Block No. 8 outside the wrapper, APB on `core_clk`** (HIGH, HAS v0.19 §4.10, §5.3, ch. 6,
ADR-005, ADR-008; `22fdx/rx/top/PLAN_RX_TOP.md`).
- Why: the chip has no CSI-2 controller, and the CSR of the CSI-2 controller we checked has no D-PHY
  timer field, so the registers stay with the receiver (ADR-005 B). The receiver macro of
  `22fdx/rx/top` reaches them over SPI and APB.
- Where: a module of its own in `logical/`, beside `m_ftel_dphy_rx_wrap`, not inside it. The
  wrapper keeps the ports `i_dphy_rx_cfg_*` and `o_dphy_rx_sts_*` of D-2, so the core, the TN1/TN2
  benches and the PD view of D-30 stay as they are. A later change of K3 touches only this module.
- Clock and reset: `pclk` is `core_clk`, `presetn` the synchronized reset of `core_clk`. The
  configuration clock of HAS v0.18 and before is gone, and with it the reset synchronizer that D-3
  deferred.
- Status crossings: the source half of each toggle synchronizer is already in the core (D-2), so
  Block No. 8 holds the destination halves only. `m_ftel_dphy_rx_tsync`, which holds both halves, does
  not fit there.
- Clear of the toggles (HAS v0.19 §4.10, user decision of 2026-11-26, option A of four): the core
  clears its source toggles on `phy_core_rst`, and the three of Block No. 4 of a lane also while the
  lane is disabled (`w_hs_arst_n = w_byte_rst_n & reg_hs_lane_en`, Block No. 6). A toggle at 1 would
  then reach this module as one more event. The destination halves are held in reset over the same
  time:
  - Block No. 4 events of lane x: `presetn & ~phy_core_rst & reg_lane_en[x]`, where `reg_lane_en` is
    the registered AND of 2-flop synchronized enables, the same depth as `reg_hs_lane_en` of Block
    No. 6, so both clears start in the same `core_clk` cycle when the enables come from `core_clk`
    registers (the macro);
  - the other events (`cl_abort`, `erresc`, `hs_rx_timeout`, `esc_timeout`): `presetn &
    ~phy_core_rst`;
  - each through a `m_ftel_dphy_rx_rst_sync`: asserted at once, released two `core_clk` edges later.
    With enables from another clock the two clears may start one cycle apart; the release two edges
    later still covers it ⚠️. An enable pulse shorter than one `core_clk` cycle could clear one side
    only; enables are levels.
- The options not taken (put to the user on 2026-11-26): B, the core exports its clear (changes the
  wrapper ports and the PD view); C, a note only (counters wrong after each reset or lane disable);
  D, flags and counters reset by `phy_core_rst` (loses the counts and misses the lane disable).
- A soft PHY reset of the macro resets the core, not this module, so the configuration, the flags and
  the counters survive it.
- Withdrawn hand-written RTL of 2026-11-26 (kept outside the repository for a comparison after Gate 5):
  its choices are input for the block file of the flow unit, not binding. They were: destination half
  as `m_ftel_dphy_rx_sync` plus an edge register per event; lane fields padded to `C_MAX_LANES` in the
  order of Table 6-2; `prdata` 0 outside `psel`.
- When the unit is imported: the `sources` line of the evidence hashes `logical/`, so the 507 runs of
  TN1 and TN2 are made again through the regression runner and compared with
  `--drop-lines '^sources '`.

**D-32 Module prefix `m_ftel_` again, define `FTEL_SIGNOFF`** (HIGH, HAS v0.20, rtl_rule 1.6 N1, K10;
`22fdx/rx/verification/PLAN_RENAME_FTEL.md`).
- Why: since 2026-11-25 the DC and LEC scripts of the PD flow of fu3 define `FTEL_SIGNOFF` only, and its
  tables of IPs name most wrappers `m_ftel_<ip>_wrap`; on 2026-11-20 the fu3 library renamed its cells
  `m_ftel_lib_*`, ports unchanged. The sign-off branch of the two clock cells (D-30) was no longer
  taken, and the cells it called no longer existed: the PD DC of 2026-11-27 on the old names left 8
  generic cells (the behavioural clock gate and clock inverter), and the PD LEC could not link that
  netlist. The user chose the FX1 prefix again for every module (2026-11-27).
- How: one mechanical rename by `verification/name_scan.py` with its allowlist. History rows, the
  records of the rename of 2026-11-04 (D-29 among them) and the names of the fu2 library cells (D-23,
  K10) keep the old prefix; test L0-names checks that no other line does.
- The PD flow is run from the repository by `verification/pd/run_pd.sh` (tests L0-pd-dc, L0-pd-lec): a
  copy of the flow of the SoC workspace with the row of this IP added, never written back.
- Same netlist, checked on 2026-11-27: our DC (`syn/run_syn.sh`, four corners) gives the netlists of
  the old names once `m_fpt_` reads `m_ftel_`, the date and the whitespace at line breaks aside; the
  72 other text outputs are equal, the run times in `qor.rpt` aside. The PD DC of the SoC workspace
  (`6df31da`) on the new names leaves 0 generic cells and 0 LINT-61, with the two clock cells of the
  fu3 library in the netlist (area 5876.12 µm²; slack in2reg 44.67, reg2icg 710.57, reg2out 2129.30,
  reg2reg 227.79 ps). Its LEC succeeds: 2854 passing points, 0 failing; the 40 unmatched points are
  the clock-gate latches that DC inserts.
- Same function, checked on 2026-11-27 by one full run of `verification/regress.py` (45/45 PASS):
  the 507 runs of TN1 and TN2 equal those of 2026-11-04 byte for byte in every column, the name of
  the gate block in one log line of the 31 TN2b runs through it aside; evidence 9/9, 10/10, 12/12;
  the requirement status (`req/rtm.json`) is unchanged but for the names and the file hashes.

## 5. Notes for the HAS (no RTL question pending)

No CF-GAP stop occurred: every behaviour visible at the PPI or the AFE is defined by the HAS (v0.11; Block No. 1
by v0.14). While
writing the RTL these points were read literally; the HAS could state them to remove doubt:

| # | Point | RTL reading |
|---|---|---|
| N-1 | A burst without a lock whose line is stuck at one level: §4.6 clears every entry of the burst still in the delay line, and also asks for the SoT sync error flag on its last active entry | No active entry remains, so no `errsotsynchs_x` is raised for that burst; the EoT sync error status is raised |
| N-2 | Escape watchdog expiry and a line-state transition in the same cycle | The line-state transition wins (D-8) |
| N-3 | Line states not named in Tables 4-4 and 4-5 (e.g. LP-01 in DL_LP_RQST, LP-00 in DL_STOP) | The state is kept (D-8) |
| N-4 | `rxclkesc_x` is the XOR of the synchronized Dp and Dn, combinational | Cannot glitch in escape mode (one line changes at a time); a direct LP-01 ↔ LP-10 change could |
| N-5 | Status of aborted clock-lane requests | Closed 2026-12-07: aborted HS requests only (D-14); before, both HS and ULPS aborts. Stated by HAS v0.23 (§4.4, §4.10) |
| N-6 | Loss of the clock, HAS v0.13: `cl_rxclkactivehs` falls 50-60 ns after the last clock edge | The toggles change on rising edges only. The trail ends on a falling edge, and near 800 and 1600 Mb/s the edge toggle aliases. Simulation (§8): 38.5-42.2 ns after the last edge at 80 Mb/s, at most 54.7 ns at every rate. HAS v0.14 states the upper bound, at most 60 ns, which is TCLK-MISS |
| N-7 | Search-limit `errsotsynchs_x` of a burst whose limit entry lies in the EoT cut | Closed 2026-12-09: the flag goes to the last active entry, as for a burst ended before the limit (D-12). Before, the cut cleared it and the burst had no `errsotsynchs_x`, against §4.6; the verification of Block No. 4 in place found it (Phase 5 finding HS-3, one burst of tc_008; a scratch copy with the fix changed only that burst, to one pulse). The PPI and the status of every other burst do not change. The HAS states it at its next revision |

## 6. Timing constraints and trial synthesis (Stage D)

`sdc/m_ftel_dphy_rx_wrap.sdc` holds the design intent: clocks, exceptions and I/O budgets. `syn/`
adds the synthesis environment (library, margins before clock-tree synthesis, drive and load) and
runs Design Compiler on it; the commands are in the README. Both exist since 2026-10-10. STA after
layout comes with the target technology (M7).

**Logic depth.** Two risks were named before synthesis; the trial below measures them.
- The EoT backward scan (D-12) is combinational over `PARA_EOT_DELAY_BYTES` entries in one byte
  clock: +2.61 ns of 4.46 ns at 1792 Mb/s. Fallback if layout takes the margin: pipeline the scan by
  K cycles and deepen the line by K.
- The eight comparators, the lock priority and the barrel shifter of the sync search are one cycle.
  The polarity XOR and the lane-map multiplexer now sit in front of them (D-24). At least +2.61 ns at
  1792 Mb/s.

**Constraints of Block No. 1.**
- Clocks:
  - `ddr_clk` on `afe_cl_hs_clk`: period 2 UI at the top line rate, the parameter
    `DPHY_RX_LINE_RATE_MBPS`. Default 1792 Mb/s, the envelope of HAS-CSI; R1 of the HAS is 1500 Mb/s
    (OPEN K1).
  - The inverted DDR clock has no clock of its own: `ddr_clk` propagates through the clock inverter
    `u_dont_touch_clk_inv_0` with its sense inverted.
  - `byte_clk`: generated clock, divide by 4, defined at the input `i_clk` of the clock gate
    `u_dont_touch_cg_0`. This note placed it on the top bit of `reg_div_cnt` before. Defined there,
    it also reaches the adder of the counter (DC TIM-052) and creates two hold checks inside the
    divider that do not exist (about −20 ps). ✅
  - `rxbyteclkhs` is `byte_clk` behind the gate. The enable is checked by the setup and hold of the
    library clock-gating cell (D-23).
  - `core_clk` is asynchronous to the DDR family (`ddr`, `ddrn`, byte). The reset synchronizers
    (`byteclk_en`, DDR reset) and the toggle synchronizers have asynchronous inputs, so their first
    stage is not timed, as for every synchronizer of Table 4-2.
- Samplers: input delays on `afe_hs_bit_x` against both edges of `afe_cl_hs_clk`. The transmitter
  centres each edge in a bit, so a bit changes a quarter of a DDR period after an edge, within the
  skew of the AFE and the routing. That skew is the parameter `DPHY_RX_HS_SKEW_NS`, 0 until the AFE
  team answers A8 (OPEN ADR-001). Hand placement next to the AFE (HAS §4.3).
- Load phase, `reg_load` → `reg_load_fall`: half a period, the only short path. The two flip-flops
  sit with the samplers (D-17, REQ-365).
- Parallel registers → first `rxbyteclkhs` stage: each half loads once per word, 3 DDR periods (2.5
  for the falling half) before the byte-clock edge that takes it, and loads again 1 period (1.5)
  after that edge. Multicycle setup 3 and hold 3, in DDR periods (`-start`); otherwise STA assumes a
  change on every DDR edge.
  - This note said hold 2 before. Hold 2 checks a launch at the capture edge, which the load phase
    never makes, so it is one DDR period too pessimistic. Trial at 1792 Mb/s, −40 °C: +35 ps with
    hold 2, +1151 ps with hold 3. ✅
- Hold of that transfer, rising half: about one DDR period plus the clock-to-output delay, minus the
  insertion delay of `rxbyteclkhs` relative to the DDR clock (divider flip-flop, gate, byte clock
  tree). Setup has more than 3 DDR periods.
  - The trial leaves +1.15 ns at 1792 Mb/s with ideal clocks. A byte clock that reaches these
    registers more than about 1.15 ns after the DDR clock needs hold buffers on these 8 bits per
    lane ⚠️. The estimate from the 130 nm library was about 1.5 ns.
- Reset recovery: the gate-enable reset is released on a rising DDR edge. The divider recovers in
  one period, `reg_load_fall` in half a period (rtl_rule K3, K11). `syn/dc_syn.tcl` enables the
  recovery and removal arcs.

**Constraints of the ports.**
- Inputs: the reset, the PPI control and the LP-RX outputs enter through synchronizers; the
  configuration is static while it is used (Table 4-2). All are false paths.
- Outputs:
  - Launched by `rxbyteclkhs`: 30 % of the byte clock is left to the receiver.
  - Launched by `core_clk`: 40 % of `core_clk` is left to the receiver. `rxclkesc_x` is in this group:
    it is core_clk flip-flops and a gate (N-4). A receiver that clocks with it needs a clock of its own
    on that pin (GCA review 2026-12-12, sdc 0.2).
  - Both budgets are to agree with the CSI team at integration (OPEN).
  - The asynchronous outputs and the status of the Block No. 8 placeholder are false paths. The tied
    `errsyncesc_x` (K2) is no timing end-point and is not in that list.
  - `rxbyteclkhs` is a clock for the receiver and has no output delay. It is the one endpoint that
    `check_timing` reports as unconstrained ✅ (PD DC run of 2026-12-12).
- The CDC and RDC flows read the same file (`sdc_data` in `cdc/cdc.sgdc` and `rdc/rdc.sgdc`). Its
  object names follow the netlist of Design Compiler (`<signal>_reg`). Whether SpyGlass resolves
  them is seen at the first CDC run (M4) 🔍.

**Trial synthesis, 2026-10-10** (`syn/run_syn.sh`, `syn/summarize.sh`).
- Tool and design: Design Compiler X-2025.06-SP5, `compile_ultra -no_autoungroup`, 4 lanes, default
  configuration.
- Library: the standard-cell library of the target, named in `.env` (see `.env.example`), slow corner
  (0.72 V) at −40 °C and 125 °C. The installed models of that corner include a body bias; the body
  bias of the chip is not decided 🔍.
- Before clock-tree synthesis: ideal clocks, no wire load. Uncertainty for setup/hold is 30/10 ps
  for the DDR family and 100/20 ps for `core_clk`; clock transition 30 ps.

Slack in ps, setup unless marked:

| Corner, line rate | Samplers (`ddr_clk` worst) | Half period | Parallel → byte, setup / hold | Gate enable (`byte_clk` worst) | Divider recovery | `core_clk` worst |
|---|---|---|---|---|---|---|
| 125 °C, 1792 Mb/s | +235 | +361 | +2685 / +1155 | +950 | +463 | +2768 |
| −40 °C, 1792 Mb/s | +239 | +372 | +2693 / +1151 | +964 | +472 | +2788 |
| 125 °C, 1500 Mb/s | +290 | +470 | +3228 / +1373 | +1168 | +572 | +2768 |
| −40 °C, 1500 Mb/s | +293 | +481 | +3236 / +1368 | +1181 | +581 | +2788 |

- TNS is 0 in every clock group of the 4 runs. The worst hold of the design is +36 ps, from
  `reg_hs_pre` to `reg_hs_word` (byte clock to byte clock, ideal clocks).
- `report_constraint` lists one violator: leakage power against a target of 0 that the script does
  not set. It is an optimization goal of the tool, not a constraint of the design.
- Samplers: +235 ps of the 279 ps quarter period at 1792 Mb/s. The skew of the AFE and the routing
  (A8) comes out of this.
- The worst `byte_clk` path is the gate enable, which has one DDR period from the reset synchronizer
  in the DDR clock. The EoT backward scan follows with +2.61 ns. The worst `core_clk` path is an AFE
  enable output against its output budget.
- Area at 125 °C (about 0.3 % less at −40 °C): 5964 µm² of cells, 9958 cells of which 2654 are
  flip-flops.
  - Block No. 4, 4 lanes: 4092, of which EoT 3497 (59 % of the IP) and sync search 522.
  - No. 6: 875. No. 3: 492. No. 2: 56. No. 7: 36.5.
  - No. 1: 412, of which deserializers 113, LP filters 64, synchronizers 29, byte clock 18 and clock
    activity 17.
  - HAS v0.17 (D-28, 2026-11-03, `PARA_STOP_DRAIN_EN` = 0): 5948 µm² at 125 °C, 9901 cells of which
    2646 are flip-flops, against 5990 µm² and 2666 for the RTL of v0.16 run the same day: No. 3 480
    (was 492), No. 4 4088 (was 4118). Every WNS as before, except `core_clk` at −40 °C, 3 ps less
    (+2785 ps); TNS 0 in all 4 runs.
- Not modelled: wires, clock trees, the skew at the samplers, the corner and the body bias of the
  chip. The numbers rank the paths; they do not sign off the timing.

## 7. Lint log

One line per correction round (rule 1 of `/dphy_rtl_gen`: at most 3 rounds per module).

| Module | Round | Finding | Fix |
|---|---|---|---|
| `m_ftel_dphy_rx_afe_adapter` | 1 | VCS Lint-[UI]/[ONGS]: clock-lane AFE enables not connected | `o_afe_cl_hs_en`, `o_afe_cl_term_en` assigned |
| `m_ftel_dphy_rx_timing_init` | - | checker N11 on the output resets and on `i_phy_core_rst` | checker corrected: N11 covers clock inputs and active-low reset inputs (rtl_rule 1.1); no RTL change |
| `m_ftel_dphy_rx_dl_ctrl` | 1 | checker T1: REQ-135 tagged but not in the header | header completed |
| whole IP (SpyGlass) | 1 | 29 W415a (multiple assignments in one always block), 3 W528 (timer fields distributed but unused) | encoders rewritten (D-15); Block No. 6 distributes only the fields Blocks No. 2-4 use |
| whole IP (`flow_check` P3a) | 1 | CF-COVER REQ-164, REQ-182 untagged | tags added in `_eot` and `_dl_ctrl` |
| whole IP (HAS v0.12) | 1 | P2 CF-CONFIG: config package header behind the spec; P3a CF-COVER REQ-324 (this IP completes the deserialization) untagged | package regenerated; tag added at the barrel shifter of `_sync_search` |

| `m_ftel_dphy_rx_*` (HAS v0.14, rtl_rule 1.2) | 1 | VCS per module (`_cg`, `_clk_inv`, `_clk_act`, `_byte_clk`, `_hs_deser`, `_afe_adapter`, `_timing_init`, `_cl_ctrl`): 0 / 0 / 0 at the first round | - |
| whole IP (SpyGlass, HAS v0.14) | 1 | STARC05-1.3.1.3 (AsyncResetOtherUse): the gate-enable reset synchronizer output is also the enable of the clock gate | intended structure of rtl_rule K2 (4), waived with D-19 in `lint/lint_waiver.tcl` (first attempt: `-comment {...}` is an SGDC syntax error, the comment must be a quoted string) |
| whole IP (`flow_check` P3a, HAS v0.14) | 1 | CF-COVER REQ-083 (termination enable from the FSM register, no extra timer) untagged | tags added at the state registers of `_dl_ctrl` and `_cl_ctrl` |
| whole IP (`flow_check` P3a, HAS v0.15) | 1 | CF-DRIFT: the configuration package was regenerated (header HAS v0.15) after both lints | lints rerun, no RTL change: VCS 0 / 0 / 0 for 1, 2, 4 lanes; SpyGlass `lint_rtl` 0 / 0 / 0, one waiver (D-19) |
| `_hs_datapath`, `_sync_search`, `_eot` (HAS v0.16) | 1 | VCS 0 / 0 / 0 and SpyGlass 0 / 0 / 0 at the first round; `flow_check` P3a CF-COVER REQ-186 (guaranteed range of the trailer removal, a constraint in v0.16, a decision before) untagged | tag added at `w_skip` of `_eot` |
| `_dl_ctrl`, `_hs_datapath`, `_eot` (HAS v0.17, D-28) | 1 | VCS 0 / 0 / 0 for 1, 2, 4 lanes and for `PARA_STOP_DRAIN_EN` = 1; `check_rtl_rules` T2 on `w_stop_hold`, `o_line_busy` and `p_busy` until the P1 resync gave their REQs; `flow_check` P3a CF-TAG REQ-146 (retired: the old "keep waiting" decision), CF-COVER REQ-382 to REQ-391, CF-TAG OPEN for REQ-386, REQ-390, REQ-391 | tags added after the resync; two stale comments (EoT done in `_eot`, the parents of `_sync`) corrected; SpyGlass `lint_rtl` 0 / 0 / 0 at the first round |

Final state (HAS v0.17, rtl_rule 1.2): `check_rtl_rules` 0 violations on 22 files; VCS 0 Error /
0 Warning / 0 Lint for `PARA_NUM_LANES` = 1, 2, 4 and for `PARA_STOP_DRAIN_EN` = 1; SpyGlass
`lint_rtl` 0 Fatal / 0 Error / 0 Warning, one waiver (D-19); `flow_check` P3a 0 conflicts, 304/304 REQs
in scope tagged.
VCS `+lint=all` does not report latches or unused nets (probe of 2026-10-03); SpyGlass covers them.

## 8. Simulation of Block No. 1 (directed, 2026-10-07)

Rerun on 2026-10-19 after the Block No. 4 fix of HAS v0.16: PASS at the five line rates.

`sim/tb_afe_adapter/run.sh`: `tb_afe_adapter.sv` drives the core `m_ftel_dphy_rx` with four lanes.
The clock-lane FSM, the reset synchronizers and the byte-clock enable are the real ones.
- Per line rate: four clock-lane bursts of 64-67 DDR periods, so the divider stops at every phase.
- Data: PRBS31 on lanes 0 and 2; lane 1 repeats lane 0 and lane 3 inverts lane 2, with polarity bits
  `1010`.
- Pulses at the HS-RX output during TCLK-SETTLE and after the trail.
- Zero-delay RTL. The checks are listed in the TB header; they cover REQ-340, REQ-341, REQ-343,
  REQ-344, REQ-346, REQ-347, REQ-364 and the Λ of REQ-266.

| Rate (Mb/s) | Words checked | Λ (byte clocks) | `rxbyteclkhs` start after `cl_rxclkactivehs` (DDR periods) | Loss seen after the last rising edge (ns) | `cl_rxclkactivehs` falls after the last edge (ns) | Result |
|---|---|---|---|---|---|---|
| 80 | 55 | 2.0625 | 3.41-3.56 | 46.0-49.7 | 38.5-42.2 | PASS |
| 800 | 51 | 2.0625 | 3.12-3.87 | 41.0-49.1 | 44.7-52.8 | PASS |
| 1500 | 46 | 2.0625 | 3.03-3.96 | 45.2-49.1 | 49.5-53.5 | PASS |
| 1600 | 45 | 2.0625 | 3.07-3.51 | 46.1-49.6 | 50.4-54.0 | PASS |
| 1792 | 44 | 2.0625 | 3.34-3.92 | 46.0-49.4 | 50.4-53.8 | PASS |

Every word is 8 consecutive bits, bit 0 received first, and words follow each other. All lanes are
cut at the same time, and the polarity inversion works.

`rxbyteclkhs` behaves as specified:
- It rises only in CL_HS_CLK, never on a pulse at the HS-RX output.
- Every pulse is whole: period 4 DDR periods, high phase 2.
- It is Low after the gate closes, whether the clock stopped in the high or the low half.

The loss of the clock is never seen while the clock runs, including at 800 and 1600 Mb/s where the
edge toggle aliases. At 800 Mb/s it is seen up to about 3 DDR periods early, from the slow toggle.

One TB artefact was corrected before the final runs: the half UI is rounded to the 1 ps simulation
resolution, and the expected periods are derived from it.

## 9. Simulation of the whole receiver against AMD's D-PHY RX (TN1, XSIM, 2026-10-19/20)

`fpga/exp1/run_exp1.sh` (TN1 of `fpga/PLAN_TN1_TN3.md`; fix plan `fpga/PLAN_TN1_FIX.md`) sends one
D-PHY line from `dphy_line_gen.sv` to two receivers:
- AMD's D-PHY RX (mipi_dphy 4.3, Vivado 2025.2), generated for each rate and lane count;
- the core `m_ftel_dphy_rx` behind a front end:
  - `IBUFDS_DPHY`, the input buffer of AMD's receiver, with the same strength on the pads (default
    since the fair run, `fpga/PLAN_TN1_FAIR.md`; LP-RX outputs follow the HS levels, the HS-RX output
    keeps its last bit at LP-11);
  - or `afe_model.sv` (`+AFE=model`; ADR-001 option A: LP-RX outputs, unsampled HS bit, DDR clock;
    LP-00 during HS and HS-RX output 0 outside HS).

Both PPIs are written as ILA-style CSVs and compared with the truth file of the generator by
`fpga/tools/csi2_dump.py bursts`. The bursts carry dummy data, not CSI-2 packets, and there is no
escape, ULPS or deskew traffic. The RTL is zero-delay and `core_clk` runs at 200 MHz.

A burst passes on a lane when:
- the payload arrives intact and in order;
- `rxsynchs` is seen once and no error flag is raised;
- no `rxvalidhs` occurs outside a burst;
- for ftel_dphy_rx only, the trailer bytes stay within HAS Table 4-7. AMD's receiver keeps the
  trailer, so it has no limit.

| Scenario | Rate (Mb/s), lanes | What varies | AMD: trailer bytes | ftel_dphy_rx: trailer bytes | Result |
|---|---|---|---|---|---|
| E1-1 | 1440, 4 | 1 to 1024 bytes | 16-17 | 0 | PASS |
| E1-2a-c | 1440, 4 | PRBS9, sync-like data, uneven lanes | 16-17 | 0 | PASS |
| E1-3a-g | 1440, 4 | THS-PREPARE and THS-ZERO at their limits, minimum TRAIL/EXIT/LPX, clock skew, lane skew up to 139 ps, AFE noise (E1-3g, behind `afe_model`) | 14-17 | 0 | PASS |
| E1-4a | 260, 4 | default and minimum timing | 1-2 | 0; behind `afe_model`, 0-2 in 8 of 40 bursts at minimum timing (limit 4) | PASS |
| E1-4b, E1-4c | 800 and 1500, 4 | rate | 9 and 17-18 | 0 | PASS |
| E1-4d, E1-4e | 1440, 2 and 1 | lanes | 16-17 | 0 | PASS |
| E1-5, 96 runs | 260-1500, 4 (fair run: both receivers; before it: ftel_dphy_rx alone) | trail min/def/max × jitter × 0 or 40 ns of junk, `core_clk` 400 ppm slow | 1-25 | within Table 4-7; most 12, at 1440 Mb/s with junk | PASS |
| R-80 | 80, ftel_dphy_rx alone | outside the guarantee | - | 0-1, in 10 of 36 bursts | report only |
| LG-*, 24 runs (HAS v0.17) | 80-1792, ftel_dphy_rx alone, 4 | back-to-back bursts at the minimum THS-EXIT + TLPX; minimum THS-PREPARE + THS-ZERO, minimum THS-TRAIL, THS-EXIT 400 ns | - | 0-3 below 240 Mb/s, 0 from 240 Mb/s | PASS |
| DR-*, 24 runs (HAS v0.17) | the same, `PARA_STOP_DRAIN_EN` = 1 | `stopstate_x` checked after the drain; NEG-drain: the same check on the default build must fail | - | as LG-* | PASS; NEG-drain fails as planned |

How the results were reached:

1. **First run, 2026-10-19, RTL of HAS v0.15.** AMD's receiver passed everything; ftel_dphy_rx
   failed two ways.
   - F1: below about 800 Mb/s the last bytes of a burst were lost. Fixed by D-26 and the new
     `eot_skip_bytes` formula.
   - F2: one `rxvalidhs` pulse after `rxactivehs` in every burst. Fixed by D-27.

   The outputs of this run are kept in `fpga/work/exp1/_v015` (gitignored).
2. **Second run, RTL of HAS v0.16.** Everything passed except two E1-5 runs, which kept more trailer
   bytes than the first Table 4-7 allowed (4 at 400 Mb/s without junk, 10 at 1200 Mb/s with junk).
   The payload was intact. That table had been measured with `core_clk` in a fixed ratio to the
   line, so LP-11 met only a few of its phases.
3. **Window measurement.** `run_exp1.sh window` adds `+CORE_HALF=2.501` (`core_clk` 400 ppm slow,
   so it drifts through every phase). It runs `eot_skip_bytes` from the model value − 1 to + 2, with
   280 bursts on four lanes per cell; `eot_window.py` prints the table.
   - At 600, 800 and 1440 Mb/s the model value + 1 already lost payload, in 1 to 7 of 1120 bursts.
   - The constant of Table 3-2 was therefore refitted from 27 to 24 ns (D-26). The values change
     at 600 Mb/s from 5 to 4, at 800 from 7 to 6 and at 1440 from 14 to 13.
   - With the new values, + 1 loses no payload at any rate and + 2 loses some at every rate.
   - Table 4-7 was rewritten from this measurement (HAS v0.16, amended 2026-10-20).
4. **Final run, 2026-10-20.** All 113 scenarios pass for both receivers (`run_exp1.sh summary`). The
   full sequence took 8 minutes, including the new compilation of the six Vivado builds after the
   source change.
5. **Fair run, 2026-10-20 (`fpga/PLAN_TN1_FAIR.md`).** The core sits behind `IBUFDS_DPHY`, as AMD's
   receiver does, and E1-5 runs both receivers at eight rates.
   - All 113 scenarios pass for both receivers. Every run of both shows equal LP outputs of the two
     sets of buffers at every change (4 854 302 changes in 226 runs).
   - Without junk the core keeps no trailer byte at any rate.
   - Behind `afe_model`, the core keeps up to 4 trailer bytes at 260 and 400 Mb/s without junk. Behind
     `IBUFDS_DPHY` it keeps none, because that model keeps the last trail bit after LP-11 where
     `afe_model` gives 0. Table 4-7, measured behind `afe_model`, stays the worse case.
   - With junk the trailer bytes are the same behind both front ends.
   - The same scenarios behind `afe_model` (`run_exp1.sh model`) pass. Their captures, and those of the
     window measurement, equal the run before the change byte for byte.
   - `fpga/exp1/tn1_evidence.py` passes its 8 checks.
6. **Low gap between bursts, 2026-11-03 (HAS v0.17, `fpga/PLAN_EOT_NOWAIT.md`).** `run_exp1.sh lowgap`
   sends 32 bursts of 1 to 64 bytes per lane at the minimum THS-EXIT + TLPX to ftel_dphy_rx alone.
   - On the RTL of v0.16 the lane missed bursts below about 170 Mb/s: 16 of 32 per lane at 80 and
     120 Mb/s, 24 of 32 at 160 Mb/s; at 80 Mb/s THS-EXIT had to reach 300 ns (TLPX 50 ns). The lane
     waited in DL_HS_EOT for EoT done while the next HS request went by.
   - On the RTL of v0.17 (D-28) every burst is received in all 24 settings, and `run_exp1.sh drain`
     gives the same with `PARA_STOP_DRAIN_EN` = 1. The trailer bytes equal those of v0.16. Between
     two bursts `rxactivehs_x` is Low for 330-400 ns at every rate.
   - The whole TN1 set ran again on the v0.17 RTL (230 runs and the 128 cells of `window`): every
     capture equals the v0.16 run in every column but `stopstate_x`, which rises 2-5 byte clocks
     earlier (no wait), with the same number of pulses. `tn1_evidence.py` passes its 9 checks (new
     check `lowgap`), and its `evselftest` finds the 19 planted faults.
