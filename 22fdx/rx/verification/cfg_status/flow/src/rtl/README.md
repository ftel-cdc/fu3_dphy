# Configuration and Status (Block No. 8): RTL

RTL branch (Phase 3R) of the in-house RTL flow, 2026-12-01. Inputs: the specification
`spec/ftel_dphy_rx_cfg_status_spec.md` (revision 0.21), `schemas/structured_spec.json` (57
requirements, Gate 1 approved 2026-12-01), `schemas/final_config.json` (Gate 2 approved
2026-12-01) and the default rule file of the flow under `spec_template/`. No verification
file, test, assertion or earlier result was read.

Synthesis: by the flows of the IP after the import. This branch has no synthesis target, so no
synthesis result exists here.

## Modules

| Module | File | Role | Instances (default) |
|---|---|---|---|
| `m_ftel_dphy_rx_cfg_status` | `src/rtl/m_ftel_dphy_rx_cfg_status.sv` | Top: register file, its adaptation to the parameters (Part 4, section 2), the clears and the event channels | 1 |
| `m_ftel_dphy_rx_cfg_status_evt` | `src/rtl/m_ftel_dphy_rx_cfg_status_evt.sv` | One event channel: destination half of the toggle synchronizer, event pulse to the hardware write of the sticky flag, saturating counter cleared with its flag (section 3) | 6 x `PARA_NUM_LANES` + 1 = 25 |
| `m_ftel_dphy_rx_cfg_status_clr` | `src/rtl/m_ftel_dphy_rx_cfg_status_clr.sv` | Core clear and one lane clear per lane of the destination halves (section 4) | 1 |

Read-only cells of `src/reuse/`, instantiated as they are, never edited or copied:

| Module | Role | Instances (default) |
|---|---|---|
| `m_ftel_dphy_rx_csr` | Register file (header says GENERATED), 4 lanes, 8-bit counter fields, `PARA_ASYNCHRONOUS` 0 | 1 |
| `m_ftel_dphy_rx_csr_sync` | Synchronizer of the register file, used only when `PARA_ASYNCHRONOUS` is 1; in the filelist because the register file names it | 0 |
| `m_ftel_dphy_rx_sync` | Level synchronizer, `PARA_LEVELS` 2 | 30 (25 channels, cl_enable, 4 dl_enable) |
| `m_ftel_dphy_rx_rst_sync` | Reset synchronizer: asserted at once, released on the second edge | 5 (core clear, 4 lane clears) |

Elaborated hierarchy (default parameters, 62 instances below the top; full list in
`work/rtl/elab_hierarchy.txt`):

```
m_ftel_dphy_rx_cfg_status
  u_ftel_dphy_rx_csr
  u_ftel_dphy_rx_cfg_status_clr
    u_ftel_dphy_rx_rst_sync                       core clear
    u_ftel_dphy_rx_sync                           cl_enable
    gen_lane[x].u_ftel_dphy_rx_sync               dl_enable bit x, x = 0..3
    gen_lane[x].u_ftel_dphy_rx_rst_sync           lane clear x
  u_ftel_dphy_rx_cfg_status_evt                   cl_abort channel
    u_ftel_dphy_rx_sync
  gen_event_kind[k].gen_event_lane[x].gen_lane_on.u_ftel_dphy_rx_cfg_status_evt
    u_ftel_dphy_rx_sync                           k = 0..5, x = 0..PARA_NUM_LANES-1
```

Event kind k: 0 errsoths, 1 errsotsynchs, 2 erreotsync (lane clear x), 3 hs_rx_timeout,
4 erresc, 5 esc_timeout (core clear). Channel (k, x) sets `STS_STICKY` bit 4k+x and fills
`cnt_x` of the counter register at offset 0x24 + 4k; the cl_abort channel sets bit 24 and
fills `CNT_CL_ABORT`.

Compile order (`src/rtl/filelist.f`, paths from the design root): `m_ftel_dphy_rx_csr_sync`,
`m_ftel_dphy_rx_csr`, `m_ftel_dphy_rx_sync`, `m_ftel_dphy_rx_rst_sync`, then
`m_ftel_dphy_rx_cfg_status_evt`, `m_ftel_dphy_rx_cfg_status_clr`, and the top last.

