//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This RTL source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-04
// Module          : m_ftel_dphy_rx_toy
// Description     : Top of the toy unit verified in place (verification/flow/selftest/toy_e2e.py,
//                   RULE_DELTA RD-20), REQ-001 to REQ-005: the toy of selftest/toy/unit/ in the
//                   style of the core (packages, typed parameters, sensitivity with or); the
//                   same ports and the same behaviour.
// Clock domains   : i_clk
//------------------------------------------------------------------------------
`timescale 1ns/1ps
module m_ftel_dphy_rx_toy
  import ftel_dphy_rx_pkg::*;
  import ftel_dphy_rx_config_pkg::*;
(
  input  logic                   i_clk,
  input  logic                   i_rst_n,
  input  logic                   i_en,
  input  logic                   i_clr,
  output logic [C_CNT_WIDTH-1:0] o_count,
  output logic                   o_wrap
);

  logic w_en_sync;

  // Enable through two flip-flops of i_clk (REQ-002)
  m_ftel_dphy_rx_sync #(
    .PARA_LEVELS (C_SYNC_LEVELS)
  ) u_sync_en (
    .i_clk      (i_clk),
    .i_rstn     (i_rst_n),
    .i_data_in  (i_en),
    .o_data_out (w_en_sync)
  );

  // Counter (REQ-001 to REQ-005)
  m_ftel_dphy_rx_toy_cnt #(
    .PARA_CNT_W (C_CNT_WIDTH)
  ) u_cnt (
    .i_clk   (i_clk),
    .i_rst_n (i_rst_n),
    .i_en    (w_en_sync),
    .i_clr   (i_clr),
    .o_count (o_count),
    .o_wrap  (o_wrap)
  );

endmodule
