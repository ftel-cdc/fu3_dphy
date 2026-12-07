---
block: timing_init
block_no: 6
title: Timing and Init Control
top_module: m_ftel_dphy_rx_timing_init
version: "0.3"
date: "2026-12-07"
has:
  function: ["4.7", "4.2"]
  tables: []
  links_section: "5.4"
  pins: ["Table 5-9"]
  requirements: [Q6, C14, C15, C16]
  decisions: [K6, K8, K9]
  parameters: [PARA_NUM_LANES]
  context: ["4.1"]
  external:
    R1: "the first release of the IP, the one this block is made for"
    Table 5-1: "the PPI signals, the interface to the CSI-2 Rx controller, with the domain of each as the controller sees it; this block takes `core_clk`, `phy_core_rst`, `cl_enable`, `dl_enable_x` and `forcerxmode_x` from it"
    Table 5-2: "the AFE interface signals; this block takes the DDR clock `afe_cl_hs_clk` from it, for the reset synchronizer of the DDR-clock domain"
    Table 5-4: "the ports of Block No. 8 besides the APB; this block takes the six timing fields, `cfg_hs_settle_cyc` to `cfg_eot_skip_bytes`, from it and drives `sts_hs_rx_timeout_tgl` and `sts_esc_timeout_tgl` there"
    Table 5-6: "the ports of Block No. 2, Clock Lane Control; its `en` input is `cl_en` of this block, and a Low `en` holds the clock lane in CL_INIT from the next `core_clk` edge"
    Table 6-3: "the codes of the lane FSM states; this block reads the states of the data lanes at `dl_state` in these codes"
    "4.8": "the Deskew Controller, Block No. 5, of release R2; no part of this block"
    "5.3": "the configuration and status interface: the ports of Block No. 8, Tables 5-3 and 5-4"
    Figure 4-1: "the synchronizer cells of the IP, level, toggle and reset (Part 6, §4.1)"
    Table 3-2: "the run-time timing fields of the IP, all six at the port `cfg_timing`; this block uses `tinit_cyc` (default 20 000), `hs_rx_timeout_cyc` and `esc_timeout_cyc` (default 2^18 each) and gives `hs_settle_cyc`, `clk_settle_cyc` and `eot_skip_bytes` to Blocks No. 3, 2 and 4"
    Table 4-1: "the clocks of the IP (Part 6, §4.1); this block runs on `core_clk`, and its reset synchronizers of the DDR clock and of `rxbyteclkhs` on those clocks"
    Table 4-2: "the clock-domain crossings of the IP (Part 6, §4.1); `cl_enable`, `dl_enable_x` and `forcerxmode_x` are levels in `lite_aclk`, the register clock of the CSI-2 Rx controller, and cross into `core_clk` through 2-flop level synchronizers in this block; the timer values are quasi-static: software changes them only while the affected lanes are disabled"
    "4.3": "the AFE adapter, Block No. 1: it gives this block the filtered line states of the clock lane and of the data lanes"
    "4.6": "the HS receive datapath, Block No. 4, one per data lane: reset by `hs_rst_n` of this block"
    "4.10": "Configuration & Status, Block No. 8: it counts each change of the toggles `sts_hs_rx_timeout_tgl` and `sts_esc_timeout_tgl` as one HS RX timeout or escape timeout of the lane; `phy_core_rst` clears all the source toggles of the receiver core to 0, and Block No. 8 does not count that clear"
rtl_in_place: [m_ftel_dphy_rx_timing_init]
reuse: [ftel_dphy_rx_config_pkg, ftel_dphy_rx_pkg, m_ftel_dphy_rx_sync, m_ftel_dphy_rx_rst_sync]
clock: [{port: i_core_clk, signal: core_clk, pin: core_clk}, {port: i_ddr_clk, signal: afe_cl_hs_clk, pin: ddr_clk}, {port: i_byte_clk, signal: rxbyteclkhs, pin: byte_clk}]
reset: {port: i_phy_core_rst, signal: phy_core_rst, pin: phy_core_rst, level: high}
---

# Timing and Init Control: design of the block

## 1. Structure

- `m_ftel_dphy_rx_timing_init` is the block (§4.7). Its ports are those of Table 5-9.
- `m_ftel_dphy_rx_rst_sync` is the reset synchronizer cell of the IP (§4.2), one per clock domain and one
  per data lane for Block No. 4; `m_ftel_dphy_rx_sync` is the level synchronizer cell (§4.1), on the
  enables and `forcerxmode_x`.
- The RTL of the block exists and is verified as it is: no RTL is written for it. It reads the two packages
  of the IP, `ftel_dphy_rx_config_pkg` and `ftel_dphy_rx_pkg`, and the cells above, which are read-only files.

The block runs on `core_clk`, reset by its own reset synchronizer of `phy_core_rst` (§4.2); its reset
synchronizers of the DDR clock and of `rxbyteclkhs` run on those clocks.
