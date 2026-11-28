/*
 * Project      : ftel_dphy_rx
 * Author       : Ho Khanh Linh
 * AI Flow      : in-house specification-driven RTL flow
 * AI Flow Page : verification/flow/RUNBOOK.md of 22fdx/rx
 * Date         : 2026-11-28
 * Description  : Counter of the toy unit of the flow kit (verification/flow/selftest/toy_e2e.py),
 *                REQ-001 to REQ-005: count of the cycles with the enable High, clear first, wrap
 *                pulse after 255.
 */
`timescale 1ns/1ps

module m_ftel_dphy_rx_toy_cnt (
  input  wire        i_clk,
  input  wire        i_rst_n,
  input  wire        i_en,
  input  wire        i_clr,
  output logic [7:0] o_count,
  output logic       o_wrap
);

  logic [7:0] reg_count;
  logic       reg_wrap;

  // Count and wrap (REQ-001 to REQ-004): the clear before the count; the wrap after a count
  // from 255 only
  always_ff @(posedge i_clk, negedge i_rst_n) begin : p_ff_count
    if (!i_rst_n) begin
      reg_count <= 8'd0;
      reg_wrap  <= 1'b0;
    end else begin
      if (i_clr) begin
        reg_count <= 8'd0;
      end else if (i_en) begin
        reg_count <= reg_count + 8'd1;
      end
      reg_wrap <= ~i_clr & i_en & (&reg_count);
    end
  end

  // Outputs (REQ-005): the flip-flops themselves
  assign o_count = reg_count;
  assign o_wrap  = reg_wrap;

endmodule
