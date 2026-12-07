---
block: cfg_status
block_no: 8
title: Configuration and Status
top_module: m_ftel_dphy_rx_cfg_status
version: "0.2"
date: "2026-12-07"
has:
  function: ["4.10", "5.3", "6"]
  pins: ["Table 5-3", "Table 5-4"]
  pin_prefix: {"Table 5-3": apb}
  decisions: ["K3 / ADR-005"]
  parameters: [PARA_NUM_LANES, PARA_CNT_WIDTH, PARA_LANE_SEL_W]
  context: ["4.1", "4.2"]
  external:
    ADR-005: "the decision on the configuration path, option B (decided): Block No. 8 is an APB subordinate of this IP outside the wrapper; the row K3 / ADR-005 of Table 9-1 in Part 5"
    R1: "the first release of the IP, the one this block is made for"
    "4.4": "Clock Lane Control, Block No. 2: it defines the aborted HS request of the clock lane (CL_HS_RQST left on LP-10), the event that `sts_cl_abort_tgl` reports; an HS request ended by LP-11 and an aborted ULPS entry are not counted"
    R2: "the second release of the IP, which adds the deskew calibration; no part of this block"
    Table 3-2: "the run-time timing fields of the receiver core with the basis of their defaults; their offsets, widths and reset values in this block are those of Table 6-1 and Table 6-2"
    Table 4-4: "the states of the clock-lane FSM of the receiver core; this block only reads their codes (Table 6-3)"
    Table 4-5: "the states of the data-lane FSM of the receiver core; this block only reads their codes (Table 6-3)"
    "4.3": "the AFE adapter of the receiver core, which applies the lane map and the lane polarity; this block only holds them"
reuse: [m_ftel_dphy_rx_sync, m_ftel_dphy_rx_rst_sync]
given: [m_ftel_dphy_rx_csr_sync, m_ftel_dphy_rx_csr]
clock: {port: i_clk_apb, signal: pclk, pin: pclk}
reset: {port: i_rst_n_apb, signal: presetn, pin: presetn}
---

# Configuration and Status: design of the block

## 1. Structure

- `m_ftel_dphy_rx_cfg_status` is the top. It holds the register file, the adaptation of the register file to
  this block (section 2), the clears (section 4) and one event channel per status event (section 3).
- `m_ftel_dphy_rx_csr` is the register file, generated from the register map of chapter 6 together with
  `m_ftel_dphy_rx_csr_sync`. Both are read-only files whose header says "GENERATED": they are instantiated as
  they are and never edited or copied. The register file holds the registers and fields of Table 6-1 and
  Table 6-2 for 4 lanes and 8-bit counter fields, and makes the APB access of §5.3.
- `m_ftel_dphy_rx_cfg_status_evt` is one event channel: the destination half of the toggle synchronizer of
  one status event, its counter and the set of its sticky flag (section 3). It is instantiated once per
  event in generate loops.
- `m_ftel_dphy_rx_cfg_status_clr` makes the clears of the destination halves (section 4).
- The synchronizer cells of the IP are read-only files as well: `m_ftel_dphy_rx_sync` (level synchronizer,
  parameter `PARA_LEVELS`, 2 here) and `m_ftel_dphy_rx_rst_sync` (reset synchronizer: asserted at once,
  released on the second clock edge). They are the cells of §4.1 and §4.2.

All the logic of the block runs on `pclk`, which is `core_clk`. The register file and every register of the
block are reset by `presetn`; the destination halves are reset as well by their clear (section 4). A source
toggle that is 1 when `presetn` is released with `phy_core_rst` Low is therefore counted once; when
`phy_core_rst` is High at the release of `presetn`, the destination halves stay cleared and the toggles are
0, so nothing is counted (§4.10).

## 2. Use of the register file

The register file is generated for the largest configuration. The top adapts it to the parameters and to
the APB of Table 5-3:

| Port of the register file | Connection |
|---|---|
| `i_clk_apb`, `i_clk_reg` | `pclk` |
| `i_rst_n_apb`, `i_rst_n_reg` | `presetn` |
| parameter `PARA_ASYNCHRONOUS` | 0: one clock, so `m_ftel_dphy_rx_csr_sync` adds no stage |
| `i_apb_paddr` | `paddr` with bits 1:0 forced to 0, so that bits 1:0 are ignored (§5.3) |
| `i_apb_pstrb` | all ones: every write writes the 32 bits |
| `i_apb_pprot`, `i_protect_en`, `i_slverr_en` | 0: no protection check and no error response, so `pslverr` stays Low |
| `i_apb_psel`, `i_apb_penable`, `i_apb_pwrite`, `i_apb_pwdata`, `o_apb_pready` | the APB signals of the same names |
| `o_apb_prdata` | `prdata`, with the lane bits masked as below |
| `o_reg_wr_en`, `o_reg_wr_addr` | the write event of a sticky flag clear (section 3) |
| `o_reg_rd_en`, `o_reg_rd_addr` | not used |

The lane count `PARA_NUM_LANES` (1, 2 or 4) and the counter width `PARA_CNT_WIDTH` (1 to 8) are applied
around the register file, so that chapter 6 holds:

