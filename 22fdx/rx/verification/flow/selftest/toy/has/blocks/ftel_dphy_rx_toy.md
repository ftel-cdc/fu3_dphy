---
block: toy
block_no: 1
title: Toy counter
top_module: m_ftel_dphy_rx_toy
version: "0.1"
date: "2026-11-28"
has:
  function: ["4.1"]
  pins: ["Table 5-1"]
  requirements: [Q1, Q2, Q3, Q4, Q5]
  decisions: [T1]
  references: ["[1]"]
clock: {port: i_clk, signal: clk, pin: clk}
reset: {port: i_rst_n, signal: rst_n, pin: rst_n}
---

# Toy counter: design of the block

## 1. Structure

- `m_ftel_dphy_rx_toy` is structural. It holds the synchronizer cell `m_ftel_dphy_rx_sync` of the IP, with two
  levels, on `en`, and the counter `m_ftel_dphy_rx_toy_cnt`.
- `m_ftel_dphy_rx_toy_cnt` holds `count` and `wrap` in one `always_ff` block.
