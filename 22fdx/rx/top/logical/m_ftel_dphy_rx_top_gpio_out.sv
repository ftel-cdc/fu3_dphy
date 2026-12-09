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
// Module          : m_ftel_dphy_rx_top_gpio_out
// Description     : GPIO Output (Block No. 6 of the macro): per data lane, the 3-bit code of the
//                   six HS flags (Table 4-3), the multiplexer of the 8 data pins (the byte with
//                   codes 100, 101 and 110, else the 8 LP flags of Table 4-4, ADR-003 A) and the
//                   Stop pin; input and output registers on rxbyteclkhs, the LP flags, stopstate_x
//                   and gpio_out_en through PARA_SYNC_STAGES flip-flops each; the forwarded byte
//                   clock through a second clock-gating cell, stopped Low by gpio_out_en without a
//                   glitch.
// Parent          : m_ftel_dphy_rx_top_wrap
// HAS             : draft v0.5, §4.1, Table 4-2, §4.2, §4.7, Tables 4-3 and 4-4, §5.2, Figure 5-1,
//                   ADR-003, Table B-1 (HAS of the macro)
// Clock domains   : byte
// REQ-IDs         : none (the HAS of the macro gives no REQ-IDs)
// OPEN            : none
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
module m_ftel_dphy_rx_top_gpio_out
  import ftel_dphy_rx_pkg::*;
  import ftel_dphy_rx_top_pkg::*;
