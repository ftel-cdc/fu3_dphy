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
 * Description  : Event channel of Configuration and Status (Block No. 8), one per status event.
 *                It holds the destination half of the toggle synchronizer of the event (a level
 *                synchronizer of 2 flip-flops, a third flip-flop with the previous level and
 *                their XOR), the event pulse that sets the sticky flag through the hardware
 *                write of the register file, and the event counter of PARA_CNT_WIDTH bits.
 *                Clock: i_clk_apb (pclk, which is core_clk). Resets, both asynchronous and
 *                active Low: i_rst_n_apb (presetn) for the counter, i_rst_n_dst (the clear of
 *                the channel, which presetn also asserts) for the destination half.
 *                REQ-IDs: REQ-029, REQ-054, REQ-059, REQ-060, REQ-215, REQ-393, REQ-398,
 *                REQ-399, REQ-400, REQ-421, REQ-439, REQ-440, REQ-441.
 */
`timescale 1ns/1ps

module m_ftel_dphy_rx_cfg_status_evt #(
  // Parameter Description: width of the event counter, which saturates at all ones.
  // Parameter values: 1 to 8; default is 8.
  // Parameter unit: bit
  parameter logic [31:0] PARA_CNT_WIDTH = 32'd8,
  // Width of the byte address of the register file (Table 5-3).
  localparam logic [31:0] LPARA_ADDR_W = 32'd7,
  // Flip-flops of the level synchronizer of the destination half (Part 4, section 3).
  localparam logic [31:0] LPARA_SYNC_LEVELS = 32'd2,
  // Offset of STS_STICKY in the register map (Table 6-1).
  localparam logic [6:0] LPARA_STICKY_OFFSET = 7'h20
) (
  // Clock and resets: pclk is core_clk (REQ-029)
  input  wire                       i_clk_apb,
  input  wire                       i_rst_n_apb,
  input  wire                       i_rst_n_dst,

  // Status toggle from the source half in the receiver core
  input  wire                       i_sts_toggle,

  // Write event of the register file and the bit of this flag in pwdata
  input  wire                       i_reg_wr_en,
  input  wire  [LPARA_ADDR_W-1:0]   i_reg_wr_addr,
  input  wire                       i_flag_wr_data,

  // Event pulse to the hardware write of the sticky flag, and the event counter
  output logic                      o_event,
  output logic [PARA_CNT_WIDTH-1:0] o_cnt
);

  // Internal signal declarations
  logic                      w_toggle_sync;
  logic                      reg_toggle_delay;
  logic                      w_event;
  logic                      w_cnt_clear;
  logic [PARA_CNT_WIDTH-1:0] w_cnt_base;
  logic [PARA_CNT_WIDTH-1:0] w_cnt_nxt;
  logic [PARA_CNT_WIDTH-1:0] reg_cnt;

  // Edge detector of the toggle synchronizer (REQ-054, REQ-060): the XOR of the synchronized
  // level and the level of the previous cycle is High for one pclk cycle per change of the
  // toggle. While the clear of the channel is active both levels are 0, so a source toggle
  // cleared to 0 at the same time is never taken for an event (REQ-398, REQ-441).
  assign w_event = w_toggle_sync ^ reg_toggle_delay;

  // Outputs (REQ-215): the event pulse drives both the write enable and the write data of the
  // hardware write of the flag bit, so the flag is set at the end of the event cycle; in the
  // register file this write wins over a write of 1 to the same bit (REQ-399). The counter
  // goes to its field of the register file.
  assign o_event = w_event;
  assign o_cnt = reg_cnt;

  // Software clear of the counter (REQ-399, REQ-421): High in the cycle where the register
  // file writes STS_STICKY (the end of the first access cycle, the same edge that clears the
  // flag) with the bit of this flag at 1. Only the flag of this channel is involved.
  assign w_cnt_clear = i_reg_wr_en & (i_reg_wr_addr == LPARA_STICKY_OFFSET) & i_flag_wr_data;

  // Next counter value (REQ-215, REQ-393, REQ-399, REQ-439, REQ-440): the clear first gives 0,
  // then an event adds one unless the value is all ones, where the counter saturates. An event
  // in the cycle of the clear therefore makes the counter 1.
  assign w_cnt_base = w_cnt_clear ? '0 : reg_cnt;
  assign w_cnt_nxt  = (w_event & ~(&w_cnt_base)) ? $bits(w_cnt_nxt)'(w_cnt_base + 1'b1)
                                               : w_cnt_base;

  // Previous level of the toggle synchronizer (REQ-060): the third flip-flop of the destination
  // half, cleared with the synchronizer while the clear of the channel is Low (REQ-398).
  always_ff @(posedge i_clk_apb, negedge i_rst_n_dst) begin : p_ff_toggle_delay
    if (!i_rst_n_dst)
      reg_toggle_delay <= 1'b0;
    else
      reg_toggle_delay <= w_toggle_sync;
  end

  // Event counter (REQ-215, REQ-400): reset to 0 by presetn only, so a clear of the destination
  // half (phy_core_rst or a disabled lane) leaves the count as it is (REQ-398).
  always_ff @(posedge i_clk_apb, negedge i_rst_n_apb) begin : p_ff_cnt
    if (!i_rst_n_apb)
      reg_cnt <= '0;
    else
      reg_cnt <= w_cnt_nxt;
  end

  // Level synchronizer of the destination half (REQ-054, REQ-059, REQ-060): 2 flip-flops in
  // pclk, cleared while the clear of the channel is Low (REQ-398, REQ-441).
  m_ftel_dphy_rx_sync #(
    .PARA_LEVELS (LPARA_SYNC_LEVELS)
  ) u_ftel_dphy_rx_sync (
    .i_clk       (i_clk_apb),
    .i_rstn      (i_rst_n_dst),
    .i_data_in   (i_sts_toggle),
    .o_data_out  (w_toggle_sync)
  );

endmodule
