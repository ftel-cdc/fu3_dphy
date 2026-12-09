//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-09
// Description     : Bench of the DPHY-RX macro: SPI manager BFM, mode 0 (HAS top v0.4 sections
//                   4.6, 5.4, Table B-1), with checks of MISO and MISO_OE.
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Initial creation.
//------------------------------------------------------------------------------
// Frames of Table 5-3, MSB first: write = 0, A[6:0], D[31:0] (40 SCK cycles); read = 1, A[6:0],
// 8 turnaround bits, 32 ignored bits (48 SCK cycles), MISO Low for 16 bits then D[31:0].
// Mode 0: SCK idle Low; the subordinate samples MOSI on the rising edge and changes MISO after it. This BFM
// changes MOSI at the falling edge (or, with mosi_window = 1, drives it only from t_su before to t_hd after
// each rising edge and X elsewhere), and samples MISO just before each rising edge: the bit of SCK cycle k
// is the one the subordinate presents after the rising edge of cycle k - 1 (Figure 5-2: D31 follows the
// last turnaround bit). Timing knobs in ns (Table B-1 minimums by default where they are limits).
// Checks (counted in n_err, each printed once per kind with "SPI CHECK"):
// - MISO is Low in every bit of a write frame and in the first 16 bits of a read frame, and is never X/Z
//   while MISO_OE is High;
// - MISO is stable from t_miso_valid after a rising edge until the next rising edge (MISO valid <= 25 ns);
// - MISO_OE follows CS_N: High within t_oe_max after CS_N falls, Low within t_oe_max after it rises, and no
//   other change.
`timescale 1ns/1ps
module spi_bfm (
  output logic sck,
  output logic cs_n,
  output logic mosi,
  input  logic miso,
  input  logic miso_oe
);
  // ---- knobs
  real t_high       = 20.0;   // SCK High (>= 15)
  real t_low        = 20.0;   // SCK Low (>= 15); period >= 40
  real t_lead       = 20.0;   // CS_N Low to the first rising edge (>= 20)
  real t_lag        = 20.0;   // last falling edge to CS_N High (>= 20)
  real t_csh        = 40.0;   // CS_N High between frames (>= 40)
  real t_su         = 10.0;   // mosi_window: MOSI valid before the rising edge (>= 10)
  real t_hd         = 10.0;   // mosi_window: MOSI held after the rising edge (>= 10)
  real t_miso_valid = 25.0;   // MISO valid after the rising edge (<= 25)
  real t_oe_max     = 20.0;   // MISO_OE after a CS_N edge (synchronizer, 2-3 core_clk cycles)
  bit  mosi_window  = 1'b0;
  bit  verbose      = 1'b0;

  int  n_err = 0, n_frames = 0, n_wr = 0, n_rd = 0;
  realtime t_last_rise = 0;   // last rising edge of the last frame
  int  n_err_miso_low = 0, n_err_miso_x = 0, n_err_miso_stable = 0, n_err_oe = 0;
  real oe_rise_max = 0.0, oe_fall_max = 0.0;

  initial begin
    sck  = 1'b0;
    cs_n = 1'b1;
    mosi = 1'b0;
  end

  function automatic void err(input string kind, input string msg, ref int cnt);
    cnt++;
    n_err++;
    if (cnt <= 5) $display("SPI CHECK FAIL %s at %.3f ns: %s", kind, $realtime, msg);
  endfunction

  // ---- MISO_OE follows CS_N
  realtime t_cs_edge = 0;
  bit      cs_lvl    = 1'b1;
  always @(cs_n) if ($realtime > 0) begin
    t_cs_edge = $realtime;
    cs_lvl    = cs_n;
    fork
      begin : p_oe_chk
        realtime t_e;
        bit      lvl;
        t_e = $realtime;
        lvl = cs_n;
        #(t_oe_max);
        if (cs_lvl == lvl && t_cs_edge == t_e && miso_oe !== ~lvl)
          err("MISO_OE", $sformatf("MISO_OE = %b %.1f ns after CS_N went %b", miso_oe, t_oe_max, lvl), n_err_oe);
      end
    join_none
  end
  logic oe_prev = 1'bx;
  always @(miso_oe) begin
    real dd;
    dd = $realtime - t_cs_edge;
    if ($isunknown(oe_prev) || $realtime == 0) begin
      // first value after time 0 or after X: not a change to check
    end else if (miso_oe !== ~cs_lvl)
      err("MISO_OE", $sformatf("MISO_OE changed to %b while CS_N = %b", miso_oe, cs_lvl), n_err_oe);
    else if (dd > t_oe_max)
      err("MISO_OE", $sformatf("MISO_OE changed %.3f ns after CS_N (limit %.1f)", dd, t_oe_max), n_err_oe);
    if (miso_oe === 1'b1 && dd > oe_rise_max) oe_rise_max = dd;
    if (miso_oe === 1'b0 && dd > oe_fall_max) oe_fall_max = dd;
    oe_prev = miso_oe;
  end
  always @(miso) if (miso_oe === 1'b1 && $isunknown(miso))
    err("MISO_X", "MISO is X or Z while MISO_OE is High", n_err_miso_x);

  // ---- one frame: nbits bits of tx (tx[nbits-1] first); rx[i] = MISO sampled before rising edge i.
  // cut >= 0: CS_N rises after cut bits (a frame cut short).
  task automatic xfer(input logic [63:0] tx, input int nbits, output logic [63:0] rx, input int cut = -1);
    int        n;
    logic      early [64];
    n  = (cut >= 0 && cut < nbits) ? cut : nbits;
    rx = '0;
    cs_n = 1'b0;
    if (!mosi_window) mosi = tx[nbits - 1];
    else mosi = 1'bx;
    #(t_lead - (mosi_window ? t_su : 0.0));
    for (int i = 0; i < n; i++) begin
      if (mosi_window) begin
        if (i > 0) #(t_low - t_su);
        mosi = tx[nbits - 1 - i];
        #(t_su);
      end
      rx[63 - i] = miso;
      if (i > 0 && early[i] !== miso)
        err("MISO_VALID", $sformatf("bit %0d: MISO %b at %.1f ns after the previous rising edge, %b just before this one",
                                    i, early[i], t_miso_valid, miso), n_err_miso_stable);
      sck = 1'b1;
      t_last_rise = $realtime;
      fork
        begin
          automatic int j = i + 1;
          #(t_miso_valid);
          if (j < 64) early[j] = miso;
        end
      join_none
      if (mosi_window) begin
        #(t_hd);
        mosi = 1'bx;
        #(t_high - t_hd);
      end else
        #(t_high);
      sck = 1'b0;
      if (!mosi_window && i + 1 < n) mosi = tx[nbits - 2 - i];
      if (i + 1 < n && !mosi_window) #(t_low);
    end
    #(t_lag);
    cs_n = 1'b1;
    mosi = 1'b0;
    #(t_csh);
    n_frames++;
    rx = rx >> (64 - nbits);
  endtask

  // Write frame; extra > 0 adds SCK cycles after the last bit (ignored by the subordinate).
  task automatic write(input int word, input logic [31:0] data, input int cut = -1, input int extra = 0);
    logic [63:0] tx, rx;
    int          nb;
    nb = 40 + extra;
    tx = {1'b0, 7'(word), data} << extra;
    xfer(tx, nb, rx, cut);
    for (int i = 0; i < ((cut >= 0 && cut < nb) ? cut : nb); i++)
      if (rx[nb - 1 - i] !== 1'b0)
        err("MISO_LOW", $sformatf("write frame, bit %0d: MISO = %b, expected Low", i, rx[nb - 1 - i]), n_err_miso_low);
    n_wr++;
    if (verbose) $display("SPI WR word %0d (0x%03h) <= 0x%08h%s", word, word * 4, data, (cut >= 0) ? " (cut)" : "");
  endtask

  // Read frame; extra > 0 adds SCK cycles after D0 (MISO must stay Low in them).
  task automatic read(input int word, output logic [31:0] data, input int extra = 0);
    logic [63:0] tx, rx;
    int          nb;
    nb = 48 + extra;
    tx = {1'b1, 7'(word), 8'h00, 32'h0} << extra;
    xfer(tx, nb, rx);
    for (int i = 0; i < 16; i++)
      if (rx[nb - 1 - i] !== 1'b0)
        err("MISO_LOW", $sformatf("read frame, bit %0d: MISO = %b, expected Low", i, rx[nb - 1 - i]), n_err_miso_low);
    for (int i = 48; i < nb; i++)
      if (rx[nb - 1 - i] !== 1'b0)
        err("MISO_LOW", $sformatf("read frame, extra bit %0d: MISO = %b, expected Low", i, rx[nb - 1 - i]), n_err_miso_low);
    data = rx[nb - 17 -: 32];
    n_rd++;
    if (verbose) $display("SPI RD word %0d (0x%03h) => 0x%08h", word, word * 4, data);
  endtask
endmodule
