---
block: ppi_out
block_no: 7
title: PPI Output Stage
top_module: m_ftel_dphy_rx_ppi_out
version: "0.2"
date: "2026-12-05"
has:
  function: ["4.9"]
  tables: ["Table 5-1"]
  links_section: "5.4"
  pins: ["Table 5-10"]
  requirements: [C3, C12, C13]
  decisions: [K2]
  parameters: [PARA_NUM_LANES, PARA_DESER_RATIO]
  context: ["4.1", "4.2"]
  external:
    Table 4-2: "the clock-domain crossings of the IP (Part 6, §4.1); this block has no flip-flop: it gates the outputs of the `rxbyteclkhs` domain with the synchronized lane enables, combinationally"
    Table 5-2: "the AFE interface signals; no port of this block connects to the AFE"
    Table 5-4: "the ports of Block No. 8 besides the APB; no port of this block connects to Block No. 8"
    Table 6-3: "the codes of the lane FSM states; no port of this block carries an FSM state"
    "4.10": "Configuration & Status, Block No. 8: it turns each change of a status toggle into one event; no port of this block connects to it"
    "4.3": "the AFE adapter, Block No. 1: it maps the physical lanes of the AFE to the logical lanes, and gives this block `rxbyteclkhs` and `lp_sync`, the LP lines of each logical lane synchronized into `core_clk`"
    "4.8": "the Deskew Controller, Block No. 5, of release R2; no part of this block"
    "5.3": "the configuration and status interface: the ports of Block No. 8, Tables 5-3 and 5-4"
    Table 4-6: "the escape entry commands; the bits 0 to 3 of `rxtriggeresc_x` are Reset-Trigger, Unknown-3, Unknown-4 and Unknown-5"
    ADR-002: "the decision on LP and escape reception, A (decided): escape reception by oversampling in `core_clk`, so no logic inside the IP is clocked by `rxclkesc_x`"
    R1: "the first release of the IP, the one this block is made for: line rates of 80 to 1500 Mb/s, deskew bursts detected and flagged without calibration (Table 1-3, OPEN K1)"
    "4.7": "Timing & Init Control, Block No. 6: it synchronizes `cl_enable` and `dl_enable_x` into `cl_en` and `dl_en` of this block and makes `init_done`"
    "5.1": "the PPI; Table 5-1 lists its signals with their inactive values"
rtl_in_place: [m_ftel_dphy_rx_ppi_out]
reuse: [ftel_dphy_rx_config_pkg, ftel_dphy_rx_pkg]
clock: []
reset: []
---

# PPI Output Stage: design of the block

## 1. Structure

- `m_ftel_dphy_rx_ppi_out` is the block (§4.9). Its ports are those of Table 5-10.
- The block has no flip-flop and no clock: every output is a combinational function of its inputs.
- The RTL of the block exists and is verified as it is: no RTL is written for it. It reads the two packages
  of the IP, `ftel_dphy_rx_config_pkg` and `ftel_dphy_rx_pkg`, which are read-only files.
