// Adapter of the unit cfg_status: the module cfg_status_dut of the contract shell (contract_if.sv)
// with the RTL top m_ftel_dphy_rx_cfg_status inside as u_rtl. The port names of the contract are
// those of the table "Ports of the block" (Part 3), so the adapter is wires only: the three
// parameters and every port connected by name. Compiled with the RTL in Phase 5 only.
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
  m_ftel_dphy_rx_cfg_status #(
    .PARA_NUM_LANES  (PARA_NUM_LANES),
    .PARA_CNT_WIDTH  (PARA_CNT_WIDTH),
    .PARA_LANE_SEL_W (PARA_LANE_SEL_W)
  ) u_rtl (
    .i_clk_apb               (i_clk_apb),
    .i_rst_n_apb             (i_rst_n_apb),
    .i_apb_psel              (i_apb_psel),
    .i_apb_penable           (i_apb_penable),
    .i_apb_pwrite            (i_apb_pwrite),
    .i_apb_paddr             (i_apb_paddr),
    .i_apb_pwdata            (i_apb_pwdata),
    .o_apb_prdata            (o_apb_prdata),
    .o_apb_pready            (o_apb_pready),
    .o_apb_pslverr           (o_apb_pslverr),
    .o_cfg_hs_settle_cyc     (o_cfg_hs_settle_cyc),
    .o_cfg_clk_settle_cyc    (o_cfg_clk_settle_cyc),
    .o_cfg_tinit_cyc         (o_cfg_tinit_cyc),
    .o_cfg_hs_rx_timeout_cyc (o_cfg_hs_rx_timeout_cyc),
    .o_cfg_esc_timeout_cyc   (o_cfg_esc_timeout_cyc),
    .o_cfg_eot_skip_bytes    (o_cfg_eot_skip_bytes),
    .o_cfg_lane_map          (o_cfg_lane_map),
    .o_cfg_lane_pol          (o_cfg_lane_pol),
    .i_sts_cl_state          (i_sts_cl_state),
    .i_sts_dl_state          (i_sts_dl_state),
    .i_sts_errsoths_tgl      (i_sts_errsoths_tgl),
    .i_sts_errsotsynchs_tgl  (i_sts_errsotsynchs_tgl),
    .i_sts_erreotsync_tgl    (i_sts_erreotsync_tgl),
    .i_sts_hs_rx_timeout_tgl (i_sts_hs_rx_timeout_tgl),
    .i_sts_erresc_tgl        (i_sts_erresc_tgl),
    .i_sts_esc_timeout_tgl   (i_sts_esc_timeout_tgl),
    .i_sts_cl_abort_tgl      (i_sts_cl_abort_tgl),
    .i_phy_core_rst          (i_phy_core_rst),
    .i_cl_enable             (i_cl_enable),
    .i_dl_enable             (i_dl_enable)
  );
endmodule