- Inputs of the register file for lanes at or above `PARA_NUM_LANES` are 0: the lane fields of `STS_STATE`,
  the sticky flags of those lanes (never set) and their counters. They therefore read 0, and a write of 1
  to such a flag changes nothing.
- The read-write lane fields of `CFG_LANE` are stored for 4 lanes. When `paddr` (bits 1:0 ignored) is the
  offset of `CFG_LANE`, `prdata` shows only the bits that chapter 6 keeps: of `lane_map` field x the low
  log2(`PARA_NUM_LANES`) bits for x below `PARA_NUM_LANES`, of `lane_pol` the low `PARA_NUM_LANES` bits;
  every other bit reads 0. The reset values of chapter 6 for 2 and 1 lanes follow from this mask.
- `cfg_lane_map` field x is the low `PARA_LANE_SEL_W` bits of `lane_map` field x, with the bits that chapter
  6 does not keep at 0; at 1 lane it is 0. `cfg_lane_pol` is the low `PARA_NUM_LANES` bits of `lane_pol`.
  The other `cfg_*` outputs are the fields of the same names.
- `PARA_LANE_SEL_W` must equal 1 when `PARA_NUM_LANES` is 1 or 2 and 2 when it is 4; elaboration fails
  otherwise. Elaboration also fails for a `PARA_NUM_LANES` other than 1, 2 or 4 and for a `PARA_CNT_WIDTH`
  outside 1 to 8.
- A counter of `PARA_CNT_WIDTH` bits enters its 8-bit counter field at the low bits; the other bits are 0.

## 3. Status events

There are 6 × `PARA_NUM_LANES` + 1 event channels:

| Status toggle | Sticky flag (`STS_STICKY`) | Counter | Clear of the destination half |
|---|---|---|---|
| `sts_errsoths_tgl` bit x | `errsoths` bit x | `CNT_ERRSOTHS` `cnt_x` | lane clear x |
| `sts_errsotsynchs_tgl` bit x | `errsotsynchs` bit x | `CNT_ERRSOTSYNCHS` `cnt_x` | lane clear x |
| `sts_erreotsync_tgl` bit x | `erreotsync` bit x | `CNT_ERREOTSYNC` `cnt_x` | lane clear x |
| `sts_hs_rx_timeout_tgl` bit x | `hs_rx_timeout` bit x | `CNT_HS_RX_TIMEOUT` `cnt_x` | core clear |
| `sts_erresc_tgl` bit x | `erresc` bit x | `CNT_ERRESC` `cnt_x` | core clear |
| `sts_esc_timeout_tgl` bit x | `esc_timeout` bit x | `CNT_ESC_TIMEOUT` `cnt_x` | core clear |
| `sts_cl_abort_tgl` | `cl_abort` | `CNT_CL_ABORT` `cnt` | core clear |

Each channel:

- **Destination half.** The status toggle passes a `m_ftel_dphy_rx_sync` of 2 levels; one more register
  holds the synchronized level of the previous cycle, and their XOR is the event, one `pclk` cycle per
  change of the toggle (§4.1). The synchronizer and this register are cleared to 0 while the clear of the
  channel is active, so a source toggle cleared to 0 at the same time is never taken for an event (§4.10).
- **Sticky flag.** In the cycle of the event, the channel sets its flag through the hardware write of that
  flag bit of the register file (`i_hw_we_*` and `i_hw_wdata_*` both 1). In the register file a hardware
  write of a flag bit wins over a write of 1 to the same bit in the same cycle, which is the rule of §4.10.
- **Counter.** `PARA_CNT_WIDTH` bits, reset 0 by `presetn`, plus one per event, saturating at all ones. The
  counter is cleared in the cycle where `o_reg_wr_en` is High, `o_reg_wr_addr` is the offset of
  `STS_STICKY` and the bit of its flag in `pwdata` is 1. `o_reg_wr_en` is High in the cycle where the write
  updates the flag, the end of the first access cycle (§5.3), so the flag and the counter are cleared at
  the same edge. An event in that cycle makes the counter 1.
- A clear of the destination half leaves the flag and the counter as they are (§4.10).

## 4. Clears of the destination halves

`m_ftel_dphy_rx_cfg_status_clr` makes, from `phy_core_rst`, `cl_enable` and `dl_enable`, one core clear
and one lane clear per lane, each active Low and each the output of a `m_ftel_dphy_rx_rst_sync` in `pclk`:

- **Core clear.** The reset synchronizer takes `phy_core_rst` inverted: the clear is asserted at once when
  `phy_core_rst` rises and released on the second `pclk` edge after it falls.
- **Enables.** `cl_enable` and each bit of `dl_enable` pass a `m_ftel_dphy_rx_sync` of 2 levels; a register
  per lane holds the AND of the synchronized `dl_enable` bit x and the synchronized `cl_enable`. The
  synchronizers and these registers are reset by the core clear. This is the structure that clears Block
  No. 4 of the lane in the receiver core, so the lane clear starts in the same `pclk` cycle as the clear
  of the source toggles of the lane (§4.10).
- **Lane clear x.** The reset synchronizer takes the AND of the core clear and the register of lane x:
  the clear is asserted at once while `phy_core_rst` is High or the lane is disabled, and released on the
  second `pclk` edge after both end.

`phy_core_rst`, `cl_enable` and `dl_enable` change at any time and enter only through these cells.
