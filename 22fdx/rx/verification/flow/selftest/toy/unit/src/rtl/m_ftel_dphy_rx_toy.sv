/*
 * Project      : ftel_dphy_rx
 * Author       : Ho Khanh Linh
 * AI Flow      : in-house specification-driven RTL flow
 * AI Flow Page : verification/flow/RUNBOOK.md of 22fdx/rx
 * Date         : 2026-11-28
 * Description  : Top of the toy unit of the flow kit (verification/flow/selftest/toy_e2e.py),
 *                REQ-001 to REQ-005: the synchronizer cell of the IP on the enable, then the
 *                counter. Structural.
 */
`timescale 1ns/1ps

module m_ftel_dphy_rx_toy (
  input  wire        i_clk,
  input  wire        i_rst_n,
  input  wire        i_en,
  input  wire        i_clr,
  output logic [7:0] o_count,
  output logic       o_wrap
);

  logic w_en_sync;

  // Enable through two flip-flops of i_clk (REQ-002)
  m_ftel_dphy_rx_sync #(
    .PARA_LEVELS (2)
  ) u_ftel_dphy_rx_sync (
    .i_clk      (i_clk),
    .i_rstn     (i_rst_n),
    .i_data_in  (i_en),
    .o_data_out (w_en_sync)
  );

  // Counter (REQ-001 to REQ-005)
  m_ftel_dphy_rx_toy_cnt u_ftel_dphy_rx_toy_cnt (
    .i_clk   (i_clk),
    .i_rst_n (i_rst_n),
    .i_en    (w_en_sync),
    .i_clr   (i_clr),
    .o_count (o_count),
    .o_wrap  (o_wrap)
  );

endmodule
