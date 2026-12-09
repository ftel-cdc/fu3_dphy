//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This RTL source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-09
// Module          : m_ftel_dphy_rx_top_clk_div
// Description     : Clock divider of the macro: core_clk = pll_clk / 2 from one flip-flop on
//                   pll_clk that inverts at every rising edge (50 % duty cycle). Its reset is rst_n
//                   through a reset synchronizer on pll_clk, so core_clk is Low while rst_n is Low
//                   and starts after the release of that synchronizer. Kept as its own hierarchy so
//                   that the generated clock of the constraint file has a stable pin.
// Parent          : m_ftel_dphy_rx_top_wrap
// HAS             : draft v0.5, §4.1, Table 4-1, §4.2, Table 5-1, Table B-1 (HAS of the macro)
// Clock domains   : pll (pll_clk)
// REQ-IDs         : none (the HAS of the macro gives no REQ-IDs)
// OPEN            : T1
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Draft against HAS of the macro v0.5; open items at their defaults.
//
// This section is not intended for routine updates or minor design changes.
// A new version is strictly reserved for major architectural shifts
// that require software modifications across different chip generations.
//------------------------------------------------------------------------------
`timescale 1ns/1ps
module m_ftel_dphy_rx_top_clk_div (
  // ---- clock / reset ----
  input  logic i_pll_clk,
  input  logic i_rst_n,
  // ---- data out: the divided clock ----
  output logic o_core_clk
);

  logic reg_core_clk;
  logic w_pll_rst_n;

  // HAS §4.1: core_clk is the divider flip-flop itself, no logic after it on the clock path.
  // SPEC-READ: "starts two pll_clk periods after the release": the flip-flop rises at the first
  // pll_clk rising edge after the reset synchronizer releases, which is the third pll_clk rising
  // edge after rst_n rises (the synchronizer has PARA_SYNC_STAGES = 2 flip-flops).
  assign o_core_clk = reg_core_clk;

  // HAS §4.1: one flip-flop on pll_clk that inverts at every rising edge; Low in reset.
  always_ff @(posedge i_pll_clk or negedge w_pll_rst_n) begin : p_div
    if (!w_pll_rst_n) begin
      reg_core_clk <= 1'b0;
    end else begin
      reg_core_clk <= ~reg_core_clk;
    end
  end

  // HAS §4.2: rst_n into pll_clk, asynchronous assertion, release on the second pll_clk edge.
  // SPEC-READ: the reset synchronizer of pll_clk (§4.2) sits inside the divider, the only user of
  // its reset; the wrapper holds the two others (core_clk, rxbyteclkhs).
  // CDC_CROSSING: async -> pll: rst_n (HAS §4.2)
  m_ftel_dphy_rx_rst_sync u_pll_rst_sync_0 (
    .i_clk           (i_pll_clk),
    .i_async_reset_n (i_rst_n),
    .o_sync_reset_n  (w_pll_rst_n)
  );

endmodule
