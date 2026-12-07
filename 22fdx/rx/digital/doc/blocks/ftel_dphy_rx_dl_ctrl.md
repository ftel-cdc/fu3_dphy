---
block: dl_ctrl
block_no: 3
title: Data Lane Control
top_module: m_ftel_dphy_rx_dl_ctrl
version: "0.3"
date: "2026-12-07"
has:
  function: ["4.5", "4.7"]
  tables: ["Table 6-3"]
  links_section: "5.4"
  pins: ["Table 5-7"]
  requirements: [Q2, Q4, Q7, Q8, Q9, C9, C11, C12, C13, C14, C16]
  decisions: [ADR-006, ADR-007, T1, K2, K6, K9, S12]
  parameters: [PARA_STOP_DRAIN_EN]
  context: ["4.1", "4.2"]
  external:
    Table 5-1: "the PPI signals, the interface to the CSI-2 Rx controller, with the domain of each as the controller sees it; this block takes `core_clk` from it"
    Table 5-2: "the AFE interface signals; no port of this block connects to the AFE"
    Table 5-4: "the ports of Block No. 8 besides the APB; this block drives `sts_dl_state` and `sts_erresc_tgl` there"
    "4.8": "the Deskew Controller, Block No. 5, of release R2; no part of this block"
    "5.3": "the configuration and status interface: the ports of Block No. 8, Tables 5-3 and 5-4"
    Table 5-9: "the ports of Block No. 6, Timing & Init Control; those connected to this block are in Table 5-7"
    Table 1-3: "the release plan of the IP: R1 covers 80 to 1500 Mb/s, R2 80 to 1792 Mb/s (OPEN K1)"
    Table 3-2: "the run-time timing fields of the IP; this block uses `hs_settle_cyc` at the port `cfg_hs_settle_cyc` (default 19, rate dependent, programmed by software through Block No. 8); Block No. 6 uses `tinit_cyc`, `hs_rx_timeout_cyc` and `esc_timeout_cyc` for the inputs `init_done`, `hs_rx_timeout` and `esc_timeout` of this block"
    Table 4-1: "the clocks of the IP (Part 6, §4.1); this block runs on `core_clk`"
    Table 4-2: "the clock-domain crossings of the IP (Part 6, §4.1); HS busy from Block No. 4 (`rxbyteclkhs`) enters this block through a 2-flop level synchronizer and is used only with `PARA_STOP_DRAIN_EN` = 1; the sync-search start crosses into `rxbyteclkhs` in Block No. 4; the timer values are quasi-static: software changes them only while the affected lanes are disabled"
    Table 4-4: "the clock-lane FSM of Block No. 2, no part of this block; Table 6-3 also gives its codes"
    R1: "the first release of the IP, the one this block is made for: line rates of 80 to 1500 Mb/s, deskew bursts detected and flagged without calibration (Table 1-3, OPEN K1)"
    "4.3": "the AFE adapter, Block No. 1: it gives this block the filtered line state of its lane, which follows a change at the LP-RX output after the LP detection latency, 20-25 ns with the defaults, and passes `hs_en` and `term_en` of this block to the AFE without a further register"
    "4.6": "the HS receive datapath, Block No. 4: it starts the sync search on the rise of the synchronized sync-search start, holds its fall for three byte clocks, takes the held fall as the EoT request and completes the EoT on its own; its HS busy is High while the held sync-search start is High or an entry with the active or the skew-calibration flag is in its delay line"
    "4.10": "Configuration & Status, Block No. 8: it reads the state of the lane FSM at `sts_state` without a synchronizer and counts each change of the toggle `sts_erresc_tgl` as one escape error"
rtl_in_place: [m_ftel_dphy_rx_dl_ctrl, m_ftel_dphy_rx_esc_decoder]
reuse: [ftel_dphy_rx_config_pkg, ftel_dphy_rx_pkg, m_ftel_dphy_rx_sync]
clock: {port: i_core_clk, signal: core_clk, pin: core_clk}
reset: {port: i_core_rst_n, signal: core_rst_n, pin: core_rst_n}
---

# Data Lane Control: design of the block

## 1. Structure

- `m_ftel_dphy_rx_dl_ctrl` is the block for one data lane: the lane FSM of Table 4-5, its settle counter,
  the line-state change detector, the level synchronizer of HS busy and the output registers (§4.5). Its
  ports are those of Table 5-7.
- `m_ftel_dphy_rx_esc_decoder` is the escape decoder of §4.5, instantiated once in the block.
- `m_ftel_dphy_rx_sync` is the level synchronizer cell of the IP (§4.1), on HS busy.
- The RTL of the block exists and is verified as it is: no RTL is written for it. It reads the two packages
  of the IP, `ftel_dphy_rx_config_pkg` and `ftel_dphy_rx_pkg`, and the cells above, which are read-only files.

All the logic of the block runs on `core_clk` and is reset by `core_rst_n` (§4.2); HS busy enters it
through the level synchronizer.
