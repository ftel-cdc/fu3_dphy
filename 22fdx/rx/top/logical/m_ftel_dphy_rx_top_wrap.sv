//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This RTL source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-09
// Module          : m_ftel_dphy_rx_top_wrap
// Description     : Wrapper of the D-PHY receiver macro ftel_dphy_rx_top, placed and routed as one
//                   block: the ten high-speed pads through five AFE pairs (Block No. 1), the
//                   receiver core m_ftel_dphy_rx_wrap used unchanged (Block No. 2), its
//                   configuration and status m_ftel_dphy_rx_cfg_status (Block No. 3), the SPI
//                   subordinate (Block No. 4), the top registers (Block No. 5), the GPIO output
//                   (Block No. 6), the clock divider of section 4.1 and the reset synchronizers of
//                   section 4.2. No other logic (P1). Ports are the pins of Table 5-1.
// Parent          : MIPI-TOP
// HAS             : draft v0.5, §1, §2, Table 2-1, §3, Table 3-1, §4.1, §4.2, §4.4, §5.1, Table
//                   5-1, Appendix A (HAS of the macro)
// Clock domains   : pll, core, byte, ddr, ddrn (the last two inside the receiver core)
// REQ-IDs         : none (the HAS of the macro gives no REQ-IDs)
// OPEN            : T1, T2
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Draft against HAS of the macro v0.5; open items at their defaults.
//
// This section is not intended for routine updates or minor design changes.
// A new version is strictly reserved for major architectural shifts
// that require software modifications across different chip generations.
//------------------------------------------------------------------------------
`timescale 1ns/1ps
module m_ftel_dphy_rx_top_wrap
  import ftel_dphy_rx_pkg::*;
  import ftel_dphy_rx_config_pkg::*;
  import ftel_dphy_rx_top_pkg::*;
#(
  // Data lanes of the macro; the pins of Table 5-1 are sized for 4 (Table 3-1, fixed)
  parameter int          PARA_NUM_LANES      = 4,
  // Flip-flops of every synchronizer of the macro (Table 3-1, fixed)
  parameter int          PARA_SYNC_STAGES    = 2,
  // Width of the PHY reset that PHY_RST requests, in core_clk cycles, at least 40 (Table 3-1)
  parameter int          PARA_PHY_RST_CYCLES = 64,
  // Width of each error counter of Block No. 3, 1 to 8 (Table 3-1)
  parameter int          PARA_CNT_WIDTH      = 8,
  // Value of register ID (Table 3-1, fixed)
  parameter logic [31:0] PARA_ID             = 32'h4452_0001
) (
  // ---- pads: bond pads of the clock lane and of data lanes 0 to 3 (analog) ----
  inout  wire                                     io_dphy_rx_top_pad_cl_p,
  inout  wire                                     io_dphy_rx_top_pad_cl_n,
  inout  wire  [PARA_NUM_LANES-1:0]               io_dphy_rx_top_pad_dp,
  inout  wire  [PARA_NUM_LANES-1:0]               io_dphy_rx_top_pad_dn,
  // ---- clock / reset ----
  input  logic                                    i_dphy_rx_top_pll_clk,
  input  logic                                    i_dphy_rx_top_rst_n,
  // ---- GPIO output: forwarded byte clock and lane pins, rxbyteclkhs ----
  // SPEC-READ: the widths 4 x 8 and 4 x 3 of Table 5-1 are packed arrays by lane, lane x in bits
  // 8x+7 to 8x of lane_data and 3x+2 to 3x of lane_code, bit x of lane_stop (rtl_rule §2.3).
  output logic                                    o_dphy_rx_top_rxbyteclkhs,
  output logic [PARA_NUM_LANES-1:0][C_LANE_DATA_W-1:0] o_dphy_rx_top_lane_data,
  output logic [PARA_NUM_LANES-1:0][C_LANE_CODE_W-1:0] o_dphy_rx_top_lane_code,
  output logic [PARA_NUM_LANES-1:0]               o_dphy_rx_top_lane_stop,
  // ---- SPI ----
  input  logic                                    i_dphy_rx_top_spi_sck,
  input  logic                                    i_dphy_rx_top_spi_cs_n,
  input  logic                                    i_dphy_rx_top_spi_mosi,
  output logic                                    o_dphy_rx_top_spi_miso,
  output logic                                    o_dphy_rx_top_spi_miso_oe
);

  localparam int C_LANE_SEL_W = f_lane_sel_w(PARA_NUM_LANES);

  // ---- clocks and resets (§4.1, §4.2)
  logic                                          w_core_clk;
  logic                                          w_core_rst_n;
  logic                                          w_byte_rst_n;
  logic                                          w_rxbyteclkhs;
  // ---- AFE signals (Table 5-2), physical lanes
  logic                                          w_afe_cl_lp_dp;
  logic                                          w_afe_cl_lp_dn;
  logic                                          w_afe_cl_hs_clk;
  logic                                          w_afe_cl_hs_en;
  logic                                          w_afe_cl_term_en;
  logic [PARA_NUM_LANES-1:0]                     w_afe_lp_dp;
  logic [PARA_NUM_LANES-1:0]                     w_afe_lp_dn;
  logic [PARA_NUM_LANES-1:0]                     w_afe_hs_bit;
  logic [PARA_NUM_LANES-1:0]                     w_afe_hs_en;
  logic [PARA_NUM_LANES-1:0]                     w_afe_term_en;
  logic [PARA_NUM_LANES-1:0][C_DLY_TAP_WIDTH-1:0] w_afe_dly_tap;
  // ---- PPI of the receiver core, logical lanes
  logic                                          w_cl_enable;
  logic [PARA_NUM_LANES-1:0]                     w_dl_enable;
  logic [PARA_NUM_LANES-1:0]                     w_forcerxmode;
  logic                                          w_phy_core_rst_n;
  logic                                          w_phy_core_rst;
  logic                                          w_init_done;
  logic                                          w_cl_stopstate;
  logic                                          w_cl_ulpsactivenot;
  logic                                          w_cl_rxclkactivehs;
  logic                                          w_cl_ulpsclknot;
  logic [PARA_NUM_LANES-1:0]                     w_stopstate;
  logic [PARA_NUM_LANES-1:0]                     w_ulpsactivenot;
  logic [PARA_NUM_LANES-1:0][C_LANE_DATA_W-1:0]       w_rxdatahs;
  logic [PARA_NUM_LANES-1:0]                     w_rxvalidhs;
  logic [PARA_NUM_LANES-1:0]                     w_rxactivehs;
  logic [PARA_NUM_LANES-1:0]                     w_rxsynchs;
  logic [PARA_NUM_LANES-1:0]                     w_rxskewcalhs;
  logic [PARA_NUM_LANES-1:0]                     w_rxulpsesc;
  logic [PARA_NUM_LANES-1:0][C_NUM_TRIGGERS-1:0] w_rxtriggeresc;
  logic [PARA_NUM_LANES-1:0]                     w_errsoths;
  logic [PARA_NUM_LANES-1:0]                     w_errsotsynchs;
  logic [PARA_NUM_LANES-1:0]                     w_erresc;
  logic [PARA_NUM_LANES-1:0]                     w_errsyncesc;
  logic [PARA_NUM_LANES-1:0]                     w_errcontrol;
  logic                                          w_gpio_out_en;
  // ---- configuration and status of the receiver core (Block No. 3)
  logic [C_HS_SETTLE_CYC_W-1:0]                  w_cfg_hs_settle_cyc;
  logic [C_CLK_SETTLE_CYC_W-1:0]                 w_cfg_clk_settle_cyc;
  logic [C_TINIT_CYC_W-1:0]                      w_cfg_tinit_cyc;
  logic [C_HS_RX_TIMEOUT_CYC_W-1:0]              w_cfg_hs_rx_timeout_cyc;
  logic [C_ESC_TIMEOUT_CYC_W-1:0]                w_cfg_esc_timeout_cyc;
  logic [C_EOT_SKIP_BYTES_W-1:0]                 w_cfg_eot_skip_bytes;
  logic [PARA_NUM_LANES-1:0][C_LANE_SEL_W-1:0]   w_cfg_lane_map;
  logic [PARA_NUM_LANES-1:0]                     w_cfg_lane_pol;
  logic [$bits(cl_state_t)-1:0]                  w_sts_cl_state;
  logic [PARA_NUM_LANES-1:0][$bits(dl_state_t)-1:0] w_sts_dl_state;
  logic                                          w_sts_cl_abort_tgl;
  logic [PARA_NUM_LANES-1:0]                     w_sts_errsoths_tgl;
  logic [PARA_NUM_LANES-1:0]                     w_sts_errsotsynchs_tgl;
  logic [PARA_NUM_LANES-1:0]                     w_sts_erreotsync_tgl;
  logic [PARA_NUM_LANES-1:0]                     w_sts_hs_rx_timeout_tgl;
  logic [PARA_NUM_LANES-1:0]                     w_sts_erresc_tgl;
  logic [PARA_NUM_LANES-1:0]                     w_sts_esc_timeout_tgl;
  // ---- APB of the macro (§4.6)
  logic [C_APB_ADDR_W-1:0]                       w_apb_paddr;
  logic                                          w_apb_pwrite;
  logic                                          w_apb_penable;
  logic [C_APB_DATA_W-1:0]                       w_apb_pwdata;
  logic                                          w_apb_psel_top;
  logic [C_APB_DATA_W-1:0]                       w_apb_prdata_top;
  logic                                          w_apb_pready_top;
  logic                                          w_apb_psel_cfg;
  logic [C_APB_DATA_W-1:0]                       w_apb_prdata_cfg;
  logic                                          w_apb_pready_cfg;

  // ------------------------------------------------------------------ clock and resets
  // HAS §4.1: core_clk = pll_clk / 2, with the reset synchronizer of pll_clk inside the divider.
  m_ftel_dphy_rx_top_clk_div u_clk_div (
    .i_pll_clk  (i_dphy_rx_top_pll_clk),
    .i_rst_n    (i_dphy_rx_top_rst_n),
    .o_core_clk (w_core_clk)
  );

  // HAS §4.2: reset of the core_clk domain (Blocks No. 3, 4, 5).
  // CDC_CROSSING: async -> core: rst_n (HAS §4.2)
  m_ftel_dphy_rx_rst_sync u_core_rst_sync_0 (
    .i_clk           (w_core_clk),
    .i_async_reset_n (i_dphy_rx_top_rst_n),
    .o_sync_reset_n  (w_core_rst_n)
  );

  // HAS §4.2: reset of Block No. 6, asserted asynchronously, released on the second rxbyteclkhs
  // edge after rst_n rises.
  // CDC_CROSSING: async -> byte: rst_n (HAS §4.2)
  m_ftel_dphy_rx_rst_sync u_byte_rst_sync_0 (
    .i_clk           (w_rxbyteclkhs),
    .i_async_reset_n (i_dphy_rx_top_rst_n),
    .o_sync_reset_n  (w_byte_rst_n)
  );

  // ------------------------------------------------------------------ Block No. 1: AFE pairs
  // HAS §4.3, Table 5-2: the clock lane.
  // SPEC-READ: Table 5-2 gives afe_dly_tap_x for the data lanes only, so the clock-lane pair has
  // its delay-line input tied Low.
  m_ftel_dphy_rx_top_afe_pair #(
    .PARA_CLOCK_LANE (1)
  ) u_afe_pair_cl (
    .io_pad_p  (io_dphy_rx_top_pad_cl_p),
    .io_pad_n  (io_dphy_rx_top_pad_cl_n),
    .i_hs_en   (w_afe_cl_hs_en),
    .i_term_en (w_afe_cl_term_en),
    .i_dly_tap (1'b0),
    .o_lp_dp   (w_afe_cl_lp_dp),
    .o_lp_dn   (w_afe_cl_lp_dn),
    .o_hs      (w_afe_cl_hs_clk)
  );

  // HAS §4.3, Table 5-2: data lane 0 (physical lane).
  m_ftel_dphy_rx_top_afe_pair #(
    .PARA_CLOCK_LANE (0)
  ) u_afe_pair_d0 (
    .io_pad_p  (io_dphy_rx_top_pad_dp[0]),
    .io_pad_n  (io_dphy_rx_top_pad_dn[0]),
    .i_hs_en   (w_afe_hs_en[0]),
    .i_term_en (w_afe_term_en[0]),
    .i_dly_tap (w_afe_dly_tap[0]),
    .o_lp_dp   (w_afe_lp_dp[0]),
    .o_lp_dn   (w_afe_lp_dn[0]),
    .o_hs      (w_afe_hs_bit[0])
  );

  // HAS §4.3, Table 5-2: data lane 1 (physical lane).
  m_ftel_dphy_rx_top_afe_pair #(
    .PARA_CLOCK_LANE (0)
  ) u_afe_pair_d1 (
    .io_pad_p  (io_dphy_rx_top_pad_dp[1]),
    .io_pad_n  (io_dphy_rx_top_pad_dn[1]),
    .i_hs_en   (w_afe_hs_en[1]),
    .i_term_en (w_afe_term_en[1]),
    .i_dly_tap (w_afe_dly_tap[1]),
    .o_lp_dp   (w_afe_lp_dp[1]),
    .o_lp_dn   (w_afe_lp_dn[1]),
    .o_hs      (w_afe_hs_bit[1])
  );

  // HAS §4.3, Table 5-2: data lane 2 (physical lane).
  m_ftel_dphy_rx_top_afe_pair #(
    .PARA_CLOCK_LANE (0)
  ) u_afe_pair_d2 (
    .io_pad_p  (io_dphy_rx_top_pad_dp[2]),
    .io_pad_n  (io_dphy_rx_top_pad_dn[2]),
    .i_hs_en   (w_afe_hs_en[2]),
    .i_term_en (w_afe_term_en[2]),
    .i_dly_tap (w_afe_dly_tap[2]),
    .o_lp_dp   (w_afe_lp_dp[2]),
    .o_lp_dn   (w_afe_lp_dn[2]),
    .o_hs      (w_afe_hs_bit[2])
  );

  // HAS §4.3, Table 5-2: data lane 3 (physical lane).
  m_ftel_dphy_rx_top_afe_pair #(
    .PARA_CLOCK_LANE (0)
  ) u_afe_pair_d3 (
    .io_pad_p  (io_dphy_rx_top_pad_dp[3]),
    .io_pad_n  (io_dphy_rx_top_pad_dn[3]),
    .i_hs_en   (w_afe_hs_en[3]),
    .i_term_en (w_afe_term_en[3]),
    .i_dly_tap (w_afe_dly_tap[3]),
    .o_lp_dp   (w_afe_lp_dp[3]),
    .o_lp_dn   (w_afe_lp_dn[3]),
    .o_hs      (w_afe_hs_bit[3])
  );

  // ------------------------------------------------------------------ Block No. 2: receiver core
  // HAS §4.4: ftel_dphy_rx used unchanged, its own parameters at their defaults except
  // PARA_NUM_LANES. The LPDT outputs and rxclkesc_x stay unconnected (LPDT not built).
  m_ftel_dphy_rx_wrap #(
    .PARA_NUM_LANES (PARA_NUM_LANES)
  ) u_rx_core_0 (
    .i_dphy_rx_core_clk              (w_core_clk),
    .i_dphy_rx_phy_core_rst_n        (w_phy_core_rst_n),
    .i_dphy_rx_cl_enable             (w_cl_enable),
    .i_dphy_rx_dl_enable             (w_dl_enable),
    .i_dphy_rx_forcerxmode           (w_forcerxmode),
    .o_dphy_rx_init_done             (w_init_done),
    .o_dphy_rx_cl_stopstate          (w_cl_stopstate),
    .o_dphy_rx_stopstate             (w_stopstate),
    .o_dphy_rx_cl_ulpsactivenot      (w_cl_ulpsactivenot),
    .o_dphy_rx_ulpsactivenot         (w_ulpsactivenot),
    .o_dphy_rx_rxbyteclkhs           (w_rxbyteclkhs),
    .o_dphy_rx_cl_rxclkactivehs      (w_cl_rxclkactivehs),
    .o_dphy_rx_cl_ulpsclknot         (w_cl_ulpsclknot),
    .o_dphy_rx_rxdatahs              (w_rxdatahs),
    .o_dphy_rx_rxvalidhs             (w_rxvalidhs),
    .o_dphy_rx_rxactivehs            (w_rxactivehs),
    .o_dphy_rx_rxsynchs              (w_rxsynchs),
    .o_dphy_rx_rxskewcalhs           (w_rxskewcalhs),
    .o_dphy_rx_rxclkesc              (),
    .o_dphy_rx_rxlpdtesc             (),
    .o_dphy_rx_rxulpsesc             (w_rxulpsesc),
    .o_dphy_rx_rxtriggeresc          (w_rxtriggeresc),
    .o_dphy_rx_rxdataesc             (),
    .o_dphy_rx_rxvalidesc            (),
    .o_dphy_rx_errsoths              (w_errsoths),
    .o_dphy_rx_errsotsynchs          (w_errsotsynchs),
    .o_dphy_rx_erresc                (w_erresc),
    .o_dphy_rx_errsyncesc            (w_errsyncesc),
    .o_dphy_rx_errcontrol            (w_errcontrol),
    .o_dphy_rx_sts_cl_state          (w_sts_cl_state),
    .o_dphy_rx_sts_dl_state          (w_sts_dl_state),
    .o_dphy_rx_sts_cl_abort_tgl      (w_sts_cl_abort_tgl),
    .o_dphy_rx_sts_errsoths_tgl      (w_sts_errsoths_tgl),
    .o_dphy_rx_sts_errsotsynchs_tgl  (w_sts_errsotsynchs_tgl),
    .o_dphy_rx_sts_erreotsync_tgl    (w_sts_erreotsync_tgl),
    .o_dphy_rx_sts_hs_rx_timeout_tgl (w_sts_hs_rx_timeout_tgl),
    .o_dphy_rx_sts_erresc_tgl        (w_sts_erresc_tgl),
    .o_dphy_rx_sts_esc_timeout_tgl   (w_sts_esc_timeout_tgl),
    .i_dphy_rx_afe_lp_dp             (w_afe_lp_dp),
    .i_dphy_rx_afe_lp_dn             (w_afe_lp_dn),
    .i_dphy_rx_afe_cl_lp_dp          (w_afe_cl_lp_dp),
    .i_dphy_rx_afe_cl_lp_dn          (w_afe_cl_lp_dn),
    .i_dphy_rx_afe_cl_hs_clk         (w_afe_cl_hs_clk),
    .i_dphy_rx_afe_hs_bit            (w_afe_hs_bit),
    .o_dphy_rx_afe_hs_en             (w_afe_hs_en),
    .o_dphy_rx_afe_term_en           (w_afe_term_en),
    .o_dphy_rx_afe_cl_hs_en          (w_afe_cl_hs_en),
    .o_dphy_rx_afe_cl_term_en        (w_afe_cl_term_en),
    .o_dphy_rx_afe_dly_tap           (w_afe_dly_tap),
    // CDC_QUASI_STATIC: timing fields, lane map and lane polarity of Block No. 3 (HAS §4.1)
    .i_dphy_rx_cfg_hs_settle_cyc     (w_cfg_hs_settle_cyc),
    .i_dphy_rx_cfg_clk_settle_cyc    (w_cfg_clk_settle_cyc),
    .i_dphy_rx_cfg_tinit_cyc         (w_cfg_tinit_cyc),
    .i_dphy_rx_cfg_hs_rx_timeout_cyc (w_cfg_hs_rx_timeout_cyc),
    .i_dphy_rx_cfg_esc_timeout_cyc   (w_cfg_esc_timeout_cyc),
    .i_dphy_rx_cfg_eot_skip_bytes    (w_cfg_eot_skip_bytes),
    .i_dphy_rx_cfg_lane_map          (w_cfg_lane_map),
    .i_dphy_rx_cfg_lane_pol          (w_cfg_lane_pol)
  );

  // ------------------------------------------------------------------ Block No. 3
  // HAS §4.5: configuration and status, APB subordinate behind the decoder of Block No. 4 at
  // byte addresses 0x080 to 0x0FC (its paddr is the address inside that window); it takes
  // phy_core_rst, cl_enable and dl_enable_x from Block No. 5 to hold the matching toggle
  // synchronizers in reset. pslverr is always 0 (§4.5) and has no use in the manager.
  m_ftel_dphy_rx_cfg_status #(
    .PARA_NUM_LANES  (PARA_NUM_LANES),
    .PARA_CNT_WIDTH  (PARA_CNT_WIDTH),
    .PARA_LANE_SEL_W (C_LANE_SEL_W)
  ) u_cfg_status_0 (
    .i_clk_apb               (w_core_clk),
    .i_rst_n_apb             (w_core_rst_n),
    .i_apb_psel              (w_apb_psel_cfg),
    .i_apb_penable           (w_apb_penable),
    .i_apb_pwrite            (w_apb_pwrite),
    .i_apb_paddr             (w_apb_paddr),
    .i_apb_pwdata            (w_apb_pwdata),
    .o_apb_prdata            (w_apb_prdata_cfg),
    .o_apb_pready            (w_apb_pready_cfg),
    .o_apb_pslverr           (),
    .o_cfg_hs_settle_cyc     (w_cfg_hs_settle_cyc),
    .o_cfg_clk_settle_cyc    (w_cfg_clk_settle_cyc),
    .o_cfg_tinit_cyc         (w_cfg_tinit_cyc),
    .o_cfg_hs_rx_timeout_cyc (w_cfg_hs_rx_timeout_cyc),
    .o_cfg_esc_timeout_cyc   (w_cfg_esc_timeout_cyc),
    .o_cfg_eot_skip_bytes    (w_cfg_eot_skip_bytes),
    .o_cfg_lane_map          (w_cfg_lane_map),
    .o_cfg_lane_pol          (w_cfg_lane_pol),
    .i_sts_cl_state          (w_sts_cl_state),
    .i_sts_dl_state          (w_sts_dl_state),
    .i_sts_errsoths_tgl      (w_sts_errsoths_tgl),
    .i_sts_errsotsynchs_tgl  (w_sts_errsotsynchs_tgl),
    .i_sts_erreotsync_tgl    (w_sts_erreotsync_tgl),
    .i_sts_hs_rx_timeout_tgl (w_sts_hs_rx_timeout_tgl),
    .i_sts_erresc_tgl        (w_sts_erresc_tgl),
    .i_sts_esc_timeout_tgl   (w_sts_esc_timeout_tgl),
    .i_sts_cl_abort_tgl      (w_sts_cl_abort_tgl),
    .i_phy_core_rst          (w_phy_core_rst),
    .i_cl_enable             (w_cl_enable),
    .i_dl_enable             (w_dl_enable)
  );

  // ------------------------------------------------------------------ Block No. 4
  // HAS §4.6, §5.4: SPI subordinate sampled by core_clk, APB manager and address decoder.
  m_ftel_dphy_rx_top_spi #(
    .PARA_SYNC_STAGES (PARA_SYNC_STAGES)
  ) u_spi_0 (
    .i_core_clk       (w_core_clk),
    .i_core_rst_n     (w_core_rst_n),
    .i_spi_sck        (i_dphy_rx_top_spi_sck),
    .i_spi_cs_n       (i_dphy_rx_top_spi_cs_n),
    .i_spi_mosi       (i_dphy_rx_top_spi_mosi),
    .o_spi_miso       (o_dphy_rx_top_spi_miso),
    .o_spi_miso_oe    (o_dphy_rx_top_spi_miso_oe),
    .o_apb_paddr      (w_apb_paddr),
    .o_apb_pwrite     (w_apb_pwrite),
    .o_apb_penable    (w_apb_penable),
    .o_apb_pwdata     (w_apb_pwdata),
    .o_apb_psel_top   (w_apb_psel_top),
    .i_apb_prdata_top (w_apb_prdata_top),
    .i_apb_pready_top (w_apb_pready_top),
    .o_apb_psel_cfg   (w_apb_psel_cfg),
    .i_apb_prdata_cfg (w_apb_prdata_cfg),
    .i_apb_pready_cfg (w_apb_pready_cfg)
  );

  // ------------------------------------------------------------------ Block No. 5
  // HAS §4.2, §4.6, Table 6-2: top registers; the PHY reset of the receiver core.
  m_ftel_dphy_rx_top_regs #(
    .PARA_NUM_LANES      (PARA_NUM_LANES),
    .PARA_SYNC_STAGES    (PARA_SYNC_STAGES),
    .PARA_PHY_RST_CYCLES (PARA_PHY_RST_CYCLES),
    .PARA_ID             (PARA_ID)
  ) u_regs_0 (
    .i_core_clk         (w_core_clk),
    .i_core_rst_n       (w_core_rst_n),
    .i_apb_psel         (w_apb_psel_top),
    .i_apb_penable      (w_apb_penable),
    .i_apb_pwrite       (w_apb_pwrite),
    .i_apb_paddr        (w_apb_paddr),
    .i_apb_pwdata       (w_apb_pwdata),
    .o_apb_prdata       (w_apb_prdata_top),
    .o_apb_pready       (w_apb_pready_top),
    .o_cl_enable        (w_cl_enable),
    .o_dl_enable        (w_dl_enable),
    .o_forcerxmode      (w_forcerxmode),
    .o_phy_core_rst_n   (w_phy_core_rst_n),
    .o_phy_core_rst     (w_phy_core_rst),
    .o_gpio_out_en      (w_gpio_out_en),
    .i_init_done        (w_init_done),
    .i_cl_stopstate     (w_cl_stopstate),
    .i_cl_ulpsactivenot (w_cl_ulpsactivenot),
    .i_cl_rxclkactivehs (w_cl_rxclkactivehs),
    .i_cl_ulpsclknot    (w_cl_ulpsclknot),
    .i_stopstate        (w_stopstate),
    .i_ulpsactivenot    (w_ulpsactivenot),
    .i_rxulpsesc        (w_rxulpsesc),
    .i_rxtriggeresc     (w_rxtriggeresc),
    .i_erresc           (w_erresc),
    .i_errcontrol       (w_errcontrol),
    .i_errsyncesc       (w_errsyncesc)
  );

  // ------------------------------------------------------------------ Block No. 6
  // HAS §4.7, §5.2: GPIO output and the forwarded byte clock.
  m_ftel_dphy_rx_top_gpio_out #(
    .PARA_NUM_LANES   (PARA_NUM_LANES),
    .PARA_SYNC_STAGES (PARA_SYNC_STAGES)
  ) u_gpio_out_0 (
    .i_byte_clk      (w_rxbyteclkhs),
    .i_byte_rst_n    (w_byte_rst_n),
    .i_gpio_out_en   (w_gpio_out_en),
    .i_rxdatahs      (w_rxdatahs),
    .i_rxvalidhs     (w_rxvalidhs),
    .i_rxactivehs    (w_rxactivehs),
    .i_rxsynchs      (w_rxsynchs),
    .i_rxskewcalhs   (w_rxskewcalhs),
    .i_errsoths      (w_errsoths),
    .i_errsotsynchs  (w_errsotsynchs),
    .i_stopstate     (w_stopstate),
    .i_ulpsactivenot (w_ulpsactivenot),
    .i_rxulpsesc     (w_rxulpsesc),
    .i_rxtriggeresc  (w_rxtriggeresc),
    .i_erresc        (w_erresc),
    .i_errcontrol    (w_errcontrol),
    .o_rxbyteclkhs   (o_dphy_rx_top_rxbyteclkhs),
    .o_lane_data     (o_dphy_rx_top_lane_data),
    .o_lane_code     (o_dphy_rx_top_lane_code),
    .o_lane_stop     (o_dphy_rx_top_lane_stop)
  );

`ifndef SYNTHESIS
  // Elaboration checks only, no logic: the five AFE pairs and the pins are built for 4 lanes and
  // the reset synchronizer cell has 2 flip-flops (Table 3-1: both fixed).
  initial begin : p_check
    if (PARA_NUM_LANES != 4) $fatal(1, "m_ftel_dphy_rx_top_wrap: PARA_NUM_LANES is fixed at 4");
    if (PARA_SYNC_STAGES != 2) $fatal(1, "m_ftel_dphy_rx_top_wrap: PARA_SYNC_STAGES is fixed at 2");
  end
`endif
endmodule
