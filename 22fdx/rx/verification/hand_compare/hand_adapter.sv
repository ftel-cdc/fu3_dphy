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
// Description     : Side B of the differential testbench of S5 (verification/PLAN_CFG_STATUS.md section 9):
//                   the hand-written Block No. 8 of 2026-11-26 (HAS v0.19), renamed
//                   m_hand_dphy_rx_cfg_status by prep.py hand (run.sh prepare) in work/. Wires only, no logic
//                   and no width conversion (rule Q6): every port of the contract goes to the port of the
//                   same signal; a width that differs would be a VCS
//                   port-width warning, which run.sh treats as a failure. The old module has no
//                   PARA_LANE_SEL_W: it derives the same width from PARA_NUM_LANES (1 at 1 or 2 lanes, 2 at 4
//                   lanes).
//------------------------------------------------------------------------------
`timescale 1ns/1ps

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

  m_hand_dphy_rx_cfg_status #(
    .PARA_NUM_LANES (PARA_NUM_LANES),
    .PARA_CNT_WIDTH (PARA_CNT_WIDTH)
  ) u_hand (
    .i_core_clk              (i_clk_apb),
    .i_core_rst_n            (i_rst_n_apb),
    .i_phy_core_rst          (i_phy_core_rst),
    .i_psel                  (i_apb_psel),
    .i_penable               (i_apb_penable),
    .i_pwrite                (i_apb_pwrite),
    .i_paddr                 (i_apb_paddr),
    .i_cl_enable             (i_cl_enable),
    .i_dl_enable             (i_dl_enable),
    .i_pwdata                (i_apb_pwdata),
    .o_prdata                (o_apb_prdata),
    .o_pready                (o_apb_pready),
    .o_pslverr               (o_apb_pslverr),
    .i_sts_cl_state          (i_sts_cl_state),
    .i_sts_dl_state          (i_sts_dl_state),
    .i_sts_cl_abort_tgl      (i_sts_cl_abort_tgl),
    .i_sts_errsoths_tgl      (i_sts_errsoths_tgl),
    .i_sts_errsotsynchs_tgl  (i_sts_errsotsynchs_tgl),
    .i_sts_erreotsync_tgl    (i_sts_erreotsync_tgl),
    .i_sts_hs_rx_timeout_tgl (i_sts_hs_rx_timeout_tgl),
    .i_sts_erresc_tgl        (i_sts_erresc_tgl),
    .i_sts_esc_timeout_tgl   (i_sts_esc_timeout_tgl),
    .o_cfg_hs_settle_cyc     (o_cfg_hs_settle_cyc),
    .o_cfg_clk_settle_cyc    (o_cfg_clk_settle_cyc),
    .o_cfg_tinit_cyc         (o_cfg_tinit_cyc),
    .o_cfg_hs_rx_timeout_cyc (o_cfg_hs_rx_timeout_cyc),
    .o_cfg_esc_timeout_cyc   (o_cfg_esc_timeout_cyc),
    .o_cfg_eot_skip_bytes    (o_cfg_eot_skip_bytes),
    .o_cfg_lane_map          (o_cfg_lane_map),
    .o_cfg_lane_pol          (o_cfg_lane_pol)
  );

endmodule
