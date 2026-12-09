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
// Description     : Bench of the DPHY-RX macro: decoder of the GPIO output pins (HAS top v0.4
//                   sections 4.7, 5.2, Tables 4-3 and 4-4), as the FPGA rebuilds the PPI.
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Initial creation.
//------------------------------------------------------------------------------
// Samples lane_data, lane_code and lane_stop on the falling edge of o_dphy_rx_top_rxbyteclkhs (section 5.2)
// and rebuilds, per lane:
// - bursts: a run of samples whose code holds rxactivehs_x (001, 011, 100, 101, 110; section 5.2) or is 111
//   (reading of this bench: in this receiver 111 is rxactivehs_x with rxskewcalhs_x, a deskew burst);
// - the bytes of a burst: samples with code 100, 101 or 110, data pins = rxdatahs_x;
// - per burst the count of each code, and order errors: a byte (100) before the first sync (101/110), or a
//   sync code after the first byte;
// - LP words: the data pins with a code that is not a byte code carry the 8 LP flags of Table 4-4; with
//   lp_chk[l] = 1 they must equal exp_lp[l], and every change is kept in lp_hist[l];
// - a histogram of the codes, and the edges of the Stop pin.
// Pin checks (always on): no X/Z on any lane pin at a sample; with chk_edge = 1 every lane pin changes
// within t_edge_tol ns after a rising edge of the forwarded clock (section 5.2); the forwarded clock has
// no High or Low phase shorter than min_phase ns (glitch) and keeps its period while it runs.
`timescale 1ns/1ps
package tb_dec_pkg;
  typedef struct {
    string   hex;
    int      nbytes;
    int      ncode [8];
    int      first_code;
    int      order_err;
    longint  cyc_first;        // sample index of the first sample of the burst
    longint  cyc_byte0;        // sample index of the first byte (-1: none)
    realtime t_start, t_end;
  } burst_t;
endpackage

module gpio_dec #(
  parameter int NL = 4
) (
  input logic                clk,
  input logic [NL-1:0][7:0]  data,
  input logic [NL-1:0][2:0]  code,
  input logic [NL-1:0]       stop
);
  import tb_dec_pkg::*;

  // ---- knobs and expectations, set by the bench
  logic [7:0] exp_lp [NL];
  bit         lp_chk [NL];
  bit         chk_edge   = 1'b0;
  real        t_edge_tol = 1.0;
  real        min_phase  = 1.0;
  bit         verbose    = 1'b0;

  // ---- results
  burst_t     rx_q    [NL][$];
  int         hist    [NL][8];
  longint     ncyc    = 0;
  int         n_x     = 0, n_edge = 0, n_lp = 0, n_glitch = 0;
  int         stop_rise [NL], stop_fall [NL];
  logic [7:0] lp_hist_v [NL][$];
  realtime    lp_hist_t [NL][$];
  realtime    t_pos = -1.0, t_neg = -1.0;
  real        hi_min = 1.0e9, hi_max = 0.0, lo_min = 1.0e9;
  int         n_pos = 0;

  bit         in_b  [NL];
  burst_t     cur   [NL];
  logic [7:0] lp_last [NL];
  logic       stop_last [NL];

  initial
    for (int l = 0; l < NL; l++) begin
      exp_lp[l]    = 8'h01;   // ulpsactivenot_x = 1, the other LP flags 0 (Table 4-4)
      lp_chk[l]    = 1'b1;
      lp_last[l]   = 8'hxx;
      stop_last[l] = 1'bx;
    end

  function automatic bit is_byte(input logic [2:0] c);
    return (c == 3'b100 || c == 3'b101 || c == 3'b110);
  endfunction

  function automatic bit in_burst_code(input logic [2:0] c);
    return (c == 3'b001 || c == 3'b011 || is_byte(c) || c == 3'b111);
  endfunction

  function automatic void clear_results();
    for (int l = 0; l < NL; l++) begin
      rx_q[l]      = {};
      lp_hist_v[l] = {};
      lp_hist_t[l] = {};
      for (int c = 0; c < 8; c++) hist[l][c] = 0;
      stop_rise[l] = 0;
      stop_fall[l] = 0;
    end
  endfunction

  // ---- forwarded clock: phases
  always @(posedge clk) begin
    if (t_neg >= 0.0 && $realtime - t_neg < lo_min) lo_min = $realtime - t_neg;
    if (t_neg >= 0.0 && $realtime - t_neg < min_phase) begin
      n_glitch++;
      if (n_glitch <= 5) $display("DEC glitch at %.3f ns: Low phase of the forwarded clock %.3f ns", $realtime, $realtime - t_neg);
    end
    t_pos = $realtime;
    n_pos++;
  end

  always @(negedge clk) if (t_pos >= 0.0) begin
    real hw;
    hw = $realtime - t_pos;
    if (hw < hi_min) hi_min = hw;
    if (hw > hi_max) hi_max = hw;
    if (hw < min_phase) begin
      n_glitch++;
      if (n_glitch <= 5) $display("DEC glitch at %.3f ns: High phase of the forwarded clock %.3f ns", $realtime, hw);
    end
    t_neg = $realtime;
  end

  // ---- pins change only just after a rising edge of the forwarded clock
  always @(data, code, stop) if (chk_edge) begin
    if (t_pos < 0.0 || $realtime - t_pos > t_edge_tol) begin
      n_edge++;
      if (n_edge <= 5) $display("DEC CHECK FAIL edge at %.3f ns: a lane pin changed %.3f ns after the last rising edge of the forwarded clock",
                               $realtime, (t_pos < 0.0) ? -1.0 : $realtime - t_pos);
    end
  end

  // ---- sampling on the falling edge (once the forwarded clock has risen; the LP word check from the 9th
  // rising edge on: Block No. 6 leaves reset on the 2nd edge and its LP path has PARA_SYNC_STAGES + 2 stages)
  always @(negedge clk) if (n_pos > 0) begin
    ncyc++;
    if ($isunknown({data, code, stop})) begin
      n_x++;
      if (n_x <= 5) $display("DEC CHECK FAIL X at %.3f ns: data %h code %h stop %b", $realtime, data, code, stop);
    end
    for (int l = 0; l < NL; l++) begin
      logic [2:0] c;
      c = code[l];
      if (!$isunknown(c)) hist[l][c]++;
      if (stop[l] !== stop_last[l]) begin
        if (stop[l] === 1'b1 && stop_last[l] === 1'b0) stop_rise[l]++;
        if (stop[l] === 1'b0 && stop_last[l] === 1'b1) stop_fall[l]++;
        stop_last[l] = stop[l];
      end
      if (in_burst_code(c)) begin
        if (!in_b[l]) begin
          in_b[l]           = 1'b1;
          cur[l].hex        = "";
          cur[l].nbytes     = 0;
          foreach (cur[l].ncode[k]) cur[l].ncode[k] = 0;
          cur[l].first_code = c;
          cur[l].order_err  = 0;
          cur[l].cyc_first  = ncyc;
          cur[l].cyc_byte0  = -1;
          cur[l].t_start    = $realtime;
        end
        cur[l].ncode[c]++;
        cur[l].t_end = $realtime;
        if (is_byte(c)) begin
          if (c == 3'b100 && cur[l].ncode[5] + cur[l].ncode[6] == 0) cur[l].order_err++;
          if (c != 3'b100 && cur[l].nbytes > 0) cur[l].order_err++;
          if (cur[l].nbytes == 0) cur[l].cyc_byte0 = ncyc;
          cur[l].hex = {cur[l].hex, $sformatf("%02x", data[l])};
          cur[l].nbytes++;
        end
      end else if (in_b[l]) begin
        in_b[l] = 1'b0;
        rx_q[l].push_back(cur[l]);
        if (verbose) $display("DEC lane %0d burst %0d: %0d bytes, codes 001:%0d 011:%0d 100:%0d 101:%0d 110:%0d 111:%0d",
                              l, rx_q[l].size() - 1, cur[l].nbytes, cur[l].ncode[1], cur[l].ncode[3], cur[l].ncode[4],
                              cur[l].ncode[5], cur[l].ncode[6], cur[l].ncode[7]);
      end
      if (!is_byte(c)) begin
        if (data[l] !== lp_last[l]) begin
          lp_hist_v[l].push_back(data[l]);
          lp_hist_t[l].push_back($realtime);
          lp_last[l] = data[l];
        end
        if (lp_chk[l] && n_pos > 8 && data[l] !== exp_lp[l]) begin
          n_lp++;
          if (n_lp <= 10) $display("DEC CHECK FAIL LP word at %.3f ns: lane %0d code %03b data pins 0x%02h, expected LP flags 0x%02h",
                                  $realtime, l, c, data[l], exp_lp[l]);
        end
      end
    end
  end
endmodule
