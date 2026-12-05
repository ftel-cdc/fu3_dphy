---
block: afe_adapter
block_no: 1
title: AFE Adapter
top_module: m_ftel_dphy_rx_afe_adapter
version: "0.2"
date: "2026-12-05"
has:
  function: ["4.3", "5.2"]
  tables: []
  links_section: "5.4"
  pins: ["Table 5-5"]
  requirements: [C3]
  decisions: [ADR-001, ADR-004, ADR-007, S9]
  parameters: [PARA_NUM_LANES, PARA_DESER_RATIO, PARA_LP_SYNC_STAGES, PARA_LP_FILTER_CYC, PARA_DLY_TAP_WIDTH, PARA_LANE_SEL_W]
  context: ["4.1", "4.2"]
  external:
    R1: "the first release of the IP, the one this block is made for"
    Table 5-1: "the PPI signals, the interface to the CSI-2 Rx controller, with the domain of each as the controller sees it; this block takes `core_clk` from it"
    Table 5-4: "the ports of Block No. 8 besides the APB; this block takes the lane map `cfg_lane_map` and the lane polarity `cfg_lane_pol` from it"
    Table 6-3: "the codes of the lane FSM states; no port of this block carries an FSM state"
    "4.10": "Configuration & Status, Block No. 8: it holds the lane map and the lane polarity that this block applies; no status toggle of this block goes to it"
    "5.3": "the configuration and status interface: the ports of Block No. 8, Tables 5-3 and 5-4"
    Figure 5-1: "HS receive at the PPI: the outputs of Block No. 4, which follow the line by `PARA_EOT_DELAY_BYTES` byte clocks; no part of this block"
    Table 4-1: "the clocks of the IP (Part 6, §4.1); this block runs on `core_clk`, the DDR clock and `rxbyteclkhs`"
    Table 4-2: "the clock-domain crossings of the IP (Part 6, §4.1); for this block: the LP-RX inputs into `core_clk`, the HS bits into the DDR clock, the words from the DDR clock into `rxbyteclkhs`, the clock-activity toggles into `core_clk`, the byte-clock enable into the DDR clock, and the lane map and polarity, which are quasi-static: software changes them only while the affected lanes are disabled"
    Table 4-4: "the clock-lane FSM of Block No. 2: its byte-clock enable is High in CL_HS_CLK, and its `cl_hs_en` and `cl_term_en` are the requests of the clock lane"
    R2: "the second release of the IP, which adds the deskew calibration of Block No. 5; no part of this block"
    "4.5": "Data Lane Control, Block No. 3: `term_en_x` is 1 in DL_HS_PRPR, DL_HS_TERM and DL_HS_RX, `hs_en_x` in DL_HS_TERM and DL_HS_RX; both are registers"
    "4.6": "the HS receive datapath, Block No. 4: it finds the byte boundary in the words of this block"
    "4.8": "the deskew controller, Block No. 5 (R2): it drives the delay taps; with `PARA_DESKEW_EN` = 0 it is absent and the taps are held at their reset value"
    "4.9": "the PPI output stage, Block No. 7: it makes `rxclkesc_x` as the XOR of the synchronized LP lines of the lane"
rtl_in_place: [m_ftel_dphy_rx_afe_adapter, m_ftel_dphy_rx_byte_clk, m_ftel_dphy_rx_clk_act, m_ftel_dphy_rx_hs_deser, m_ftel_dphy_rx_lp_filter]
reuse: [ftel_dphy_rx_config_pkg, ftel_dphy_rx_pkg, m_ftel_dphy_rx_sync, m_ftel_dphy_rx_rst_sync, m_ftel_dphy_rx_cg, m_ftel_dphy_rx_clk_inv]
clock: [{port: i_core_clk, signal: core_clk, pin: core_clk}, {port: i_ddr_clk, signal: afe_cl_hs_clk, pin: ddr_clk}, {port: i_byte_clk, signal: rxbyteclkhs, pin: byte_clk}]
reset: [{port: i_core_rst_n, signal: core_rst_n, pin: core_rst_n}, {port: i_ddr_rst_n, signal: ddr_rst_n, pin: ddr_rst_n}]
---

# AFE Adapter: design of the block

## 1. Structure

- `m_ftel_dphy_rx_afe_adapter` is the block (§4.3). Its ports are those of Table 5-5.
- `m_ftel_dphy_rx_lp_filter` is the glitch filter of the LP path, `m_ftel_dphy_rx_hs_deser` the HS
  deserializer of one physical data lane, `m_ftel_dphy_rx_byte_clk` the byte-clock divider with its clock
  gate, and `m_ftel_dphy_rx_clk_act` the clock-activity detection (§4.3).
- Cells of the IP: `m_ftel_dphy_rx_sync` (level synchronizer, §4.1), `m_ftel_dphy_rx_rst_sync` (reset
  synchronizer, §4.2), `m_ftel_dphy_rx_cg` (clock gate) and `m_ftel_dphy_rx_clk_inv` (clock inverter).
- The RTL of the block exists and is verified as it is: no RTL is written for it. It reads the two packages
  of the IP, `ftel_dphy_rx_config_pkg` and `ftel_dphy_rx_pkg`, and the cells above, which are read-only files.

The block runs on three clocks (Table 2-2): `core_clk` for the LP path and the clock activity, the DDR
clock for the samplers, the deserializer, the byte-clock divider and the clock-activity toggles, and
`rxbyteclkhs` for the HS path (§4.3).