## Parameters

| Parameter | Module | Legal values | Default | Check |
|---|---|---|---|---|
| `PARA_NUM_LANES` | top, clr | 1, 2, 4 | 4 | `gen_check_num_lanes`: elaboration stops with `$fatal` otherwise |
| `PARA_CNT_WIDTH` | top, evt | 1 to 8 | 8 | `gen_check_cnt_width` |
| `PARA_LANE_SEL_W` | top | 1 at 1 or 2 lanes, 2 at 4 lanes | 2 | `gen_check_lane_sel_w` |

All three are `parameter logic [31:0]`. Every other constant is a `localparam` of its module
(no package, no import). The register file is always instantiated for 4 lanes; lanes at or above
`PARA_NUM_LANES` have no channel, their inputs to the register file are 0 and their `CFG_LANE`
bits are masked in `prdata` and in `cfg_lane_map` and `cfg_lane_pol`.

## Cycle timing

- APB: setup cycle T0, first access cycle T1, second access cycle T2. The register file captures
  `paddr` (bits 1:0 forced to 0) and `pwdata` at the end of T0. A write takes effect at the end
  of T1 (`o_reg_wr_en` of the register file is High in T1). A read captures the register values
  of T1 into `prdata`. `pready` is Low in T1 and High in T2; `pslverr` is always Low.
- Event: a change of a status toggle reaches the second synchronizer flip-flop after 2 `pclk`
  edges; the XOR with the delay flip-flop is High for one cycle; at the end of that cycle the
  flag is set and the counter adds one (saturating at all ones).
- Clear of flag and counter: a write of 1 to a flag bit of `STS_STICKY` clears the flag (register
  file) and the counter (channel) at the same edge, the end of T1. An event in that cycle wins:
  the flag stays set and the counter becomes 1.
- Clears of the destination halves: core clear asserted at once when `phy_core_rst` rises or
  `presetn` falls, released on the second edge after both end. Lane clear x asserted at once with
  the core clear or when the register of lane x falls (2 synchronizer flip-flops and the AND
  register after `dl_enable_x` or `cl_enable` falls), released on the second edge after both
  causes end. The clears reset only the 2 synchronizer flip-flops and the delay flip-flop of a
  channel; flags and counters are reset by `presetn` only.

## Mapping of the requirements

Count of requirements tagged per file: top 48, evt 13, clr 10 (a requirement can be tagged in
more than one file). 54 of the 57 requirements are tagged; the 3 others are not behaviour of
this RTL (end of the table).

