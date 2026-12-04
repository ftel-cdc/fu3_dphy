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
// Module          : m_ftel_dphy_rx_toy_cnt
// Description     : Counter of the toy unit verified in place
//                   (verification/flow/selftest/toy_e2e.py, RULE_DELTA RD-20), REQ-001 to
//                   REQ-005: count of the cycles with the enable High, clear first, wrap pulse
//                   after the largest count. Style of the core.
// Parent          : m_ftel_dphy_rx_toy
// Clock domains   : i_clk
//------------------------------------------------------------------------------
`timescale 1ns/1ps
module m_ftel_dphy_rx_toy_cnt
  import ftel_dphy_rx_config_pkg::*;
#(
  parameter int PARA_CNT_W = C_CNT_WIDTH
) (
  input  logic                  i_clk,
  input  logic                  i_rst_n,
  input  logic                  i_en,
  input  logic                  i_clr,
  output logic [PARA_CNT_W-1:0] o_count,
  output logic                  o_wrap
);

  logic [PARA_CNT_W-1:0] reg_count;
  logic                  reg_wrap;

  // Count and wrap (REQ-001 to REQ-004): the clear before the count; the wrap after a count
  // from the largest value only
  always_ff @(posedge i_clk or negedge i_rst_n) begin : p_count
    if (!i_rst_n) begin
      reg_count <= '0;
      reg_wrap  <= 1'b0;
    end else begin
      if (i_clr) begin
        reg_count <= '0;
      end else if (i_en) begin
        reg_count <= reg_count + 1'b1;
      end
      reg_wrap <= ~i_clr & i_en & (&reg_count);
    end
  end

  // Outputs (REQ-005): the flip-flops themselves
  assign o_count = reg_count;
  assign o_wrap  = reg_wrap;

endmodule
