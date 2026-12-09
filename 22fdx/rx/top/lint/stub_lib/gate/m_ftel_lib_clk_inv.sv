// Scratch stub for VCS lint of the FTEL_SIGNOFF view only (LIB_PATH is not set on this machine):
// the ports of the clock inverter cell of the SoC library as the receiver core uses them.
`timescale 1ns/1ps
module m_ftel_lib_clk_inv (
  input  logic i_in,
  output logic o_out
);
  assign o_out = ~i_in;
endmodule
