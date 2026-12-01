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
 * Description  : Configuration and Status (Block No. 8), top of the block. It holds the register
 *                file m_ftel_dphy_rx_csr (generated for 4 lanes and 8-bit counter fields), the
 *                adaptation of the register file to PARA_NUM_LANES and PARA_CNT_WIDTH (Part 4,
 *                section 2), the clears of the destination halves (section 4) and one event
 *                channel per status event, 6 x PARA_NUM_LANES + 1 (section 3).
 *                Bus: APB3, subordinate role. Signals PSEL, PENABLE, PWRITE, PADDR (7 bits, bits
 *                1:0 ignored), PWDATA (32), PRDATA (32), PREADY, PSLVERR (always Low); PPROT and
 *                PSTRB are not ports. Every access takes three pclk cycles.
 *                Clock: i_clk_apb (pclk, which is core_clk); every register of the block runs
 *                on it. Reset: i_rst_n_apb (presetn), asynchronous, active Low, released in
 *                step with pclk by the integration; the destination halves of the toggle
 *                synchronizers are also held in reset by their clears.
 *                Departure from rule HIE-02: the top holds the continuous assignments of the
 *                adaptation of the register file, because Part 4 of the specification places
 *                that adaptation in the top; there is no process in this module.
 *                REQ-IDs: REQ-029, REQ-030, REQ-055, REQ-210, REQ-212, REQ-214, REQ-215, REQ-216,
 *                REQ-393, REQ-394, REQ-395, REQ-396, REQ-397, REQ-398, REQ-400, REQ-401,
 *                REQ-402, REQ-403, REQ-406, REQ-407, REQ-408, REQ-409, REQ-410, REQ-411,
 *                REQ-412, REQ-413, REQ-414, REQ-419, REQ-420, REQ-422, REQ-423, REQ-424,
 *                REQ-425, REQ-426, REQ-427, REQ-428, REQ-429, REQ-430, REQ-431, REQ-432,
 *                REQ-433, REQ-434, REQ-435, REQ-436, REQ-437, REQ-438, REQ-439, REQ-440.
 */
