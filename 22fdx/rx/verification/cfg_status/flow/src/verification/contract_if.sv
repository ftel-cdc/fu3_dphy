// Contract shell of the unit cfg_status (Configuration and Status, Block No. 8): the ports of the
// table "Ports of the block" (Part 3 of the specification) under the name cfg_status_dut, without
// logic; every output is tied to a constant. It lets the checker and the bench compile before any
// RTL (make sva-compile, make tb-compile) and proves syntax and elaboration only, never behavior.
// dut_adapter.sv gives the same module with the RTL inside (Phase 5).
// Parameters: Table 3-1 (Part 5); widths: Table 5-3 and Table 5-4 (Part 2).
`timescale 1ns/1ps
module cfg_status_dut #(
  parameter int PARA_NUM_LANES  = 4,
  parameter int PARA_CNT_WIDTH  = 8,
  parameter int PARA_LANE_SEL_W = 2
) (
  input  logic                                  i_clk_apb,
  input  logic                                  i_rst_n_apb,
  input  logic                                  i_apb_psel,
  input  logic                                  i_apb_penable,
  input  logic                                  i_apb_pwrite,
  input  logic [6:0]                            i_apb_paddr,
  input  logic [31:0]                           i_apb_pwdata,
  output logic [31:0]                           o_apb_prdata,
  output logic                                  o_apb_pready,
  output logic                                  o_apb_pslverr,
  output logic [7:0]                            o_cfg_hs_settle_cyc,
  output logic [7:0]                            o_cfg_clk_settle_cyc,
  output logic [15:0]                           o_cfg_tinit_cyc,
  output logic [19:0]                           o_cfg_hs_rx_timeout_cyc,
  output logic [19:0]                           o_cfg_esc_timeout_cyc,
  output logic [5:0]                            o_cfg_eot_skip_bytes,
  output logic [PARA_NUM_LANES*PARA_LANE_SEL_W-1:0] o_cfg_lane_map,
  output logic [PARA_NUM_LANES-1:0]             o_cfg_lane_pol,
  input  logic [3:0]                            i_sts_cl_state,
  input  logic [PARA_NUM_LANES*5-1:0]           i_sts_dl_state,
  input  logic [PARA_NUM_LANES-1:0]             i_sts_errsoths_tgl,
  input  logic [PARA_NUM_LANES-1:0]             i_sts_errsotsynchs_tgl,
  input  logic [PARA_NUM_LANES-1:0]             i_sts_erreotsync_tgl,
  input  logic [PARA_NUM_LANES-1:0]             i_sts_hs_rx_timeout_tgl,
  input  logic [PARA_NUM_LANES-1:0]             i_sts_erresc_tgl,
  input  logic [PARA_NUM_LANES-1:0]             i_sts_esc_timeout_tgl,
  input  logic                                  i_sts_cl_abort_tgl,
  input  logic                                  i_phy_core_rst,
  input  logic                                  i_cl_enable,
  input  logic [PARA_NUM_LANES-1:0]             i_dl_enable
);
  assign o_apb_prdata            = 32'd0;
  assign o_apb_pready            = 1'b0;
  assign o_apb_pslverr           = 1'b0;
  assign o_cfg_hs_settle_cyc     = 8'd0;
  assign o_cfg_clk_settle_cyc    = 8'd0;
  assign o_cfg_tinit_cyc         = 16'd0;
  assign o_cfg_hs_rx_timeout_cyc = 20'd0;
  assign o_cfg_esc_timeout_cyc   = 20'd0;
  assign o_cfg_eot_skip_bytes    = 6'd0;
  assign o_cfg_lane_map          = '0;
  assign o_cfg_lane_pol          = '0;
endmodule
