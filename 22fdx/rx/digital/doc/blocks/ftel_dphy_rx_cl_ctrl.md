---
block: cl_ctrl
block_no: 2
title: Clock Lane Control
top_module: m_ftel_dphy_rx_cl_ctrl
version: "0.2"
date: "2026-12-05"
has:
  function: ["4.4"]
  tables: ["Table 6-3"]
  links_section: "5.4"
  pins: ["Table 5-6"]
  requirements: [Q2, Q3, C5]
  context: ["4.1", "4.2"]
  external:
    R1: "the first release of the IP, the one this block is made for"
    Table 5-1: "the PPI signals, the interface to the CSI-2 Rx controller, with the domain of each as the controller sees it; this block takes `core_clk` from it"
    Table 5-2: "the AFE interface signals; no port of this block connects to the AFE"
    Table 5-4: "the ports of Block No. 8 besides the APB; this block drives `sts_cl_state` and `sts_cl_abort_tgl` there"
    "4.8": "the Deskew Controller, Block No. 5, of release R2; no part of this block"
    "5.3": "the configuration and status interface: the ports of Block No. 8, Tables 5-3 and 5-4"
    Table 3-2: "the run-time timing fields of the IP; this block uses `clk_settle_cyc`, which reaches it at the port `cfg_clk_settle_cyc` (default 33, programmed by software through Block No. 8)"
    Table 4-1: "the clocks of the IP (Part 6, §4.1); this block runs on `core_clk`"
    Table 4-2: "the clock-domain crossings of the IP (Part 6, §4.1); the byte-clock enable of this block crosses into the DDR clock in Block No. 1, and the timer values from Block No. 8 are quasi-static: software changes them only while the affected lanes are disabled"
    Table 4-5: "the data-lane FSM of Block No. 3, not part of this block; Table 6-3 also gives its codes"
    Figure 5-7: "the clock lane at the PPI: HS clock start and stop, and clock-lane ULPS, as Table 4-4 and §4.3 describe them"
    "4.3": "the AFE adapter, Block No. 1: it gives this block the filtered line state of the clock lane and the clock activity, which is active while one of two toggles of the DDR clock changed within the last 8 `core_clk` cycles and inactive otherwise, so that `cl_rxclkactivehs` falls at most 60 ns after the last clock edge; the byte-clock enable of this block opens the clock gate of `rxbyteclkhs` there, which starts within about one byte clock after `cl_rxclkactivehs` rises"
    "4.7": "Timing & Init Control, Block No. 6: it synchronizes `cl_enable` into `en`, and reports at `init_done` that the clock lane has observed LP-11 for `tinit_cyc` after the release of `phy_core_rst`, the enable, or both"
    "4.10": "Configuration & Status, Block No. 8: it reads the state of the FSM at `sts_state` without a synchronizer, and counts each change of the toggle `sts_abort_tgl` as one aborted clock-lane request"
    "5.1": "the PPI; the inactive values of the clock-lane outputs are 0 for `cl_stopstate` and `cl_rxclkactivehs`, and 1 for `cl_ulpsactivenot` and `cl_ulpsclknot`"
rtl_in_place: [m_ftel_dphy_rx_cl_ctrl]
reuse: [ftel_dphy_rx_config_pkg, ftel_dphy_rx_pkg]
clock: {port: i_core_clk, signal: core_clk, pin: core_clk}
reset: {port: i_core_rst_n, signal: core_rst_n, pin: core_rst_n}
---

# Clock Lane Control: design of the block

## 1. Structure

- `m_ftel_dphy_rx_cl_ctrl` is the block: the clock-lane FSM of Table 4-4 with its settle counter (§4.4).
  Its ports are those of Table 5-6.
- The RTL of the block exists and is verified as it is: no RTL is written for it. It reads the two packages
  of the IP, `ftel_dphy_rx_config_pkg` and `ftel_dphy_rx_pkg`, which are read-only files.

All the logic of the block runs on `core_clk` and is reset by `core_rst_n` (§4.2).
