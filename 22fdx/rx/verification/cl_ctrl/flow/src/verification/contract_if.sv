// Contract shell of the unit cl_ctrl (Clock Lane Control, Block No. 2): the ports of the table
// "Ports of the block" (Part 3 of spec/ftel_dphy_rx_cl_ctrl_spec.md) under the name cl_ctrl_dut,
// without logic; every output is tied to a constant (the reset values of reference_model.reset_values).
// It lets the checker and the bench compile before any RTL (make sva-compile, make tb-compile) and
// proves syntax and elaboration only, never behavior. The adapter of Phase 5 gives the same module
// with the RTL inside. Plain logic with the contract widths (interface_contract.signals); no package
// and no type of the IP. The module has no parameter (final_config.json: one configuration).
`timescale 1ns/1ps
module cl_ctrl_dut (
  input  logic       i_core_clk,
  input  logic       i_core_rst_n,
  input  logic       i_en,
  input  logic       i_init_done,
  input  logic [1:0] i_lp_state,
  input  logic       i_clk_active,
  output logic       o_stopstate,
  output logic       o_ulpsactivenot,
  output logic       o_ulpsclknot,
  output logic       o_rxclkactivehs,
  output logic [3:0] o_sts_state,
  output logic       o_sts_abort_tgl,
  output logic       o_hs_en,
  output logic       o_term_en,
  output logic       o_byteclk_en,
  input  logic [7:0] i_cfg_clk_settle_cyc
);
  assign o_stopstate     = 1'b0;
  assign o_ulpsactivenot = 1'b1;
  assign o_ulpsclknot    = 1'b1;
  assign o_rxclkactivehs = 1'b0;
  assign o_sts_state     = 4'd0;
  assign o_sts_abort_tgl = 1'b0;
  assign o_hs_en         = 1'b0;
  assign o_term_en       = 1'b0;
  assign o_byteclk_en    = 1'b0;
endmodule