`timescale 1ns/1ps

module m_ftel_dphy_rx_cfg_status #(
  // Parameter Description: data lanes of the receiver; lane fields at or above it read 0.
  // Parameter values: 1, 2 or 4; default is 4.
  // Parameter unit: count
  parameter logic [31:0] PARA_NUM_LANES = 32'd4,
  // Parameter Description: width of each event counter, which saturates at all ones.
  // Parameter values: 1 to 8; default is 8.
  // Parameter unit: bit
  parameter logic [31:0] PARA_CNT_WIDTH = 32'd8,
  // Parameter Description: width of a cfg_lane_map field; 1 if PARA_NUM_LANES <= 2, else 2.
  // Parameter values: 1 or 2, as derived from PARA_NUM_LANES; default is 2.
  // Parameter unit: bit
  parameter logic [31:0] PARA_LANE_SEL_W = 32'd2,
  // APB address and data widths (Table 5-3).
  localparam logic [31:0] LPARA_ADDR_W = 32'd7,
  localparam logic [31:0] LPARA_DATA_W = 32'd32,
  // Lowest paddr bit of the word address: bits 1:0 are ignored (Table 5-3).
  localparam logic [31:0] LPARA_WORD_LSB = 32'd2,
  // Register file: lanes, data-lane state field, lane_map field, lane_pol position (Table 6-2).
  localparam logic [31:0] LPARA_MAX_LANES = 32'd4,
  localparam logic [31:0] LPARA_STATE_W = 32'd5,
  localparam logic [31:0] LPARA_MAP_FIELD_W = 32'd2,
  localparam logic [31:0] LPARA_MAP_W = LPARA_MAX_LANES * LPARA_MAP_FIELD_W,
  localparam logic [31:0] LPARA_POL_LSB = 32'd8,
  localparam logic [31:0] LPARA_CFG_LANE_W = LPARA_POL_LSB + LPARA_MAX_LANES,
  // Bits of a lane_map field that chapter 6 keeps: log2(PARA_NUM_LANES) low bits.
  localparam logic [31:0] LPARA_MAP_KEEP = (PARA_NUM_LANES == 32'd4) ? 32'd3 :
                                           ((PARA_NUM_LANES == 32'd2) ? 32'd1 : 32'd0),
  // Lane-map field width that PARA_LANE_SEL_W must equal (Table 3-1).
  localparam logic [31:0] LPARA_SEL_W_EXPECTED = (PARA_NUM_LANES <= 32'd2) ? 32'd1 : 32'd2,
  // Event kinds of a data lane; the first three are cleared with the lane (Part 4, section 3).
  localparam logic [31:0] LPARA_LANE_EVENTS = 32'd6,
  localparam logic [31:0] LPARA_LANE_CLEAR_EVENTS = 32'd3,
  localparam logic [31:0] LPARA_CORE_CLEAR_EVENTS = LPARA_LANE_EVENTS - LPARA_LANE_CLEAR_EVENTS,
  // Sticky flags of STS_STICKY: bit 4k+x for kind k of lane x, then cl_abort (Table 6-2).
  localparam logic [31:0] LPARA_CL_ABORT_IDX = LPARA_LANE_EVENTS * LPARA_MAX_LANES,
  localparam logic [31:0] LPARA_FLAG_NUM = LPARA_CL_ABORT_IDX + 32'd1,
  // Width of a counter field of the register file (Table 6-2).
  localparam logic [31:0] LPARA_CNT_FIELD_W = 32'd8,
  // Register file with one clock: PARA_ASYNCHRONOUS 0 (Part 4, section 2).
  localparam logic [31:0] LPARA_CSR_ASYNCHRONOUS = 32'd0,
  // Offset of CFG_LANE in the register map (Table 6-1).
  localparam logic [6:0] LPARA_CFG_LANE_OFFSET = 7'h18
) (
  // APB clock and reset: pclk is core_clk (REQ-029, REQ-402)
  input  wire                                       i_clk_apb,
  input  wire                                       i_rst_n_apb,

  // APB subordinate, Table 5-3 (REQ-395, REQ-401, REQ-403, REQ-407, REQ-422)
  input  wire                                       i_apb_psel,
  input  wire                                       i_apb_penable,
  input  wire                                       i_apb_pwrite,
  input  wire  [LPARA_ADDR_W-1:0]                   i_apb_paddr,
  input  wire  [LPARA_DATA_W-1:0]                   i_apb_pwdata,
  output logic [LPARA_DATA_W-1:0]                   o_apb_prdata,
  output logic                                      o_apb_pready,
  output logic                                      o_apb_pslverr,

  // Configuration outputs to the wrapper, Table 5-4 (REQ-407, REQ-424 to REQ-429)
  output logic [7:0]                                o_cfg_hs_settle_cyc,
  output logic [7:0]                                o_cfg_clk_settle_cyc,
  output logic [15:0]                               o_cfg_tinit_cyc,
  output logic [19:0]                               o_cfg_hs_rx_timeout_cyc,
  output logic [19:0]                               o_cfg_esc_timeout_cyc,
  output logic [5:0]                                o_cfg_eot_skip_bytes,
  output logic [PARA_NUM_LANES*PARA_LANE_SEL_W-1:0] o_cfg_lane_map,
  output logic [PARA_NUM_LANES-1:0]                 o_cfg_lane_pol,

  // Lane FSM states from the wrapper, Table 5-4 (REQ-407, REQ-430, REQ-431)
  input  wire  [3:0]                                i_sts_cl_state,
  input  wire  [PARA_NUM_LANES*LPARA_STATE_W-1:0]   i_sts_dl_state,

  // Status toggles from the wrapper, Table 5-4 (REQ-407, REQ-432 to REQ-435)
  input  wire  [PARA_NUM_LANES-1:0]                 i_sts_errsoths_tgl,
  input  wire  [PARA_NUM_LANES-1:0]                 i_sts_errsotsynchs_tgl,
  input  wire  [PARA_NUM_LANES-1:0]                 i_sts_erreotsync_tgl,
  input  wire  [PARA_NUM_LANES-1:0]                 i_sts_hs_rx_timeout_tgl,
  input  wire  [PARA_NUM_LANES-1:0]                 i_sts_erresc_tgl,
  input  wire  [PARA_NUM_LANES-1:0]                 i_sts_esc_timeout_tgl,
  input  wire                                       i_sts_cl_abort_tgl,

  // PPI reset and lane enables, Table 5-4 (REQ-407, REQ-436 to REQ-438)
  input  wire                                       i_phy_core_rst,
  input  wire                                       i_cl_enable,
  input  wire  [PARA_NUM_LANES-1:0]                 i_dl_enable
);

  // Internal signal declarations
  logic [LPARA_ADDR_W-1:0]                          w_csr_paddr;
  logic [LPARA_DATA_W-1:0]                          w_csr_prdata;
  logic [LPARA_DATA_W-1:0]                          w_prdata_mask;
  logic                                             w_cfg_lane_sel;
  logic                                             w_reg_wr_en;
  logic [LPARA_ADDR_W-1:0]                          w_reg_wr_addr;
  logic [LPARA_MAP_W-1:0]                           w_lane_map;
  logic [LPARA_MAX_LANES-1:0]                       w_lane_pol;
  logic [LPARA_CFG_LANE_W-1:0]                      w_lane_rd_keep;
  logic [LPARA_MAX_LANES-1:0][LPARA_STATE_W-1:0]    w_dl_state;
  logic [LPARA_LANE_EVENTS-1:0][PARA_NUM_LANES-1:0] w_lane_toggle;
  logic [LPARA_LANE_EVENTS-1:0][PARA_NUM_LANES-1:0] w_rst_n_event_clear;
  logic [LPARA_FLAG_NUM-1:0]                        w_flag_set;
  logic [LPARA_FLAG_NUM-1:0][LPARA_CNT_FIELD_W-1:0] w_cnt_field;
  logic [PARA_CNT_WIDTH-1:0]                        w_cl_abort_cnt;
  logic                                             w_rst_n_core_clear;
  logic [PARA_NUM_LANES-1:0]                        w_rst_n_lane_clear;

  // Address of the register file (REQ-403): paddr with bits 1:0 forced to 0, so that they are
  // ignored for every register, and a read or write of an address without a register returns
  // 0 or is ignored by the register file (REQ-406).
  assign w_csr_paddr = {i_apb_paddr[LPARA_ADDR_W-1:LPARA_WORD_LSB], {LPARA_WORD_LSB{1'b0}}};

  // Read data (REQ-408, REQ-413, REQ-423): the register file returns the values of the first
  // access cycle. While paddr (bits 1:0 ignored) is the offset of CFG_LANE, prdata keeps only
  // the lane_map and lane_pol bits that chapter 6 keeps for PARA_NUM_LANES; any other register
  // passes unchanged. paddr is stable through the access, so the mask applies when prdata is
  // sampled. At 4 lanes the mask keeps all 12 bits of CFG_LANE.
  assign w_cfg_lane_sel = (w_csr_paddr == LPARA_CFG_LANE_OFFSET);
  assign w_prdata_mask  = w_cfg_lane_sel ? $bits(w_prdata_mask)'(w_lane_rd_keep) : '1;
  assign o_apb_prdata   = w_csr_prdata & w_prdata_mask;

  // Lane polarity output (REQ-429): the low PARA_NUM_LANES bits of lane_pol.
  assign o_cfg_lane_pol = w_lane_pol[PARA_NUM_LANES-1:0];

  // Status toggles by event kind (REQ-212, REQ-410, REQ-432, REQ-433, REQ-434): kind k is the
  // group of sticky flag bits 4k+3 to 4k and the counter register at 0x24 + 4k.
  assign w_lane_toggle = {i_sts_esc_timeout_tgl, i_sts_erresc_tgl, i_sts_hs_rx_timeout_tgl,
                          i_sts_erreotsync_tgl, i_sts_errsotsynchs_tgl, i_sts_errsoths_tgl};

  // Clear of each destination half (REQ-396, REQ-397): the SoT error, SoT sync error and EoT
  // sync error channels of lane x take lane clear x; the HS receive timeout, escape error and
  // escape timeout channels take the core clear.
  assign w_rst_n_event_clear =
    {{LPARA_CORE_CLEAR_EVENTS{{PARA_NUM_LANES{w_rst_n_core_clear}}}},
     {LPARA_LANE_CLEAR_EVENTS{w_rst_n_lane_clear}}};

  // Lane fields of the register file, per lane of the register file (REQ-055, REQ-216,
  // REQ-408, REQ-413, REQ-414, REQ-428, REQ-431). For a lane below PARA_NUM_LANES: its data-lane
  // state goes to STS_STATE without a synchronizer (a read during a change returns the old or
  // the new state); its lane_map field keeps the low log2(PARA_NUM_LANES) bits in prdata and in
  // cfg_lane_map, whose field is the low PARA_LANE_SEL_W bits; its lane_pol bit is kept. For a
  // lane at or above PARA_NUM_LANES the state input is 0 and its CFG_LANE bits read 0.
  for (genvar gen_lane_idx = 0; gen_lane_idx < LPARA_MAX_LANES; gen_lane_idx++) begin : gen_lane
    if (gen_lane_idx < PARA_NUM_LANES) begin : gen_lane_on
      logic [LPARA_MAP_FIELD_W-1:0] w_map_field;

      assign w_dl_state[gen_lane_idx] =
        i_sts_dl_state[gen_lane_idx*LPARA_STATE_W +: LPARA_STATE_W];
      assign w_lane_rd_keep[gen_lane_idx*LPARA_MAP_FIELD_W +: LPARA_MAP_FIELD_W] =
        LPARA_MAP_KEEP[LPARA_MAP_FIELD_W-1:0];
      assign w_lane_rd_keep[LPARA_POL_LSB+gen_lane_idx] = 1'b1;
      assign w_map_field =
        w_lane_map[gen_lane_idx*LPARA_MAP_FIELD_W +: LPARA_MAP_FIELD_W] &
        LPARA_MAP_KEEP[LPARA_MAP_FIELD_W-1:0];
      assign o_cfg_lane_map[gen_lane_idx*PARA_LANE_SEL_W +: PARA_LANE_SEL_W] =
        w_map_field[PARA_LANE_SEL_W-1:0];
    end else begin : gen_lane_off
      assign w_dl_state[gen_lane_idx] = '0;
      assign w_lane_rd_keep[gen_lane_idx*LPARA_MAP_FIELD_W +: LPARA_MAP_FIELD_W] = '0;
      assign w_lane_rd_keep[LPARA_POL_LSB+gen_lane_idx] = 1'b0;
    end
  end

  // Counter field of the aborted clock-lane request (REQ-411, REQ-440): the counter enters the
  // low bits of its 8-bit field, the other bits are 0.
  assign w_cnt_field[LPARA_CL_ABORT_IDX] =
    $bits(w_cnt_field[LPARA_CL_ABORT_IDX])'(w_cl_abort_cnt);

  // Register file (REQ-210, REQ-214, REQ-400, REQ-401, REQ-402, REQ-406, REQ-409, REQ-410,
  // REQ-411, REQ-412, REQ-414, REQ-420, REQ-422, REQ-423, REQ-424 to REQ-427, REQ-430): one
  // clock (pclk) and one reset (presetn) for the bus and the registers; every write writes the
  // 32 bits; no protection check and no error response, so pslverr stays Low; pready is High in
  // the second access cycle. It has no field for the deskew bypass (R1). Its sticky flag
  // outputs and its read event are not used: the flags are read through prdata only.
  m_ftel_dphy_rx_csr #(
    .PARA_ASYNCHRONOUS (LPARA_CSR_ASYNCHRONOUS)
  ) u_ftel_dphy_rx_csr (
    .i_clk_apb                             (i_clk_apb),
    .i_rst_n_apb                           (i_rst_n_apb),
    .i_clk_reg                             (i_clk_apb),
    .i_rst_n_reg                           (i_rst_n_apb),
    .i_apb_psel                            (i_apb_psel),
    .i_apb_penable                         (i_apb_penable),
    .i_apb_pwrite                          (i_apb_pwrite),
    .i_apb_paddr                           (w_csr_paddr),
    .i_apb_pwdata                          (i_apb_pwdata),
    .i_apb_pstrb                           ('1),
    .i_apb_pprot                           ('0),
    .o_apb_pready                          (o_apb_pready),
    .o_apb_pslverr                         (o_apb_pslverr),
    .o_apb_prdata                          (w_csr_prdata),
    .i_protect_en                          (1'b0),
    .i_slverr_en                           (1'b0),
    .o_reg_rd_en                           (),
    .o_reg_rd_addr                         (),
    .o_reg_wr_en                           (w_reg_wr_en),
    .o_reg_wr_addr                         (w_reg_wr_addr),
    .o_cfg_hs_settle_hs_settle_cyc         (o_cfg_hs_settle_cyc),
    .o_cfg_clk_settle_clk_settle_cyc       (o_cfg_clk_settle_cyc),
    .o_cfg_tinit_tinit_cyc                 (o_cfg_tinit_cyc),
    .o_cfg_hs_rx_timeout_hs_rx_timeout_cyc (o_cfg_hs_rx_timeout_cyc),
    .o_cfg_esc_timeout_esc_timeout_cyc     (o_cfg_esc_timeout_cyc),
    .o_cfg_eot_skip_eot_skip_bytes         (o_cfg_eot_skip_bytes),
    .o_cfg_lane_lane_pol                   (w_lane_pol),
    .o_cfg_lane_lane_map                   (w_lane_map),
    .i_sts_state_dl_state_3                (w_dl_state[3]),
    .i_sts_state_dl_state_2                (w_dl_state[2]),
    .i_sts_state_dl_state_1                (w_dl_state[1]),
    .i_sts_state_dl_state_0                (w_dl_state[0]),
    .i_sts_state_cl_state                  (i_sts_cl_state),
    .o_sts_sticky_cl_abort                 (),
    .i_hw_wdata_sts_sticky_cl_abort        (w_flag_set[LPARA_CL_ABORT_IDX]),
    .i_hw_we_sts_sticky_cl_abort           (w_flag_set[LPARA_CL_ABORT_IDX]),
    .o_sts_sticky_esc_timeout_3            (),
    .i_hw_wdata_sts_sticky_esc_timeout_3   (w_flag_set[23]),
    .i_hw_we_sts_sticky_esc_timeout_3      (w_flag_set[23]),
    .o_sts_sticky_esc_timeout_2            (),
    .i_hw_wdata_sts_sticky_esc_timeout_2   (w_flag_set[22]),
    .i_hw_we_sts_sticky_esc_timeout_2      (w_flag_set[22]),
    .o_sts_sticky_esc_timeout_1            (),
    .i_hw_wdata_sts_sticky_esc_timeout_1   (w_flag_set[21]),
    .i_hw_we_sts_sticky_esc_timeout_1      (w_flag_set[21]),
    .o_sts_sticky_esc_timeout_0            (),
    .i_hw_wdata_sts_sticky_esc_timeout_0   (w_flag_set[20]),
    .i_hw_we_sts_sticky_esc_timeout_0      (w_flag_set[20]),
    .o_sts_sticky_erresc_3                 (),
    .i_hw_wdata_sts_sticky_erresc_3        (w_flag_set[19]),
    .i_hw_we_sts_sticky_erresc_3           (w_flag_set[19]),
    .o_sts_sticky_erresc_2                 (),
    .i_hw_wdata_sts_sticky_erresc_2        (w_flag_set[18]),
    .i_hw_we_sts_sticky_erresc_2           (w_flag_set[18]),
    .o_sts_sticky_erresc_1                 (),
    .i_hw_wdata_sts_sticky_erresc_1        (w_flag_set[17]),
    .i_hw_we_sts_sticky_erresc_1           (w_flag_set[17]),
    .o_sts_sticky_erresc_0                 (),
    .i_hw_wdata_sts_sticky_erresc_0        (w_flag_set[16]),
    .i_hw_we_sts_sticky_erresc_0           (w_flag_set[16]),
    .o_sts_sticky_hs_rx_timeout_3          (),
    .i_hw_wdata_sts_sticky_hs_rx_timeout_3 (w_flag_set[15]),
    .i_hw_we_sts_sticky_hs_rx_timeout_3    (w_flag_set[15]),
    .o_sts_sticky_hs_rx_timeout_2          (),
    .i_hw_wdata_sts_sticky_hs_rx_timeout_2 (w_flag_set[14]),
    .i_hw_we_sts_sticky_hs_rx_timeout_2    (w_flag_set[14]),
    .o_sts_sticky_hs_rx_timeout_1          (),
    .i_hw_wdata_sts_sticky_hs_rx_timeout_1 (w_flag_set[13]),
    .i_hw_we_sts_sticky_hs_rx_timeout_1    (w_flag_set[13]),
    .o_sts_sticky_hs_rx_timeout_0          (),
    .i_hw_wdata_sts_sticky_hs_rx_timeout_0 (w_flag_set[12]),
    .i_hw_we_sts_sticky_hs_rx_timeout_0    (w_flag_set[12]),
    .o_sts_sticky_erreotsync_3             (),
    .i_hw_wdata_sts_sticky_erreotsync_3    (w_flag_set[11]),
    .i_hw_we_sts_sticky_erreotsync_3       (w_flag_set[11]),
    .o_sts_sticky_erreotsync_2             (),
    .i_hw_wdata_sts_sticky_erreotsync_2    (w_flag_set[10]),
    .i_hw_we_sts_sticky_erreotsync_2       (w_flag_set[10]),
    .o_sts_sticky_erreotsync_1             (),
    .i_hw_wdata_sts_sticky_erreotsync_1    (w_flag_set[9]),
    .i_hw_we_sts_sticky_erreotsync_1       (w_flag_set[9]),
    .o_sts_sticky_erreotsync_0             (),
    .i_hw_wdata_sts_sticky_erreotsync_0    (w_flag_set[8]),
    .i_hw_we_sts_sticky_erreotsync_0       (w_flag_set[8]),
    .o_sts_sticky_errsotsynchs_3           (),
    .i_hw_wdata_sts_sticky_errsotsynchs_3  (w_flag_set[7]),
    .i_hw_we_sts_sticky_errsotsynchs_3     (w_flag_set[7]),
    .o_sts_sticky_errsotsynchs_2           (),
    .i_hw_wdata_sts_sticky_errsotsynchs_2  (w_flag_set[6]),
    .i_hw_we_sts_sticky_errsotsynchs_2     (w_flag_set[6]),
    .o_sts_sticky_errsotsynchs_1           (),
    .i_hw_wdata_sts_sticky_errsotsynchs_1  (w_flag_set[5]),
    .i_hw_we_sts_sticky_errsotsynchs_1     (w_flag_set[5]),
    .o_sts_sticky_errsotsynchs_0           (),
    .i_hw_wdata_sts_sticky_errsotsynchs_0  (w_flag_set[4]),
    .i_hw_we_sts_sticky_errsotsynchs_0     (w_flag_set[4]),
    .o_sts_sticky_errsoths_3               (),
    .i_hw_wdata_sts_sticky_errsoths_3      (w_flag_set[3]),
    .i_hw_we_sts_sticky_errsoths_3         (w_flag_set[3]),
    .o_sts_sticky_errsoths_2               (),
    .i_hw_wdata_sts_sticky_errsoths_2      (w_flag_set[2]),
    .i_hw_we_sts_sticky_errsoths_2         (w_flag_set[2]),
    .o_sts_sticky_errsoths_1               (),
    .i_hw_wdata_sts_sticky_errsoths_1      (w_flag_set[1]),
    .i_hw_we_sts_sticky_errsoths_1         (w_flag_set[1]),
    .o_sts_sticky_errsoths_0               (),
    .i_hw_wdata_sts_sticky_errsoths_0      (w_flag_set[0]),
    .i_hw_we_sts_sticky_errsoths_0         (w_flag_set[0]),
    .i_cnt_errsoths_cnt_3                  (w_cnt_field[3]),
    .i_cnt_errsoths_cnt_2                  (w_cnt_field[2]),
    .i_cnt_errsoths_cnt_1                  (w_cnt_field[1]),
    .i_cnt_errsoths_cnt_0                  (w_cnt_field[0]),
    .i_cnt_errsotsynchs_cnt_3              (w_cnt_field[7]),
    .i_cnt_errsotsynchs_cnt_2              (w_cnt_field[6]),
    .i_cnt_errsotsynchs_cnt_1              (w_cnt_field[5]),
    .i_cnt_errsotsynchs_cnt_0              (w_cnt_field[4]),
    .i_cnt_erreotsync_cnt_3                (w_cnt_field[11]),
    .i_cnt_erreotsync_cnt_2                (w_cnt_field[10]),
    .i_cnt_erreotsync_cnt_1                (w_cnt_field[9]),
    .i_cnt_erreotsync_cnt_0                (w_cnt_field[8]),
    .i_cnt_hs_rx_timeout_cnt_3             (w_cnt_field[15]),
    .i_cnt_hs_rx_timeout_cnt_2             (w_cnt_field[14]),
    .i_cnt_hs_rx_timeout_cnt_1             (w_cnt_field[13]),
    .i_cnt_hs_rx_timeout_cnt_0             (w_cnt_field[12]),
    .i_cnt_erresc_cnt_3                    (w_cnt_field[19]),
    .i_cnt_erresc_cnt_2                    (w_cnt_field[18]),
    .i_cnt_erresc_cnt_1                    (w_cnt_field[17]),
    .i_cnt_erresc_cnt_0                    (w_cnt_field[16]),
    .i_cnt_esc_timeout_cnt_3               (w_cnt_field[23]),
    .i_cnt_esc_timeout_cnt_2               (w_cnt_field[22]),
    .i_cnt_esc_timeout_cnt_1               (w_cnt_field[21]),
    .i_cnt_esc_timeout_cnt_0               (w_cnt_field[20]),
    .i_cnt_cl_abort_cnt                    (w_cnt_field[LPARA_CL_ABORT_IDX])
  );

  // Clears of the destination halves (REQ-394, REQ-396, REQ-397, REQ-398, REQ-436, REQ-437,
  // REQ-438): phy_core_rst, cl_enable and dl_enable change at any time and enter only through
  // the cells of this module.
  m_ftel_dphy_rx_cfg_status_clr #(
    .PARA_NUM_LANES (PARA_NUM_LANES)
  ) u_ftel_dphy_rx_cfg_status_clr (
    .i_clk_apb          (i_clk_apb),
    .i_rst_n_apb        (i_rst_n_apb),
    .i_phy_core_rst     (i_phy_core_rst),
    .i_cl_enable        (i_cl_enable),
    .i_dl_enable        (i_dl_enable),
    .o_rst_n_core_clear (w_rst_n_core_clear),
    .o_rst_n_lane_clear (w_rst_n_lane_clear)
  );

  // Event channels of the data lanes (REQ-212, REQ-215, REQ-410, REQ-411, REQ-439): channel
  // (k, x) takes status toggle kind k of lane x, sets sticky flag bit 4k+x through the hardware
  // write of the register file and fills counter field x of the counter register of kind k.
  // Its counter is cleared by a write of 1 to its flag bit (bit 4k+x of pwdata). For a lane at
  // or above PARA_NUM_LANES there is no channel: its flag is never set, so it reads 0 and a
  // write of 1 to it changes nothing, and its counter field reads 0 (REQ-408).
  for (genvar gen_kind_idx = 0; gen_kind_idx < LPARA_LANE_EVENTS; gen_kind_idx++)
  begin : gen_event_kind
    for (genvar gen_lane_idx = 0; gen_lane_idx < LPARA_MAX_LANES; gen_lane_idx++)
    begin : gen_event_lane
      localparam logic [31:0] LPARA_FLAG_IDX = gen_kind_idx * LPARA_MAX_LANES + gen_lane_idx;

      if (gen_lane_idx < PARA_NUM_LANES) begin : gen_lane_on
        logic [PARA_CNT_WIDTH-1:0] w_cnt;

        m_ftel_dphy_rx_cfg_status_evt #(
          .PARA_CNT_WIDTH (PARA_CNT_WIDTH)
        ) u_ftel_dphy_rx_cfg_status_evt (
          .i_clk_apb       (i_clk_apb),
          .i_rst_n_apb     (i_rst_n_apb),
          .i_rst_n_dst     (w_rst_n_event_clear[gen_kind_idx][gen_lane_idx]),
          .i_sts_toggle    (w_lane_toggle[gen_kind_idx][gen_lane_idx]),
          .i_reg_wr_en     (w_reg_wr_en),
          .i_reg_wr_addr   (w_reg_wr_addr),
          .i_flag_wr_data  (i_apb_pwdata[LPARA_FLAG_IDX]),
          .o_event         (w_flag_set[LPARA_FLAG_IDX]),
          .o_cnt           (w_cnt)
        );

        assign w_cnt_field[LPARA_FLAG_IDX] = $bits(w_cnt_field[LPARA_FLAG_IDX])'(w_cnt);
      end else begin : gen_lane_off
        assign w_flag_set[LPARA_FLAG_IDX] = 1'b0;
        assign w_cnt_field[LPARA_FLAG_IDX] = '0;
      end
    end
  end

  // Event channel of the aborted clock-lane request (REQ-212, REQ-215, REQ-397, REQ-410,
  // REQ-435, REQ-440): sticky flag bit 24, counter CNT_CL_ABORT, destination half held in
  // reset by the core clear.
  m_ftel_dphy_rx_cfg_status_evt #(
    .PARA_CNT_WIDTH (PARA_CNT_WIDTH)
  ) u_ftel_dphy_rx_cfg_status_evt (
    .i_clk_apb       (i_clk_apb),
    .i_rst_n_apb     (i_rst_n_apb),
    .i_rst_n_dst     (w_rst_n_core_clear),
    .i_sts_toggle    (i_sts_cl_abort_tgl),
    .i_reg_wr_en     (w_reg_wr_en),
    .i_reg_wr_addr   (w_reg_wr_addr),
    .i_flag_wr_data  (i_apb_pwdata[LPARA_CL_ABORT_IDX]),
    .o_event         (w_flag_set[LPARA_CL_ABORT_IDX]),
    .o_cnt           (w_cl_abort_cnt)
  );

  // Parameter checks (REQ-030, REQ-393, REQ-419): elaboration fails for a PARA_NUM_LANES other
  // than 1, 2 or 4, a PARA_CNT_WIDTH outside 1 to 8, or a PARA_LANE_SEL_W that is not 1 at 1 or
  // 2 lanes and 2 at 4 lanes (Part 4, section 2). These are elaboration system tasks.
  if ((PARA_NUM_LANES != 32'd1) && (PARA_NUM_LANES != 32'd2) && (PARA_NUM_LANES != 32'd4))
  begin : gen_check_num_lanes
    $fatal(1, "m_ftel_dphy_rx_cfg_status: PARA_NUM_LANES must be 1, 2 or 4");
  end
  if ((PARA_CNT_WIDTH < 32'd1) || (PARA_CNT_WIDTH > LPARA_CNT_FIELD_W)) begin : gen_check_cnt_width
    $fatal(1, "m_ftel_dphy_rx_cfg_status: PARA_CNT_WIDTH must be 1 to 8");
  end
  if (PARA_LANE_SEL_W != LPARA_SEL_W_EXPECTED) begin : gen_check_lane_sel_w
    $fatal(1, "m_ftel_dphy_rx_cfg_status: PARA_LANE_SEL_W must be 1 at 1 or 2 lanes, else 2");
  end

endmodule
