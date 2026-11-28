// Adapter of the toy unit (verification/flow/selftest/toy_e2e.py): the module toy_dut of the contract shell,
// with the RTL m_ftel_dphy_rx_toy inside; port names equal, so the adapter is wires only.
`timescale 1ns/1ps
module toy_dut (
  input  logic       i_clk,
  input  logic       i_rst_n,
  input  logic       i_en,
  input  logic       i_clr,
  output logic [7:0] o_count,
  output logic       o_wrap
);
  m_ftel_dphy_rx_toy u_rtl (
    .i_clk   (i_clk),
    .i_rst_n (i_rst_n),
    .i_en    (i_en),
    .i_clr   (i_clr),
    .o_count (o_count),
    .o_wrap  (o_wrap)
  );
endmodule
