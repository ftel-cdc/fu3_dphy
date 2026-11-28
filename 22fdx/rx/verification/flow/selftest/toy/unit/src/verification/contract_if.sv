// Contract shell of the toy unit (verification/flow/selftest/toy_e2e.py): the ports of m_ftel_dphy_rx_toy
// under the name toy_dut, without logic, so that the checker and the bench compile before any RTL
// (make sva-compile, make tb-compile). dut_adapter.sv gives the same module with the RTL inside.
`timescale 1ns/1ps
module toy_dut (
  input  logic       i_clk,
  input  logic       i_rst_n,
  input  logic       i_en,
  input  logic       i_clr,
  output logic [7:0] o_count,
  output logic       o_wrap
);
  assign o_count = 8'd0;
  assign o_wrap  = 1'b0;
endmodule
