//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-01
// Description     : Side B of the differential testbench for the controls of S5 (rule Q5): the unit itself
//                   (negative control, HC_B_TOP undefined: m_ftel_dphy_rx_cfg_status) or a mutant copy that
//                   prep.py mutants renames m_mut_dphy_rx_cfg_status* (positive control,
//                   +define+HC_B_TOP=m_mut_dphy_rx_cfg_status). Wires only.
//------------------------------------------------------------------------------
`timescale 1ns/1ps
`ifndef HC_B_TOP
`define HC_B_TOP m_ftel_dphy_rx_cfg_status
`endif

module hc_b_dut #(
  parameter int PARA_NUM_LANES  = 4,
  parameter int PARA_CNT_WIDTH  = 8,
  parameter int PARA_LANE_SEL_W = 2
) (
  input  logic                                      i_clk_apb,
  input  logic                                      i_rst_n_apb,
  input  logic                                      i_apb_psel,
  input  logic                                      i_apb_penable,
  input  logic                                      i_apb_pwrite,
  input  logic [6:0]                                i_apb_paddr,
  input  logic [31:0]                               i_apb_pwdata,
  output logic [31:0]                               o_apb_prdata,
  output logic                                      o_apb_pready,
  output logic                                      o_apb_pslverr,
  output logic [7:0]                                o_cfg_hs_settle_cyc,
  output logic [7:0]                                o_cfg_clk_settle_cyc,
  output logic [15:0]                               o_cfg_tinit_cyc,
  output logic [19:0]                               o_cfg_hs_rx_timeout_cyc,
  output logic [19:0]                               o_cfg_esc_timeout_cyc,
  output logic [5:0]                                o_cfg_eot_skip_bytes,
  output logic [PARA_NUM_LANES*PARA_LANE_SEL_W-1:0] o_cfg_lane_map,
  output logic [PARA_NUM_LANES-1:0]                 o_cfg_lane_pol,
  input  logic [3:0]                                i_sts_cl_state,
  input  logic [PARA_NUM_LANES*5-1:0]               i_sts_dl_state,
  input  logic [PARA_NUM_LANES-1:0]                 i_sts_errsoths_tgl,
  input  logic [PARA_NUM_LANES-1:0]                 i_sts_errsotsynchs_tgl,
  input  logic [PARA_NUM_LANES-1:0]                 i_sts_erreotsync_tgl,
  input  logic [PARA_NUM_LANES-1:0]                 i_sts_hs_rx_timeout_tgl,
  input  logic [PARA_NUM_LANES-1:0]                 i_sts_erresc_tgl,
  input  logic [PARA_NUM_LANES-1:0]                 i_sts_esc_timeout_tgl,
  input  logic                                      i_sts_cl_abort_tgl,
  input  logic                                      i_phy_core_rst,
  input  logic                                      i_cl_enable,
  input  logic [PARA_NUM_LANES-1:0]                 i_dl_enable
);

  `HC_B_TOP #(
    .PARA_NUM_LANES  (PARA_NUM_LANES),
    .PARA_CNT_WIDTH  (PARA_CNT_WIDTH),
    .PARA_LANE_SEL_W (PARA_LANE_SEL_W)
  ) u_b (.*);

endmodule
