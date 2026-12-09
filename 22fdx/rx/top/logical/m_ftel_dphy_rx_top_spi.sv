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
// Module          : m_ftel_dphy_rx_top_spi
// Description     : SPI Subordinate (Block No. 4 of the macro): SPI mode 0 subordinate whose three
//                   input pins are sampled by core_clk after PARA_SYNC_STAGES flip-flops each
//                   (ADR-002 A), frames of Table 5-3, and the APB manager of Blocks No. 3 and 5
//                   with the address decoder of section 4.6 (Block No. 5 at 0x000 to 0x07C, Block
//                   No. 3 at 0x080 to 0x0FC, reads above return 0 and writes are ignored). The
//                   manager waits for pready.
// Parent          : m_ftel_dphy_rx_top_wrap
// HAS             : draft v0.5, §4.1, Table 4-2, §4.6, §5.4, Table 5-3, Figure 5-2, ADR-002, Table
//                   B-1 (HAS of the macro)
// Clock domains   : core
// REQ-IDs         : none (the HAS of the macro gives no REQ-IDs)
// OPEN            : T5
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
module m_ftel_dphy_rx_top_spi
  import ftel_dphy_rx_top_pkg::*;
#(
  // Flip-flops of each synchronizer of the SPI pins (Table 3-1)
  parameter int PARA_SYNC_STAGES = 2
) (
  // ---- clock / reset ----
  input  logic                    i_core_clk,
  input  logic                    i_core_rst_n,
  // ---- SPI pins (asynchronous to core_clk) ----
  input  logic                    i_spi_sck,
  input  logic                    i_spi_cs_n,
  input  logic                    i_spi_mosi,
  output logic                    o_spi_miso,
  output logic                    o_spi_miso_oe,
  // ---- APB manager: signals shared by the two subordinates ----
  output logic [C_APB_ADDR_W-1:0] o_apb_paddr,
  output logic                    o_apb_pwrite,
  output logic                    o_apb_penable,
  output logic [C_APB_DATA_W-1:0] o_apb_pwdata,
  // ---- APB manager: Block No. 5 (top registers) ----
  output logic                    o_apb_psel_top,
  input  logic [C_APB_DATA_W-1:0] i_apb_prdata_top,
  input  logic                    i_apb_pready_top,
  // ---- APB manager: Block No. 3 (configuration and status) ----
  output logic                    o_apb_psel_cfg,
  input  logic [C_APB_DATA_W-1:0] i_apb_prdata_cfg,
  input  logic                    i_apb_pready_cfg
);

  // Frame of Table 5-3: command byte (R/W bit and word address A[6:0]), then 32 data bits of a
  // write, or 8 turnaround bits and 32 data bits on MISO of a read; MSB first.
  localparam int C_CMD_BITS  = 8;
  localparam int C_TURN_BITS = 8;
  localparam int C_WR_BITS   = C_CMD_BITS + C_APB_DATA_W;
  localparam int C_RD_BITS   = C_CMD_BITS + C_TURN_BITS + C_APB_DATA_W;
  localparam int C_CNT_W     = $clog2(C_RD_BITS + 1);
  // Bit counts: the bit that samples A0, the bit that samples D0 of a write, the end of a
  // write and of a read frame, the first MISO data bit of a read (D31).
  localparam logic [C_CNT_W-1:0] C_CNT_A0         = C_CNT_W'(C_CMD_BITS - 1);
  localparam logic [C_CNT_W-1:0] C_CNT_D0         = C_CNT_W'(C_WR_BITS - 1);
  localparam logic [C_CNT_W-1:0] C_CNT_WR_END     = C_CNT_W'(C_WR_BITS);
  localparam logic [C_CNT_W-1:0] C_CNT_RD_END     = C_CNT_W'(C_RD_BITS);
  localparam logic [C_CNT_W-1:0] C_CNT_MISO_FIRST = C_CNT_W'(C_CMD_BITS + C_TURN_BITS);
  // Word address A[6:0]: A[6:5] selects the subordinate, A[4:0] is the word inside its window.
  localparam int C_WORD_W   = C_CMD_BITS - 1;
  localparam int C_BYTE_LSB = 2;
  localparam int C_BLK_W    = C_APB_ADDR_W - C_BYTE_LSB;
  localparam int C_SEL_W    = C_WORD_W - C_BLK_W;
  localparam logic [C_SEL_W-1:0] C_SEL_TOP = C_SEL_W'(0);
  localparam logic [C_SEL_W-1:0] C_SEL_CFG = C_SEL_W'(1);

  logic                    reg_sck_d;
  logic                    reg_cs_d;
  logic [C_CNT_W-1:0]      reg_bit_cnt;
  logic                    reg_rnw;
  logic [C_APB_DATA_W-1:0] reg_rx_shift;
  logic [C_WORD_W-1:0]     reg_addr;
  logic                    reg_psel;
  logic                    reg_penable;
  logic                    reg_pwrite;
  logic [C_APB_DATA_W-1:0] reg_tx_shift;
  logic                    reg_miso;

  logic                    w_spi_cs;
  logic                    w_sck_sync;
  logic                    w_cs_sync;
  logic                    w_mosi_sync;
  logic                    w_sck_rise;
  logic                    w_frame_start;
  logic                    w_bit_take;
  logic [C_CNT_W-1:0]      w_bit_cnt_nxt;
  logic                    w_miso_data;
  logic                    w_req_rd;
  logic                    w_req_wr;
  logic                    w_sel_top;
  logic                    w_sel_cfg;
  logic                    w_pready;
  logic [C_APB_DATA_W-1:0] w_prdata;
  logic                    w_rd_done;

  // HAS §4.6: spi_cs_n enters its synchronizer inverted, as the chip select active High.
  // SPEC-READ: the synchronizer resets to 0, so the synchronized chip select reads "not selected"
  // during and just after reset: spi_miso_oe stays Low and no frame starts falsely. Synchronizing
  // spi_cs_n itself would read "selected" (0) out of reset and drive the MISO pad.
  assign w_spi_cs = ~i_spi_cs_n;

  // HAS §4.6, Table 5-3: edges of the synchronized SCK and chip select. A frame starts at the
  // falling edge of the synchronized spi_cs_n. A bit is taken on a rising SCK edge inside a frame
  // up to the last bit of the frame: 40 for a write, 48 for a read; later bits are ignored.
  assign w_sck_rise    = w_sck_sync & ~reg_sck_d;
  assign w_frame_start = w_cs_sync & ~reg_cs_d;
  assign w_bit_take    = w_sck_rise & w_cs_sync & ~w_frame_start &
                         ((reg_bit_cnt < C_CNT_WR_END) | (reg_rnw & (reg_bit_cnt < C_CNT_RD_END)));
  assign w_bit_cnt_nxt = reg_bit_cnt + C_CNT_W'(1);

  // HAS §4.6, §5.4, Figure 5-2: after the rising edge that takes bit k, MISO carries bit k of
  // Table 5-3, which the controller samples at the next rising edge: Low for the 16 bits of the
  // command and the turnaround, then D31 to D0 of a read; Low in a write and after the frame.
  assign w_miso_data = reg_rnw & (w_bit_cnt_nxt >= C_CNT_MISO_FIRST) & (w_bit_cnt_nxt < C_CNT_RD_END);

  // HAS §4.6, Figure 5-2: the APB read starts at the SCK rising edge that samples A0; the APB
  // write after the 32nd data bit of a write. A frame cut by spi_cs_n before its last bit never
  // reaches the write request, so it issues no write.
  assign w_req_rd = w_bit_take & reg_rnw & (reg_bit_cnt == C_CNT_A0);
  assign w_req_wr = w_bit_take & ~reg_rnw & (reg_bit_cnt == C_CNT_D0);

  // HAS §4.6: address decoder of the APB, one manager and two subordinates. Byte address 4 x A:
  // words 0 to 31 select Block No. 5, words 32 to 63 Block No. 3; above 0x0FC no subordinate is
  // selected, the transfer ends at once, a read returns 0 and a write is ignored.
  // SPEC-READ: the decoder sits in this block (§4.6 lists it under the SPI subordinate, and the
  // wrapper holds no logic, P1); paddr is the byte address inside the 128-byte window of the
  // selected subordinate (7 bits), as the APB port of Block No. 3 takes it.
  assign w_sel_top      = (reg_addr[C_WORD_W-1:C_BLK_W] == C_SEL_TOP);
  assign w_sel_cfg      = (reg_addr[C_WORD_W-1:C_BLK_W] == C_SEL_CFG);
  assign o_apb_psel_top = reg_psel & w_sel_top;
  assign o_apb_psel_cfg = reg_psel & w_sel_cfg;
  assign o_apb_paddr    = {reg_addr[C_BLK_W-1:0], {C_BYTE_LSB{1'b0}}};
  assign o_apb_pwrite   = reg_pwrite;
  assign o_apb_penable  = reg_penable;
  // The data of a write is the receive shift register: it holds D31 to D0 from the 40th bit
  // until the next frame shifts, which Table B-1 places after the end of the APB write.
  assign o_apb_pwdata   = reg_rx_shift;

  // HAS §4.6: pready and prdata of the selected subordinate; none selected: ready, data 0.
  always_comb begin : p_rd_mux
    w_pready = 1'b1;
    w_prdata = '0;
    if (w_sel_top) begin
      w_pready = i_apb_pready_top;
      w_prdata = i_apb_prdata_top;
    end else if (w_sel_cfg) begin
      w_pready = i_apb_pready_cfg;
      w_prdata = i_apb_prdata_cfg;
    end
  end

  // HAS §4.6: end of an APB read, when pready is High in the access phase.
  assign w_rd_done = reg_psel & reg_penable & w_pready & ~reg_pwrite;

  // HAS §4.6: spi_miso_oe is High while the synchronized spi_cs_n is Low.
  assign o_spi_miso_oe = w_cs_sync;
  assign o_spi_miso    = reg_miso;

  // HAS §4.6: edge detectors of the synchronized SCK and chip select.
  always_ff @(posedge i_core_clk or negedge i_core_rst_n) begin : p_edge
    if (!i_core_rst_n) begin
      reg_sck_d <= 1'b0;
      reg_cs_d  <= 1'b0;
    end else begin
      reg_sck_d <= w_sck_sync;
      reg_cs_d  <= w_cs_sync;
    end
  end

  // HAS §4.6, Table 5-3: bit counter, cleared at the start of a frame; MOSI shifted in MSB first
  // on each bit taken; the R/W bit and the word address kept from the command byte.
  always_ff @(posedge i_core_clk or negedge i_core_rst_n) begin : p_frame
    if (!i_core_rst_n) begin
      reg_bit_cnt  <= '0;
      reg_rnw      <= 1'b0;
      reg_rx_shift <= '0;
      reg_addr     <= '0;
    end else if (w_frame_start) begin
      reg_bit_cnt  <= '0;
    end else if (w_bit_take) begin
      reg_bit_cnt  <= w_bit_cnt_nxt;
      reg_rx_shift <= {reg_rx_shift[C_APB_DATA_W-2:0], w_mosi_sync};
      if (reg_bit_cnt == '0) begin
        reg_rnw <= w_mosi_sync;
      end
      if (reg_bit_cnt == C_CNT_A0) begin
        reg_addr <= {reg_rx_shift[C_WORD_W-2:0], w_mosi_sync};
      end
    end
  end

  // HAS §4.5, §4.6: APB manager. Setup phase (psel), then access phases (psel, penable) until
  // pready is High: Block No. 3 holds pready Low in its first access cycle.
  // SPEC-READ: a request is taken only while the manager is idle; frames that keep Table B-1
  // leave many core_clk cycles between two requests, so none is lost.
  always_ff @(posedge i_core_clk or negedge i_core_rst_n) begin : p_apb
    if (!i_core_rst_n) begin
      reg_psel    <= 1'b0;
      reg_penable <= 1'b0;
      reg_pwrite  <= 1'b0;
    end else if (!reg_psel) begin
      if (w_req_rd || w_req_wr) begin
        reg_psel   <= 1'b1;
        reg_pwrite <= w_req_wr;
      end
    end else if (!reg_penable) begin
      reg_penable <= 1'b1;
    end else if (w_pready) begin
      reg_psel    <= 1'b0;
      reg_penable <= 1'b0;
    end
  end

  // HAS §4.6, §5.4: the read data is loaded when the APB read ends, within the turnaround bits,
  // and shifted out MSB first. MISO is Low outside a frame and at its start, and changes only
  // after a rising SCK edge that takes a bit.
  always_ff @(posedge i_core_clk or negedge i_core_rst_n) begin : p_miso
    if (!i_core_rst_n) begin
      reg_tx_shift <= '0;
      reg_miso     <= 1'b0;
    end else begin
      if (w_rd_done) begin
        reg_tx_shift <= w_prdata;
      end else if (w_bit_take && w_miso_data) begin
        reg_tx_shift <= {reg_tx_shift[C_APB_DATA_W-2:0], 1'b0};
      end
      if (!w_cs_sync || w_frame_start) begin
        reg_miso <= 1'b0;
      end else if (w_bit_take) begin
        reg_miso <= w_miso_data & reg_tx_shift[C_APB_DATA_W-1];
      end
    end
  end

  // CDC_CROSSING: async -> core: spi_sck (HAS §4.1, Table 4-2)
  m_ftel_dphy_rx_sync #(
    .PARA_LEVELS (PARA_SYNC_STAGES)
  ) u_sync_sck_0 (
    .i_clk      (i_core_clk),
    .i_rstn     (i_core_rst_n),
    .i_data_in  (i_spi_sck),
    .o_data_out (w_sck_sync)
  );

  // CDC_CROSSING: async -> core: spi_cs_n, inverted (HAS §4.1, Table 4-2)
  m_ftel_dphy_rx_sync #(
    .PARA_LEVELS (PARA_SYNC_STAGES)
  ) u_sync_cs_0 (
    .i_clk      (i_core_clk),
    .i_rstn     (i_core_rst_n),
    .i_data_in  (w_spi_cs),
    .o_data_out (w_cs_sync)
  );

  // CDC_CROSSING: async -> core: spi_mosi (HAS §4.1, Table 4-2)
  m_ftel_dphy_rx_sync #(
    .PARA_LEVELS (PARA_SYNC_STAGES)
  ) u_sync_mosi_0 (
    .i_clk      (i_core_clk),
    .i_rstn     (i_core_rst_n),
    .i_data_in  (i_spi_mosi),
    .o_data_out (w_mosi_sync)
  );

endmodule