| REQ | Module | Implementing block | Note |
|---|---|---|---|
| REQ-029 | top, evt, clr | `i_clk_apb` is the only clock; every process runs on it | |
| REQ-030 | top | `PARA_NUM_LANES`, `gen_check_num_lanes`, lane generate loops | Enabling lanes at run time by `dl_enable_x` is behaviour of the receiver core; here `dl_enable` drives only the lane clears |
| REQ-393 | top, evt | `PARA_CNT_WIDTH`, `gen_check_cnt_width`, `reg_cnt` | |
| REQ-419 | top | `PARA_LANE_SEL_W`, `gen_check_lane_sel_w`, `o_cfg_lane_map` | The derivation belongs to the wrapper; this block checks the value |
| REQ-054 | evt | `u_ftel_dphy_rx_sync`, `reg_toggle_delay`, `w_event` | |
| REQ-055 | top | `gen_lane`: state fields into `STS_STATE` without synchronizer | |
| REQ-394 | clr, top | core reset synchronizer, enable synchronizers, `reg_lane_en`, lane reset synchronizers | |
| REQ-059 | evt, clr | `m_ftel_dphy_rx_sync` with `PARA_LEVELS` 2 | The `PARA_LP_SYNC_STAGES` part concerns other blocks |
| REQ-060 | evt | destination half: 2 flip-flops, delay flip-flop, XOR | The source half is in the receiver core |
| REQ-395 | top | module `m_ftel_dphy_rx_cfg_status`, APB subordinate on `pclk` | Placement outside the wrapper and the connection one to one are done by the integration |
| REQ-210 | top | register file: `CFG_*` registers | |
| REQ-420 | top | register file instance: no `deskew_bypass` field, no port for it (R1) | Satisfied by absence |
| REQ-212 | top | 6 x `PARA_NUM_LANES` + 1 channels, `STS_STATE` inputs | |
| REQ-214 | top | configuration fields are flip-flops of `pclk` in the register file | |
| REQ-215 | evt, top | `o_event` to `i_hw_we_*` and `i_hw_wdata_*`, `w_cnt_nxt` | |
| REQ-396 | clr, top | lane clear x, `w_rst_n_event_clear` kinds 0 to 2 | |
| REQ-397 | clr, top | core clear, `w_rst_n_event_clear` kinds 3 to 5, cl_abort channel | |
| REQ-398 | evt, clr, top | clears through reset synchronizers; `reg_cnt` on `presetn` only | Flags are in the register file, reset by `presetn` only |
| REQ-399 | evt | `w_cnt_clear`, `w_cnt_base`; hardware write wins in the register file | |
| REQ-421 | evt | one clear per channel, from its own `pwdata` bit | |
| REQ-216 | top | `STS_STATE` read without synchronizer | |
| REQ-400 | top, evt | register file and `reg_cnt` reset by `presetn`; `phy_core_rst` reaches only the clears | |
| REQ-441 | clr, evt | `presetn` in the cause of the core clear, which resets every destination half | See Unresolved U1 |
| REQ-401 | top | APB3 subordinate, 7-bit `paddr` (128 bytes) | |
| REQ-402 | top, all | `presetn` is the asynchronous active-Low reset of every register | Synchronized release is done by the integration |
| REQ-403 | top | `w_csr_paddr`: `paddr` bits 1:0 forced to 0 | |
| REQ-422 | top | register file in one-clock mode: `pready` High in T2; `i_slverr_en` 0 so `pslverr` Low | |
| REQ-423 | top | register file: write at the end of T1, read data captured in T1 | |
| REQ-406 | top | register file: read mux default 0, no write enable for other offsets | |
| REQ-407 | top | ports of Table 5-4 | |
| REQ-424 to REQ-427 | top | `o_cfg_*` straight from the register fields | |
| REQ-428 | top | `gen_lane`: `o_cfg_lane_map` field x = kept bits of `lane_map` field x | |
| REQ-429 | top | `o_cfg_lane_pol` = low `PARA_NUM_LANES` bits of `lane_pol` | |
| REQ-430, REQ-431 | top | `i_sts_cl_state`, `i_sts_dl_state` into `STS_STATE` | |
| REQ-432 to REQ-435 | top | toggle ports into `w_lane_toggle` and the cl_abort channel | |
| REQ-436 to REQ-438 | top, clr | `i_phy_core_rst`, `i_cl_enable`, `i_dl_enable` into the clr module | |
| REQ-408 | top | lane inputs 0 at or above `PARA_NUM_LANES`; `CFG_LANE` mask; unlisted bits 0 in the register file | |
| REQ-409 | top | register file offsets and reset values | |
| REQ-410 | top | flag bit 4k+x and bit 24 | |
| REQ-411 | top | counter fields `w_cnt_field` | |
| REQ-412 | top | field positions of the register file | |
| REQ-413 | top | `w_lane_rd_keep`, `w_prdata_mask`, `o_cfg_lane_map` | Reset reads 0xE4, 0x04, 0x00 at 4, 2, 1 lanes |
| REQ-414 | top | `STS_STATE`: `cl_state` 3:0, `dl_state_x` 5x+12 to 5x+8 | |
| REQ-439, REQ-440 | top, evt | counter in the low bits of its 8-bit field, other bits 0; saturation in evt | |
| REQ-057 | none | not behaviour of the RTL | A rule for software (change timer values, lane map and polarity only while the lanes are disabled) and for the consumers. The `cfg_*` outputs come straight from the register flip-flops, without synchronizer, as the rule assumes |
| REQ-061 | none | not behaviour of the RTL | An assumption on the sources (two events of one kind at least three destination cycles apart). Each change of a toggle seen by the synchronizer counts once; closer events may merge |
| REQ-415 | none | not behaviour of the RTL | The codes are produced by the lane FSMs of the receiver core; this block passes the 4-bit and 5-bit fields unchanged (REQ-414, REQ-216) |

