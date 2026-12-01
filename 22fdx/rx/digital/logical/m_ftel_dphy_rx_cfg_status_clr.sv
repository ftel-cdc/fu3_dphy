//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This RTL source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
/*
 * Project      : ftel_dphy_rx
 * Author       : Ho Khanh Linh
 * AI Flow      : in-house specification-driven RTL flow
 * AI Flow Page : verification/flow/RUNBOOK.md of 22fdx/rx
 * Date         : 2026-12-01
 * Description  : Clears of the destination halves of the status toggle synchronizers of
 *                Configuration and Status (Block No. 8). From phy_core_rst, cl_enable and
 *                dl_enable it makes one core clear and one lane clear per data lane, each
 *                active Low and each the output of a reset synchronizer in pclk: asserted at
 *                once, released on the second pclk edge after its cause ends. The enables pass
 *                level synchronizers of 2 flip-flops and a register of their AND per lane, the
 *                structure that clears Block No. 4 of the lane in the receiver core.
 *                Clock: i_clk_apb (pclk, which is core_clk). Reset: i_rst_n_apb (presetn)
 *                asserts the core clear, and through it every lane clear and every register.
 *                REQ-IDs: REQ-029, REQ-059, REQ-394, REQ-396, REQ-397, REQ-398, REQ-436,
 *                REQ-437, REQ-438, REQ-441.
 */
`timescale 1ns/1ps

module m_ftel_dphy_rx_cfg_status_clr #(
  // Parameter Description: number of data lanes, one lane clear each.
  // Parameter values: 1, 2 or 4; default is 4.
  // Parameter unit: count
  parameter logic [31:0] PARA_NUM_LANES = 32'd4,
  // Flip-flops of the level synchronizers of the enables (Part 4, section 4).
  localparam logic [31:0] LPARA_SYNC_LEVELS = 32'd2
) (
  // Clock and reset: pclk is core_clk (REQ-029)
  input  wire                       i_clk_apb,
  input  wire                       i_rst_n_apb,

  // PPI reset and lane enables of the receiver core (REQ-436, REQ-437, REQ-438)
  input  wire                       i_phy_core_rst,
  input  wire                       i_cl_enable,
  input  wire  [PARA_NUM_LANES-1:0] i_dl_enable,

  // Clears of the destination halves, active Low
  output logic                      o_rst_n_core_clear,
  output logic [PARA_NUM_LANES-1:0] o_rst_n_lane_clear
);

  // Internal signal declarations
  logic                      w_rst_n_core_src;
  logic                      w_rst_n_core_clear;
  logic                      w_cl_en_sync;
  logic [PARA_NUM_LANES-1:0] w_dl_en_sync;
  logic [PARA_NUM_LANES-1:0] reg_lane_en;
  logic [PARA_NUM_LANES-1:0] w_rst_n_lane_src;

  // Cause of the core clear (REQ-394, REQ-397, REQ-441): phy_core_rst inverted. presetn is
  // added, so that every register of the block is reset by presetn (Part 4, section 1) and,
  // with phy_core_rst High at the release of presetn, every clear stays asserted.
  assign w_rst_n_core_src = i_rst_n_apb & ~i_phy_core_rst;

  // Cause of lane clear x (REQ-394, REQ-396): the AND of the core clear and the register of
  // lane x, so lane clear x is asserted at once while phy_core_rst is High or lane x is
  // disabled. Both inputs are flip-flop outputs of pclk; the register rises only while the
  // core clear is already High, so the AND does not pulse High.
  assign w_rst_n_lane_src = reg_lane_en & {PARA_NUM_LANES{w_rst_n_core_clear}};

  // Output of the core clear (REQ-397, REQ-398).
  assign o_rst_n_core_clear = w_rst_n_core_clear;

  // Lane enable registers (REQ-394, REQ-396): bit x is the AND of the synchronized dl_enable
  // bit x and the synchronized cl_enable, as in Block No. 6, so that the lane clear starts in
  // the same pclk cycle as the clear of the source toggles of the lane. Reset by the core clear.
  always_ff @(posedge i_clk_apb, negedge w_rst_n_core_clear) begin : p_ff_lane_en
    if (!w_rst_n_core_clear)
      reg_lane_en <= '0;
    else
      reg_lane_en <= w_dl_en_sync & {PARA_NUM_LANES{w_cl_en_sync}};
  end

  // Core clear (REQ-394, REQ-397, REQ-398): reset synchronizer in pclk, asserted at once when
  // phy_core_rst rises or presetn falls, released on the second pclk edge after both end.
  m_ftel_dphy_rx_rst_sync u_ftel_dphy_rx_rst_sync (
    .i_clk            (i_clk_apb),
    .i_async_reset_n  (w_rst_n_core_src),
    .o_sync_reset_n   (w_rst_n_core_clear)
  );

  // Level synchronizer of cl_enable (REQ-059, REQ-394, REQ-437): 2 flip-flops in pclk, reset
  // by the core clear. cl_enable changes at any time and enters only through this cell.
  m_ftel_dphy_rx_sync #(
    .PARA_LEVELS (LPARA_SYNC_LEVELS)
  ) u_ftel_dphy_rx_sync (
    .i_clk       (i_clk_apb),
    .i_rstn      (w_rst_n_core_clear),
    .i_data_in   (i_cl_enable),
    .o_data_out  (w_cl_en_sync)
  );

  // Per data lane (REQ-059, REQ-394, REQ-396, REQ-398, REQ-438): the level synchronizer of
  // dl_enable bit x, reset by the core clear, and the reset synchronizer of lane clear x,
  // asserted at once and released on the second pclk edge after its cause ends.
  for (genvar gen_lane_idx = 0; gen_lane_idx < PARA_NUM_LANES; gen_lane_idx++) begin : gen_lane
    m_ftel_dphy_rx_sync #(
      .PARA_LEVELS (LPARA_SYNC_LEVELS)
    ) u_ftel_dphy_rx_sync (
      .i_clk       (i_clk_apb),
      .i_rstn      (w_rst_n_core_clear),
      .i_data_in   (i_dl_enable[gen_lane_idx]),
      .o_data_out  (w_dl_en_sync[gen_lane_idx])
    );

    m_ftel_dphy_rx_rst_sync u_ftel_dphy_rx_rst_sync (
      .i_clk            (i_clk_apb),
      .i_async_reset_n  (w_rst_n_lane_src[gen_lane_idx]),
      .o_sync_reset_n   (o_rst_n_lane_clear[gen_lane_idx])
    );
  end

endmodule
