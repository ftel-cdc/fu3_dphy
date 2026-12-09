// Scratch stub for VCS lint of the FTEL_SIGNOFF view only (LIB_PATH is not set on this machine):
// the ports of the clock-gating cell of the SoC library as the receiver core uses them.
`timescale 1ns/1ps
module m_ftel_lib_cg (
  input  logic i_clk,
  input  logic i_en,
  output logic o_clk
);
  logic reg_en_lat;
  always_latch begin : p_en_lat
    if (!i_clk) begin
      reg_en_lat <= i_en;
    end
  end
  assign o_clk = i_clk & reg_en_lat;
endmodule