## Flip-flops (RTL count)

| Register | Bits | Reset |
|---|---|---|
| Register file: `reg_addr` 7, `reg_wdata` 32, `reg_wstrb` 4, `reg_slverr` 1, `reg_rd_capture` 1, `reg_wr_capture` 1, `reg_pready` 1, `reg_rdata` 32 | 79 | `presetn` |
| Register file: `CFG_HS_SETTLE` 8, `CFG_CLK_SETTLE` 8, `CFG_TINIT` 16, `CFG_HS_RX_TIMEOUT` 20, `CFG_ESC_TIMEOUT` 20, `CFG_EOT_SKIP` 6, `CFG_LANE` 12 | 90 | `presetn` |
| Register file: `STS_STICKY` flags | 25 | `presetn` |
| Per channel: synchronizer 2 + `reg_toggle_delay` 1 | 3 | clear of the channel |
| Per channel: `reg_cnt` | `PARA_CNT_WIDTH` | `presetn` |
| clr: core reset synchronizer 2, cl_enable synchronizer 2 | 4 | `presetn` and `phy_core_rst` / core clear |
| clr per lane: dl_enable synchronizer 2, `reg_lane_en` 1, lane reset synchronizer 2 | 5 | core clear |

Total: 194 + (6N + 1)(3 + W) + 4 + 5N, with N = `PARA_NUM_LANES`, W = `PARA_CNT_WIDTH`:
493 at N = 4, W = 8 (194 + 275 + 24); 286 at N = 2, W = 3; 231 at N = 1, W = 1. These are RTL
counts, not synthesis results. Synthesis is expected to remove constant or unread flip-flops of
the register file (in the default configuration at least `reg_slverr`, `reg_addr[1:0]` and
`reg_wdata[31:25]`, 10 bits; at fewer lanes also the flags and `CFG_LANE` bits of the absent
lanes).

## Lint, elaboration and rule check

Tool: VCS X-2025.06_Full64 (`work/rtl/vcs_version.txt`). Lint options
`-sverilog +lint=all,noVCDE -timescale=1ns/1ps -noIncrComp`; a probe module with a width mismatch
gave `Lint-[CAWM-L]`, so the option is active. VCS lint does not report unused declarations; they
were checked by reading (none).

`work/rtl/lint_summary.txt` (2026-12-01):

| Module | VCS exit | `Lint-[` | `Warning-[` | `Error-[` |
|---|---|---|---|---|
| `m_ftel_dphy_rx_cfg_status_evt` | 0 | 0 | 0 | 0 |
| `m_ftel_dphy_rx_cfg_status_clr` | 0 | 0 | 0 | 0 |
| `m_ftel_dphy_rx_cfg_status` | 0 | 0 | 0 | 0 |

No lint message remains, so none needs a waiver.

Elaboration of the top, default parameters (`make rtl-elab`): VCS exit 0, 0 `Error-[`, hierarchy
with 62 instances below the top in `work/rtl/elab_hierarchy.txt`.

Other parameter sets (`make rtl-elab-cfg`, `work/rtl/cfg_summary.txt`):

| Set | Parameters (N, W, SEL_W) | Expected | VCS exit | `Lint-[` | Result |
|---|---|---|---|---|---|
| N2_W3 | 2, 3, 1 | elaborates, lint clean | 0 | 0 | PASS |
| N1_W1 | 1, 1, 1 | elaborates, lint clean | 0 | 0 | PASS |
| BAD_N3 | 3, 8, 2 | `$fatal` PARA_NUM_LANES | 255 | 0 | PASS |
| BAD_W9 | 4, 9, 2 | `$fatal` PARA_CNT_WIDTH | 255 | 0 | PASS |
| BAD_SEL | 4, 8, 1 | `$fatal` PARA_LANE_SEL_W | 255 | 0 | PASS |

Rule check of the flow: `rule_check: 3 files, 0 findings`.

