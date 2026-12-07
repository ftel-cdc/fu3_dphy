// Adapter of the unit cl_ctrl: the module cl_ctrl_dut of the contract shell (contract_if.sv) with the RTL top
// m_ftel_dphy_rx_cl_ctrl inside as u_rtl, verified in place (RULE_DELTA RD-20). The port names of the contract
// are those of the table "Ports of the block" (Part 3), so the adapter is wires only: every port connected by
// name, no logic and no delay. Two ports of the RTL are typed by its package: the line state goes in through a
// static cast of the 2-bit code to lp_state_t (all four codes are members), the FSM code comes out as its 4-bit
// value. Compiled with the RTL in Phase 5 only.
`timescale 1ns/1ps
module cl_ctrl_dut
  import ftel_dphy_rx_pkg::*;
(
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
  cl_state_t w_sts_state;

  m_ftel_dphy_rx_cl_ctrl u_rtl (
    .i_core_clk           (i_core_clk),
    .i_core_rst_n         (i_core_rst_n),
    .i_en                 (i_en),
    .i_init_done          (i_init_done),
    .i_lp_state           (lp_state_t'(i_lp_state)),
    .i_clk_active         (i_clk_active),
    .o_stopstate          (o_stopstate),
    .o_ulpsactivenot      (o_ulpsactivenot),
    .o_ulpsclknot         (o_ulpsclknot),
    .o_rxclkactivehs      (o_rxclkactivehs),
    .o_sts_state          (w_sts_state),
    .o_sts_abort_tgl      (o_sts_abort_tgl),
    .o_hs_en              (o_hs_en),
    .o_term_en            (o_term_en),
    .o_byteclk_en         (o_byteclk_en),
    .i_cfg_clk_settle_cyc (i_cfg_clk_settle_cyc)
  );

  assign o_sts_state = 4'(w_sts_state);
endmodule
