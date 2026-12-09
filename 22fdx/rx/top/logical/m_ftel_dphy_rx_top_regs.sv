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
// Module          : m_ftel_dphy_rx_top_regs
// Description     : Top Registers (Block No. 5 of the macro): APB subordinate with the registers of
//                   Table 6-2 at 0x000 to 0x014 (ID, PPI_CTRL, PHY_RST, GPIO_CTRL, PPI_STATUS,
//                   PPI_ESC_STATUS). Drives the PPI enables of the receiver core, the PHY reset of
//                   section 4.2 (phy_core_rst_n and its inverse for Block No. 3) and gpio_out_en;
//                   reads the PPI status through PARA_SYNC_STAGES flip-flops per bit. Written by
//                   hand: PHY_RST needs the RWSC access, which the register generator of the flow
//                   lacks.
// Parent          : m_ftel_dphy_rx_top_wrap
// HAS             : draft v0.5, §3, Table 3-1, §4.1, Table 4-2, §4.2, §4.6, §6, Tables 6-1 and 6-2
//                   (HAS of the macro)
// Clock domains   : core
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
module m_ftel_dphy_rx_top_regs
  import ftel_dphy_rx_pkg::*;
  import ftel_dphy_rx_top_pkg::*;
#(
  // Data lanes of the macro (Table 3-1)
  parameter int          PARA_NUM_LANES      = 4,
  // Flip-flops of each synchronizer of the PPI status (Table 3-1)
  parameter int          PARA_SYNC_STAGES    = 2,
  // Width of the PHY reset requested by PHY_RST, in core_clk cycles; at least 40 (Table 3-1)
  parameter int          PARA_PHY_RST_CYCLES = 64,
  // Value of register ID (Table 3-1)
  parameter logic [31:0] PARA_ID             = 32'h4452_0001
) (
  // ---- clock / reset ----
  input  logic                                          i_core_clk,
  input  logic                                          i_core_rst_n,
  // ---- APB subordinate ----
  input  logic                                          i_apb_psel,
  input  logic                                          i_apb_penable,
  input  logic                                          i_apb_pwrite,
  input  logic [C_APB_ADDR_W-1:0]                       i_apb_paddr,
  input  logic [C_APB_DATA_W-1:0]                       i_apb_pwdata,
  output logic [C_APB_DATA_W-1:0]                       o_apb_prdata,
  output logic                                          o_apb_pready,
  // ---- control: PPI enables, PHY reset, GPIO output enable ----
  output logic                                          o_cl_enable,
  output logic [PARA_NUM_LANES-1:0]                     o_dl_enable,
  output logic [PARA_NUM_LANES-1:0]                     o_forcerxmode,
  output logic                                          o_phy_core_rst_n,
  output logic                                          o_phy_core_rst,
  output logic                                          o_gpio_out_en,
  // ---- status: PPI of the receiver core, levels ----
  input  logic                                          i_init_done,
  input  logic                                          i_cl_stopstate,
  input  logic                                          i_cl_ulpsactivenot,
  input  logic                                          i_cl_rxclkactivehs,
  input  logic                                          i_cl_ulpsclknot,
  input  logic [PARA_NUM_LANES-1:0]                     i_stopstate,
  input  logic [PARA_NUM_LANES-1:0]                     i_ulpsactivenot,
  input  logic [PARA_NUM_LANES-1:0]                     i_rxulpsesc,
  input  logic [PARA_NUM_LANES-1:0][C_NUM_TRIGGERS-1:0] i_rxtriggeresc,
  input  logic [PARA_NUM_LANES-1:0]                     i_erresc,
  input  logic [PARA_NUM_LANES-1:0]                     i_errcontrol,
  input  logic [PARA_NUM_LANES-1:0]                     i_errsyncesc
);

  // Word addresses of Table 6-1 (byte address / 4).
  localparam int C_BYTE_LSB = 2;
  localparam int C_WORD_W   = C_APB_ADDR_W - C_BYTE_LSB;
  localparam logic [C_WORD_W-1:0] C_REG_ID             = C_WORD_W'(0);
  localparam logic [C_WORD_W-1:0] C_REG_PPI_CTRL       = C_WORD_W'(1);
  localparam logic [C_WORD_W-1:0] C_REG_PHY_RST        = C_WORD_W'(2);
  localparam logic [C_WORD_W-1:0] C_REG_GPIO_CTRL      = C_WORD_W'(3);
  localparam logic [C_WORD_W-1:0] C_REG_PPI_STATUS     = C_WORD_W'(4);
  localparam logic [C_WORD_W-1:0] C_REG_PPI_ESC_STATUS = C_WORD_W'(5);
  // Field positions of Table 6-2.
  localparam int C_CL_ENABLE_BIT     = 0;
  localparam int C_DL_ENABLE_LSB     = 4;
  localparam int C_FORCERXMODE_LSB   = 8;
  localparam int C_PHY_RST_BIT       = 0;
  localparam int C_GPIO_OUT_EN_BIT   = 0;
  localparam int C_STOPSTATE_LSB     = 8;
  localparam int C_ULPSACTIVENOT_LSB = 12;
  localparam int C_RXULPSESC_LSB     = 16;
  localparam int C_RXTRIGGERESC_LSB  = 0;
  localparam int C_ERRESC_LSB        = 16;
  localparam int C_ERRCONTROL_LSB    = 20;
  localparam int C_ERRSYNCESC_LSB    = 24;
  // PPI_STATUS bits 4:0: init_done, cl_stopstate, cl_ulpsactivenot, cl_rxclkactivehs,
  // cl_ulpsclknot (Table 6-2), in that order from bit 0.
  localparam int C_CL_STS_W          = 5;
  // Status bits synchronized (Table 6-2): the 5 above, then per data lane 6 single-bit flags
  // (stopstate, ulpsactivenot, rxulpsesc, erresc, errcontrol, errsyncesc) and rxtriggeresc.
  localparam int C_LANE_FLAGS        = 6;
  localparam int C_TRIG_W            = PARA_NUM_LANES * C_NUM_TRIGGERS;
  localparam int C_STS_W             = C_CL_STS_W + C_LANE_FLAGS * PARA_NUM_LANES + C_TRIG_W;
  // Counter of the PHY reset: counts the cycles of phy_rst_pulse after the first one.
  localparam int C_RST_CNT_W         = $clog2(PARA_PHY_RST_CYCLES);
  localparam logic [C_RST_CNT_W-1:0] C_RST_CNT_LAST = C_RST_CNT_W'(PARA_PHY_RST_CYCLES - 1);
  // Reset values of Table 6-1: GPIO_CTRL 0x0000_0001, PPI_CTRL 0x0000_0000.
  localparam logic C_GPIO_OUT_EN_RST = 1'b1;

  logic                                          reg_cl_enable;
  logic [PARA_NUM_LANES-1:0]                     reg_dl_enable;
  logic [PARA_NUM_LANES-1:0]                     reg_forcerxmode;
  logic                                          reg_gpio_out_en;
  logic                                          reg_phy_rst_pulse;
  logic [C_RST_CNT_W-1:0]                        reg_phy_rst_cnt;
  logic                                          reg_phy_core_rst_n;

  logic [C_WORD_W-1:0]                           w_word;
  logic                                          w_wr_en;
  logic                                          w_phy_rst_wr;
  logic                                          w_phy_rst_pulse_nxt;
  logic [C_RST_CNT_W-1:0]                        w_phy_rst_cnt_nxt;
  logic [C_STS_W-1:0]                            w_sts_async;
  logic [C_STS_W-1:0]                            w_sts_sync;
  logic [C_CL_STS_W-1:0]                         w_cl_sts_sync;
  logic [PARA_NUM_LANES-1:0]                     w_stopstate_sync;
  logic [PARA_NUM_LANES-1:0]                     w_ulpsactivenot_sync;
  logic [PARA_NUM_LANES-1:0]                     w_rxulpsesc_sync;
  logic [PARA_NUM_LANES-1:0][C_NUM_TRIGGERS-1:0] w_rxtriggeresc_sync;
  logic [PARA_NUM_LANES-1:0]                     w_erresc_sync;
  logic [PARA_NUM_LANES-1:0]                     w_errcontrol_sync;
  logic [PARA_NUM_LANES-1:0]                     w_errsyncesc_sync;
  logic [C_APB_DATA_W-1:0]                       w_prdata;

  // HAS §4.6, §6: the word address; a write happens in the access phase. Block No. 5 has no
  // wait state, so pready is always High.
  // SPEC-READ: the HAS gives the three-cycle access of Block No. 3 only (§4.5); Block No. 5 takes
  // the common APB access without wait state, which the manager of §4.6 accepts (it waits for
  // pready). Writes are full 32-bit words (APB3, no pstrb); pslverr is not a port (always 0).
  assign w_word       = i_apb_paddr[C_APB_ADDR_W-1:C_BYTE_LSB];
  assign w_wr_en      = i_apb_psel & i_apb_penable & i_apb_pwrite;
  assign w_phy_rst_wr = w_wr_en & (w_word == C_REG_PHY_RST) & i_apb_pwdata[C_PHY_RST_BIT];
  assign o_apb_pready = 1'b1;
  assign o_apb_prdata = w_prdata;

  // HAS §4.6, Table 6-2: control outputs from their registers.
  assign o_cl_enable   = reg_cl_enable;
  assign o_dl_enable   = reg_dl_enable;
  assign o_forcerxmode = reg_forcerxmode;
  assign o_gpio_out_en = reg_gpio_out_en;

  // HAS §4.2: phy_core_rst_n = rst_n AND NOT phy_rst_pulse, from one flip-flop so that the reset
  // of the receiver core carries no glitch; Block No. 3 takes phy_core_rst, its inverse (§4.5).
  // SPEC-READ: rst_n is taken as the core_clk reset of the macro (the pin through the reset
  // synchronizer of §4.2): asserted with the pin, released one core_clk cycle after that
  // synchronizer; the receiver core synchronizes the release again itself.
  assign o_phy_core_rst_n = reg_phy_core_rst_n;
  assign o_phy_core_rst   = ~reg_phy_core_rst_n;

  // HAS §4.6, Table 6-2: PHY_RST. A write of 1 starts phy_rst_pulse for PARA_PHY_RST_CYCLES
  // cycles of core_clk; a write of 1 during the pulse restarts the count; a write of 0 does nothing.
  always_comb begin : p_phy_rst_nxt
    w_phy_rst_pulse_nxt = reg_phy_rst_pulse;
    w_phy_rst_cnt_nxt   = reg_phy_rst_cnt;
    if (w_phy_rst_wr) begin
      w_phy_rst_pulse_nxt = 1'b1;
      w_phy_rst_cnt_nxt   = C_RST_CNT_LAST;
    end else if (reg_phy_rst_pulse) begin
      if (reg_phy_rst_cnt == '0) begin
        w_phy_rst_pulse_nxt = 1'b0;
      end else begin
        w_phy_rst_cnt_nxt = reg_phy_rst_cnt - C_RST_CNT_W'(1);
      end
    end
  end

  // HAS §4.2, §4.6: the pulse, its counter and the reset of the receiver core. A PHY reset keeps
  // every register of this block: they are reset by rst_n only.
  always_ff @(posedge i_core_clk or negedge i_core_rst_n) begin : p_phy_rst
    if (!i_core_rst_n) begin
      reg_phy_rst_pulse  <= 1'b0;
      reg_phy_rst_cnt    <= '0;
      reg_phy_core_rst_n <= 1'b0;
    end else begin
      reg_phy_rst_pulse  <= w_phy_rst_pulse_nxt;
      reg_phy_rst_cnt    <= w_phy_rst_cnt_nxt;
      reg_phy_core_rst_n <= ~w_phy_rst_pulse_nxt;
    end
  end

  // HAS §4.6, Table 6-2: PPI_CTRL (RW, reset 0: the receiver stays disabled until software
  // enables it) and GPIO_CTRL (RW, gpio_out_en High at reset).
  always_ff @(posedge i_core_clk or negedge i_core_rst_n) begin : p_ctrl
    if (!i_core_rst_n) begin
      reg_cl_enable   <= 1'b0;
      reg_dl_enable   <= '0;
      reg_forcerxmode <= '0;
      reg_gpio_out_en <= C_GPIO_OUT_EN_RST;
    end else if (w_wr_en) begin
      if (w_word == C_REG_PPI_CTRL) begin
        reg_cl_enable   <= i_apb_pwdata[C_CL_ENABLE_BIT];
        reg_dl_enable   <= i_apb_pwdata[C_DL_ENABLE_LSB +: PARA_NUM_LANES];
        reg_forcerxmode <= i_apb_pwdata[C_FORCERXMODE_LSB +: PARA_NUM_LANES];
      end
      if (w_word == C_REG_GPIO_CTRL) begin
        reg_gpio_out_en <= i_apb_pwdata[C_GPIO_OUT_EN_BIT];
      end
    end
  end

  // HAS §4.1, Table 4-2: the PPI status of PPI_STATUS and PPI_ESC_STATUS, one synchronizer per bit.
  assign w_sts_async = {i_errsyncesc, i_errcontrol, i_erresc, i_rxtriggeresc, i_rxulpsesc,
                        i_ulpsactivenot, i_stopstate, i_cl_ulpsclknot, i_cl_rxclkactivehs,
                        i_cl_ulpsactivenot, i_cl_stopstate, i_init_done};
  assign {w_errsyncesc_sync, w_errcontrol_sync, w_erresc_sync, w_rxtriggeresc_sync,
          w_rxulpsesc_sync, w_ulpsactivenot_sync, w_stopstate_sync, w_cl_sts_sync} = w_sts_sync;

  // HAS §6, Tables 6-1 and 6-2: read data. A word that holds no register, and every bit not
  // listed, reads 0.
  always_comb begin : p_rd_mux
    w_prdata = '0;
    case (w_word)
      C_REG_ID: begin
        w_prdata = PARA_ID;
      end
      C_REG_PPI_CTRL: begin
        w_prdata[C_CL_ENABLE_BIT]                       = reg_cl_enable;
        w_prdata[C_DL_ENABLE_LSB +: PARA_NUM_LANES]     = reg_dl_enable;
        w_prdata[C_FORCERXMODE_LSB +: PARA_NUM_LANES]   = reg_forcerxmode;
      end
      C_REG_PHY_RST: begin
        w_prdata[C_PHY_RST_BIT]                         = reg_phy_rst_pulse;
      end
      C_REG_GPIO_CTRL: begin
        w_prdata[C_GPIO_OUT_EN_BIT]                     = reg_gpio_out_en;
      end
      C_REG_PPI_STATUS: begin
        w_prdata[C_CL_STS_W-1:0]                        = w_cl_sts_sync;
        w_prdata[C_STOPSTATE_LSB +: PARA_NUM_LANES]     = w_stopstate_sync;
        w_prdata[C_ULPSACTIVENOT_LSB +: PARA_NUM_LANES] = w_ulpsactivenot_sync;
        w_prdata[C_RXULPSESC_LSB +: PARA_NUM_LANES]     = w_rxulpsesc_sync;
      end
      C_REG_PPI_ESC_STATUS: begin
        w_prdata[C_RXTRIGGERESC_LSB +: C_TRIG_W]        = w_rxtriggeresc_sync;
        w_prdata[C_ERRESC_LSB +: PARA_NUM_LANES]        = w_erresc_sync;
        w_prdata[C_ERRCONTROL_LSB +: PARA_NUM_LANES]    = w_errcontrol_sync;
        w_prdata[C_ERRSYNCESC_LSB +: PARA_NUM_LANES]    = w_errsyncesc_sync;
      end
      default: begin
        w_prdata = '0;
      end
    endcase
  end

  for (genvar gi = 0; gi < C_STS_W; gi++) begin : g_sts_sync
    // CDC_CROSSING: core -> core: PPI status bit of PPI_STATUS or PPI_ESC_STATUS (HAS §4.1, Table 4-2)
    m_ftel_dphy_rx_sync #(
      .PARA_LEVELS (PARA_SYNC_STAGES)
    ) u_sync_0 (
      .i_clk      (i_core_clk),
      .i_rstn     (i_core_rst_n),
      .i_data_in  (w_sts_async[gi]),
      .o_data_out (w_sts_sync[gi])
    );
  end

`ifndef SYNTHESIS
  initial begin : p_check
    if (PARA_PHY_RST_CYCLES < 40) $fatal(1, "m_ftel_dphy_rx_top_regs: PARA_PHY_RST_CYCLES must be >= 40");
  end
`endif
endmodule