No simulation was run in this branch: functional checks belong to the verification branch.

## Departures from the rule file and notes

- HIE-02 (structural top): the top holds continuous assignments (address with bits 1:0 at 0,
  `prdata` mask of `CFG_LANE`, lane tie-offs, `cfg_lane_map`, `cfg_lane_pol`, counter field
  zero extension), because Part 4, sections 1 and 2 of the specification place the adaptation of
  the register file in the top. The top has no process.
- RST-04 and DFT: the port table of the specification has no DFT port, so the clears (outputs of
  reset synchronizers) are not controllable in test mode inside this block. Test control of these
  resets is left to the integration and the DFT flow of the IP.
- Logic on asynchronous reset inputs: the core clear takes `presetn` AND NOT `phy_core_rst`, and
  lane clear x takes the AND of the core clear and `reg_lane_en[x]`, as Part 4, section 4 asks.
  Both AND gates feed reset synchronizers only. The second AND cannot pulse High: `reg_lane_en`
  is reset by the core clear and rises at least 3 cycles after the core clear is released.
- Parameter checks use `$fatal` as an elaboration system task in generate blocks (IEEE 1800-2017,
  20.11), outside any macro, so that every flow fails at elaboration, as the specification asks.
  It is no testbench task (P14). Support by the synthesis tool is to be confirmed by the flows of
  the IP.
- The register file outputs `o_reg_rd_en`, `o_reg_rd_addr` and the 25 `o_sts_sticky_*` are left
  open: the specification does not use them (flags are read through `prdata`).
- `final_config.json` names a second lint rule (RULE-DELTA, departures RD-1 to RD-16 of a file of
  the IP); that file is outside the reading boundary of this branch. The RTL follows the rule file
  of the flow; the rule check of the flow reports 0 findings.

## Unresolved

Each item names the clause and the most literal reading implemented.

- U1. Cause of the core clear. Part 4, section 4 says the reset synchronizer "takes
  `phy_core_rst` inverted"; Part 4, section 1 says "every register of the block [is] reset by
  `presetn`". Implemented: the reset synchronizer of the core clear takes `presetn` AND NOT
  `phy_core_rst`, so both hold; the enable synchronizers, the lane registers and the lane
  clears follow through the core clear. Effect: after `presetn` rises with `phy_core_rst` Low,
  the core clear releases 2 cycles later and a lane clear about 7 cycles later; a source toggle
  at 1 is then counted once (REQ-441).
- U2. Bit of the flag in `pwdata` for the counter clear (Part 4, section 3). Implemented: the
  live `pwdata` input in the cycle where `o_reg_wr_en` is High (the first access cycle), as
  written; the register file clears the flag from its copy of `pwdata` taken in the setup
  cycle. The two are equal when `pwdata` is stable through the transfer, as APB requires.
- U3. Mask of `CFG_LANE` (Part 4, section 2, "when `paddr` ... is the offset of `CFG_LANE`").
  Implemented: on the live `paddr` in the cycle where `prdata` is sampled; correct when `paddr`
  is stable through the transfer, as APB requires.
- U4. DFT: see RST-04 above; the specification gives no test-mode control of the clears.

## Commands to reproduce

From the design root, under a login shell (one VCS job at a time):

```
bash -lc 'cd <design root> && make rtl-version'      # work/rtl/vcs_version.txt
bash -lc 'cd <design root> && make rtl-lint'         # work/rtl/lint_*.log, *.rc, lint_summary.txt
bash -lc 'cd <design root> && make rtl-elab'         # work/rtl/elab.log, elab.rc, elab_hierarchy.txt
bash -lc 'cd <design root> && make rtl-elab-cfg'     # work/rtl/cfg_*.log, *.rc, cfg_summary.txt
python3 -I $DPHY_RX_ROOT/verification/flow/rule_check.py <design root>
grep -nP '[\x{2013}\x{2014}]' src/rtl/* rtl.mk       # no output expected
```

`make -n <target>` prints every command. One module alone: `make rtl-lint-<module>`, for example
`make rtl-lint-m_ftel_dphy_rx_cfg_status_evt`.