#(
  // Data lanes of the macro (Table 3-1)
  parameter int PARA_NUM_LANES   = 4,
  // Flip-flops of each synchronizer into rxbyteclkhs (Table 3-1)
  parameter int PARA_SYNC_STAGES = 2
) (
  // ---- clock / reset ----
  input  logic                                          i_byte_clk,
  input  logic                                          i_byte_rst_n,
  // ---- control: gpio_out_en of Block No. 5, a core_clk level ----
  input  logic                                          i_gpio_out_en,
  // ---- data in: HS outputs of the PPI, rxbyteclkhs ----
  input  logic [PARA_NUM_LANES-1:0][C_LANE_DATA_W-1:0]       i_rxdatahs,
  input  logic [PARA_NUM_LANES-1:0]                     i_rxvalidhs,
  input  logic [PARA_NUM_LANES-1:0]                     i_rxactivehs,
  input  logic [PARA_NUM_LANES-1:0]                     i_rxsynchs,
  input  logic [PARA_NUM_LANES-1:0]                     i_rxskewcalhs,
  input  logic [PARA_NUM_LANES-1:0]                     i_errsoths,
  input  logic [PARA_NUM_LANES-1:0]                     i_errsotsynchs,
  // ---- data in: LP flags and stopstate of the PPI, core_clk levels ----
  input  logic [PARA_NUM_LANES-1:0]                     i_stopstate,
  input  logic [PARA_NUM_LANES-1:0]                     i_ulpsactivenot,
  input  logic [PARA_NUM_LANES-1:0]                     i_rxulpsesc,
  input  logic [PARA_NUM_LANES-1:0][C_NUM_TRIGGERS-1:0] i_rxtriggeresc,
  input  logic [PARA_NUM_LANES-1:0]                     i_erresc,
  input  logic [PARA_NUM_LANES-1:0]                     i_errcontrol,
  // ---- data out: GPIO pins ----
  output logic                                          o_rxbyteclkhs,
  output logic [PARA_NUM_LANES-1:0][C_LANE_DATA_W-1:0]       o_lane_data,
  output logic [PARA_NUM_LANES-1:0][C_LANE_CODE_W-1:0]       o_lane_code,
  output logic [PARA_NUM_LANES-1:0]                     o_lane_stop
);

  // HS flags of one lane, {rxvalidhs, rxactivehs, rxsynchs, rxskewcalhs, errsoths, errsotsynchs}.
  localparam int C_FLAG_W = 6;
  // Combinations of Table 4-3 (the flags listed High, the others Low) and their codes.
  localparam logic [C_FLAG_W-1:0] C_FLAGS_NONE      = 6'b000000;
  localparam logic [C_FLAG_W-1:0] C_FLAGS_ACTIVE    = 6'b010000;
  localparam logic [C_FLAG_W-1:0] C_FLAGS_SKEWCAL   = 6'b000100;
  localparam logic [C_FLAG_W-1:0] C_FLAGS_SYNCERR   = 6'b010001;
  localparam logic [C_FLAG_W-1:0] C_FLAGS_BYTE      = 6'b110000;
  localparam logic [C_FLAG_W-1:0] C_FLAGS_FIRST     = 6'b111000;
  localparam logic [C_FLAG_W-1:0] C_FLAGS_FIRST_ERR = 6'b111010;
  localparam logic [C_LANE_CODE_W-1:0] C_CODE_NONE       = 3'b000;
  localparam logic [C_LANE_CODE_W-1:0] C_CODE_ACTIVE     = 3'b001;
  localparam logic [C_LANE_CODE_W-1:0] C_CODE_SKEWCAL    = 3'b010;
  localparam logic [C_LANE_CODE_W-1:0] C_CODE_SYNCERR    = 3'b011;
  localparam logic [C_LANE_CODE_W-1:0] C_CODE_BYTE       = 3'b100;
  localparam logic [C_LANE_CODE_W-1:0] C_CODE_FIRST      = 3'b101;
  localparam logic [C_LANE_CODE_W-1:0] C_CODE_FIRST_ERR  = 3'b110;
  localparam logic [C_LANE_CODE_W-1:0] C_CODE_OTHER      = 3'b111;
  // LP flags on the data pins of one lane (Table 4-4): 8 of the 9 LP flags.
  localparam int C_LP_W   = C_LANE_DATA_W;

  logic w_gpio_out_en_sync;

  // HAS §4.1, Table 4-2: gpio_out_en into rxbyteclkhs. Out of reset the synchronizer reads 0, so
  // the pins stay Low and the forwarded clock stopped until the second byte clock edge after
  // the release of the byte reset (§4.2).
  // CDC_CROSSING: core -> byte: gpio_out_en (HAS §4.1, Table 4-2)
  m_ftel_dphy_rx_sync #(
    .PARA_LEVELS (PARA_SYNC_STAGES)
  ) u_sync_gpio_out_en_0 (
    .i_clk      (i_byte_clk),
    .i_rstn     (i_byte_rst_n),
    .i_data_in  (i_gpio_out_en),
    .o_data_out (w_gpio_out_en_sync)
  );

  // HAS §4.7, §5.2: the forwarded byte clock, rxbyteclkhs through the clock-gating cell of the
  // receiver core, not inverted; gpio_out_en = 0 stops it Low without a glitch (V7): the cell
  // latches its enable while the clock is Low. The instance is a second instance of that cell,
  // named u_dont_touch_* so that synthesis keeps it (HAS Appendix A, P5).
  // §4.7 places this second clock-gating instance in Block No. 6, outside the clock structure of
  // the receiver core to which rtl_rule K12 limits that cell.
  m_ftel_dphy_rx_cg u_dont_touch_fwd_cg_0 (
    .i_clk     (i_byte_clk),
    .i_en      (w_gpio_out_en_sync),
    .i_scan_en (1'b0),
    .o_clk     (o_rxbyteclkhs)
  );

  for (genvar gl = 0; gl < PARA_NUM_LANES; gl++) begin : g_lane
    logic [C_FLAG_W-1:0] reg_flags;
    logic [C_LANE_DATA_W-1:0] reg_data;
    logic [C_LP_W-1:0]   reg_lp;
    logic                reg_stop;
    logic [C_LANE_DATA_W-1:0] reg_lane_data;
    logic [C_LANE_CODE_W-1:0] reg_lane_code;
    logic                reg_lane_stop;
    logic [C_LP_W-1:0]   w_lp;
    logic [C_LP_W-1:0]   w_lp_sync;
    logic                w_stop_sync;
    logic [C_LANE_CODE_W-1:0] w_code;
    logic                w_byte;
    logic [C_LANE_DATA_W-1:0] w_data;

    // HAS §4.7, Table 4-4: the LP flags of the lane in the order of the data pins, pin 7 to 0.
    assign w_lp = {i_errcontrol[gl], i_erresc[gl], i_rxtriggeresc[gl], i_rxulpsesc[gl],
                   i_ulpsactivenot[gl]};

    for (genvar gb = 0; gb < C_LP_W; gb++) begin : g_lp_sync
      // CDC_CROSSING: core -> byte: LP flag of the data pins (HAS §4.1, Table 4-2)
      m_ftel_dphy_rx_sync #(
        .PARA_LEVELS (PARA_SYNC_STAGES)
      ) u_sync_0 (
        .i_clk      (i_byte_clk),
        .i_rstn     (i_byte_rst_n),
        .i_data_in  (w_lp[gb]),
        .o_data_out (w_lp_sync[gb])
      );
    end

    // CDC_CROSSING: core -> byte: stopstate_x (HAS §4.1, Table 4-2)
    m_ftel_dphy_rx_sync #(
      .PARA_LEVELS (PARA_SYNC_STAGES)
    ) u_sync_stop_0 (
      .i_clk      (i_byte_clk),
      .i_rstn     (i_byte_rst_n),
      .i_data_in  (i_stopstate[gl]),
      .o_data_out (w_stop_sync)
    );

    // HAS §4.7: first register stage of the PPI, one byte clock; the synchronized LP flags and
    // stopstate pass the same stage, so their latency is PARA_SYNC_STAGES + 2 and that of the
    // bytes and the code 2 byte clocks (§4.7, Figure 5-1).
    always_ff @(posedge i_byte_clk or negedge i_byte_rst_n) begin : p_in
      if (!i_byte_rst_n) begin
        reg_flags <= '0;
        reg_data  <= '0;
        reg_lp    <= '0;
        reg_stop  <= 1'b0;
      end else begin
        reg_flags <= {i_rxvalidhs[gl], i_rxactivehs[gl], i_rxsynchs[gl], i_rxskewcalhs[gl],
                      i_errsoths[gl], i_errsotsynchs[gl]};
        reg_data  <= i_rxdatahs[gl];
        reg_lp    <= w_lp_sync;
        reg_stop  <= w_stop_sync;
      end
    end

    // HAS §4.7, Table 4-3: code of the six HS flags; every combination missing from the table
    // gives 111. The data pins carry the byte with codes 100, 101 and 110, else the LP flags.
    // SPEC-READ: "Bit 2 of the code is rxvalidhs_x" holds for the combinations of the table; an
    // unlisted combination gives 111 also with rxvalidhs_x Low, as the table and V3 require.
    always_comb begin : p_code
      w_code = C_CODE_OTHER;
      w_byte = 1'b0;
      case (reg_flags)
        C_FLAGS_NONE: begin
          w_code = C_CODE_NONE;
        end
        C_FLAGS_ACTIVE: begin
          w_code = C_CODE_ACTIVE;
        end
        C_FLAGS_SKEWCAL: begin
          w_code = C_CODE_SKEWCAL;
        end
        C_FLAGS_SYNCERR: begin
          w_code = C_CODE_SYNCERR;
        end
        C_FLAGS_BYTE: begin
          w_code = C_CODE_BYTE;
          w_byte = 1'b1;
        end
        C_FLAGS_FIRST: begin
          w_code = C_CODE_FIRST;
          w_byte = 1'b1;
        end
        C_FLAGS_FIRST_ERR: begin
          w_code = C_CODE_FIRST_ERR;
          w_byte = 1'b1;
        end
        default: begin
          w_code = C_CODE_OTHER;
          w_byte = 1'b0;
        end
      endcase
    end

    // HAS §4.7, ADR-003 A: the byte with a byte code, the LP flags with every other code.
    assign w_data = w_byte ? reg_data : reg_lp;

    // HAS §4.7, §5.2: output registers of data, code and Stop, all lanes on the same edge;
    // gpio_out_en = 0 holds them at 0. While rxbyteclkhs is stopped they keep their value.
    always_ff @(posedge i_byte_clk or negedge i_byte_rst_n) begin : p_out
      if (!i_byte_rst_n) begin
        reg_lane_data <= '0;
        reg_lane_code <= '0;
        reg_lane_stop <= 1'b0;
      end else if (!w_gpio_out_en_sync) begin
        reg_lane_data <= '0;
        reg_lane_code <= '0;
        reg_lane_stop <= 1'b0;
      end else begin
        reg_lane_data <= w_data;
        reg_lane_code <= w_code;
        reg_lane_stop <= reg_stop;
      end
    end

    // HAS §4.7, §5.2: the pins are the output registers.
    assign o_lane_data[gl] = reg_lane_data;
    assign o_lane_code[gl] = reg_lane_code;
    assign o_lane_stop[gl] = reg_lane_stop;
  end

endmodule
