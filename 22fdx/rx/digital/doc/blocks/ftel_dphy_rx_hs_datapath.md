---
block: hs_datapath
block_no: 4
title: HS Receive Datapath
top_module: m_ftel_dphy_rx_hs_datapath
version: "0.2"
date: "2026-12-05"
has:
  function: ["4.6"]
  tables: []
  links_section: "5.4"
  pins: ["Table 5-8"]
  requirements: [Q5, Q7, Q8, C5, C6, C7, C8, C9, C11]
  decisions: [ADR-001, ADR-006, ADR-007, S4, S5, S12]
  parameters: [PARA_SYNC_SEARCH_BYTES, PARA_EOT_DELAY_BYTES]
  context: ["4.1", "4.2"]
  external:
    Table 5-1: "the PPI signals, the interface to the CSI-2 Rx controller, with the domain of each as the controller sees it; no port of this block connects to the PPI: its outputs reach it through Block No. 7"
    Table 5-2: "the AFE interface signals; no port of this block connects to the AFE"
    Table 5-4: "the ports of Block No. 8 besides the APB; this block drives `sts_errsoths_tgl`, `sts_errsotsynchs_tgl` and `sts_erreotsync_tgl` there"
    Table 6-3: "the codes of the lane FSM states; no port of this block carries an FSM state"
    "4.8": "the Deskew Controller, Block No. 5, of release R2; no part of this block"
    "5.3": "the configuration and status interface: the ports of Block No. 8, Tables 5-3 and 5-4"
    Figure 5-2: "HS receive with a SoT sync error at the PPI: one `errsotsynchs_x` pulse `PARA_SYNC_SEARCH_BYTES` byte clocks after the first non-zero word that follows the sync-search start, then no `rxsynchs_x` or `rxvalidhs_x` until the end of the burst; a burst that ends earlier without a lock has its pulse in the last cycle of `rxactivehs_x`"
    Figure 5-3: "deskew burst at the PPI: `rxskewcalhs_x` from the detection until about `eot_skip_bytes` byte clocks after `rxactivehs_x` falls, and no `rxvalidhs_x` or `rxsynchs_x`"
    Table 3-2: "the run-time timing fields of the IP; this block uses `eot_skip_bytes` at the port `cfg_eot_skip_bytes` (default 14, rate dependent, programmed with `hs_settle_cyc` by software through Block No. 8); `hs_settle_cyc` sets, in Block No. 3, when the sync-search start rises"
    Table 4-1: "the clocks of the IP (Part 6, §4.1); this block runs on `rxbyteclkhs`, line rate / 8, which runs only while the clock lane is in CL_HS_CLK"
    Table 4-2: "the clock-domain crossings of the IP (Part 6, §4.1); the sync-search start from Block No. 3 (`core_clk`) enters this block through a 2-flop level synchronizer; HS busy is synchronized into `core_clk` in Block No. 3; the status toggles are synchronized in Block No. 8; the timer values are quasi-static: software changes them only while the affected lanes are disabled"
    R1: "the first release of the IP, the one this block is made for: line rates of 80 to 1500 Mb/s, deskew bursts detected and flagged without calibration (Table 1-3, OPEN K1)"
    R2: "the second release of the IP, which adds the deskew calibration of Block No. 5; no part of this block"
    "4.3": "the AFE adapter, Block No. 1: it gives this block one word of the lane every byte clock, bit 0 received first, cut where the byte-clock divider happens to be and not where the bytes of the burst begin; the words of all lanes are cut at the same time; its HS path sets the word latency Λ = 2"
    "4.5": "Data Lane Control, Block No. 3: it raises the sync-search start in DL_HS_RX, at the end of `hs_settle_cyc` cycles of DL_HS_TERM, and lowers it on any exit from DL_HS_RX (LP-11, the HS RX timeout or a rising `forcerxmode_x`); with `PARA_STOP_DRAIN_EN` = 1 it holds `stopstate_x` Low while HS busy is High"
    "4.10": "Configuration & Status, Block No. 8: it counts each change of the three status toggles of this block as one SoT error, SoT sync error or EoT sync error; a disabled lane clears the three toggles to 0 through the reset of this block, and Block No. 8 does not count that clear"
    "5.2": "the AFE interface; the word latency Λ is the number of byte clocks from the last bit of a word at the line to that word in the HS path register of Block No. 1, the HS-RX delay of the AFE included"
rtl_in_place: [m_ftel_dphy_rx_hs_datapath, m_ftel_dphy_rx_eot, m_ftel_dphy_rx_sync_search]
reuse: [ftel_dphy_rx_config_pkg, ftel_dphy_rx_pkg, m_ftel_dphy_rx_sync]
clock: {port: i_byte_clk, signal: rxbyteclkhs, pin: byte_clk}
reset: {port: i_byte_rst_n, signal: byte_rst_n, pin: byte_rst_n}
---

# HS Receive Datapath: design of the block

## 1. Structure

- `m_ftel_dphy_rx_hs_datapath` is the block for one data lane (§4.6). Its ports are those of Table 5-8.
- `m_ftel_dphy_rx_sync_search` holds the sync search, the deskew-burst detection and the byte alignment,
  and `m_ftel_dphy_rx_eot` the delay line, the trailer removal and the outputs (§4.6); each is instantiated
  once in the block.
- `m_ftel_dphy_rx_sync` is the level synchronizer cell of the IP (§4.1), on the sync-search start.
- The RTL of the block exists and is verified as it is: no RTL is written for it. It reads the two packages
  of the IP, `ftel_dphy_rx_config_pkg` and `ftel_dphy_rx_pkg`, and the cells above, which are read-only files.

All the logic of the block runs on `rxbyteclkhs` and is reset by `byte_rst_n` (§4.2); the sync-search
start enters it through the level synchronizer.
