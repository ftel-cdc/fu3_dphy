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
// Description     : Bench of the DPHY-RX macro: behavioural model of the AFE placeholder
//                   m_ftel_dphy_rx_top_afe_core (simulation view, HAS top v0.4 section 4.3).
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Initial creation.
//------------------------------------------------------------------------------
// Simulation view of HAS top v0.4 section 4.3: the pads connect straight to the analog nets, and this
// behavioural model, outside the design sources, reads the line levels and drives the AFE signals of
// Table 5-2. One instance per lane: PARA_CLOCK_LANE = 1 for the clock lane, 0 for a data lane.
// Behaviour taken from digital/fpga/exp1/afe_model.sv (one lane per instance):
// - Line state inferred from the pads: LP-11 -> LP-01 (HS request) -> LP-00 (bridge) -> the next
//   differential state is HS-0; HS lasts until LP-11. An LP-01 that does not follow LP-11 stays an LP
//   state (escape entry starts with LP-10).
// - In HS the LP receivers read LP-00 (the HS swing stays below VIL, as on silicon).
// - o_hs = line P while the lane is in HS and i_hs_en is High, else 0 (afe_cl_hs_clk: Low while
//   disabled, Table 5-2). With tb_afe_pkg::noise = 1: random bits while i_hs_en is High during LP-00.
// - The pads are read 1 ps after a change, so a P/N pair that changes in two steps counts as one change.
// - i_dly_tap is unused (Table 5-2: the AFE has no delay line).
// The lane index (0..3 data, 4 clock) comes from the hierarchical name: the instance sits in the AFE pair
// u_afe_pair_cl or u_afe_pair_d0..d3 of the wrapper (fixed names). The model publishes its enables, line
// state and edge times in tb_afe_pkg for the bench (PHY reset test, enable-timing report).
`timescale 1ns/1ps
package tb_afe_pkg;
  real ui    = 2.5;     // set by the bench
  bit  noise = 1'b0;

  localparam int CL = 4;
  int     idx_seen [5];               // instances registered per lane index
  logic   hs_en    [5];
  logic   term_en  [5];
  logic   in_hs    [5];
  realtime t_hs_en_rise [5], t_hs_en_fall [5], t_term_rise [5], t_term_fall [5];
  int     n_hs_en_rise [5], n_hs_en_fall [5], n_term_rise [5], n_term_fall [5];
  // enable timing, as afe_model.sv reports it (report only)
  real    dl_term_max = 0.0, dl_hs_max = 0.0, dl_off_max = 0.0;
  int     dl_entries = 0, dl_term_late = 0, dl_term_missing = 0, dl_term_in_rqst = 0;
  real    cl_term_max = 0.0;
  int     cl_entries = 0, cl_term_late = 0;

  function automatic void report();
    $display("AFE data lanes: %0d HS entries, term_en after LP-00 max %.3f ns (limit %.3f, %0d late, %0d missing), hs_en max %.3f ns, term_en during HS request %0d, term_en off after LP-11 max %.3f ns",
             dl_entries, dl_term_max, 35.0 + 4.0 * ui, dl_term_late, dl_term_missing, dl_hs_max,
             dl_term_in_rqst, dl_off_max);
    $display("AFE clock lane: %0d HS entries, term_en after LP-00 max %.3f ns (limit 38.000, %0d late)",
             cl_entries, cl_term_max, cl_term_late);
  endfunction
endpackage

module m_ftel_dphy_rx_top_afe_core #(
  parameter int PARA_CLOCK_LANE = 0
) (
  input  wire  i_ana_p,
  input  wire  i_ana_n,
  input  logic i_hs_en,
  input  logic i_term_en,
  input  logic i_dly_tap,
  output logic o_lp_dp,
  output logic o_lp_dn,
  output logic o_hs
);
  typedef enum logic [1:0] {S_LP, S_RQST, S_BRIDGE, S_HS} st_t;

  st_t        st        = S_LP;
  logic [1:0] pn_s      = 2'b11;
  logic       nb        = 1'b0;
  int         idx       = -1;
  real        t_bridge  = 0.0;
  real        t_lp11    = 0.0;
  bit         wait_term = 1'b0;
  bit         wait_hs   = 1'b0;
  bit         wait_off  = 1'b0;

  function automatic bit has_sub(string s, string sub);
    if (sub.len() > s.len()) return 1'b0;
    for (int i = 0; i + sub.len() <= s.len(); i++)
      if (s.substr(i, i + sub.len() - 1) == sub) return 1'b1;
    return 1'b0;
  endfunction

  function automatic st_t step(st_t s, logic [1:0] prev, logic [1:0] pn);
    case (s)
      S_LP:     return (prev == 2'b11 && pn == 2'b01) ? S_RQST : S_LP;
      S_RQST:   return (pn == 2'b00) ? S_BRIDGE : ((pn == 2'b01) ? S_RQST : S_LP);
      S_BRIDGE: return (pn == 2'b00) ? S_BRIDGE : ((pn == 2'b11) ? S_LP : S_HS);
      default:  return (pn == 2'b11) ? S_LP : S_HS;
    endcase
  endfunction

  initial begin : p_idx
    string p;
    p = $sformatf("%m");
    if (PARA_CLOCK_LANE != 0) idx = tb_afe_pkg::CL;
    else for (int l = 0; l < 4; l++) if (has_sub(p, $sformatf("u_afe_pair_d%0d", l))) idx = l;
    if (idx < 0 || (PARA_CLOCK_LANE != 0 && !has_sub(p, "u_afe_pair_cl")))
      $fatal(1, "AFE model %s: cannot tell its lane from the instance path (expected u_afe_pair_cl or u_afe_pair_d0..d3, PARA_CLOCK_LANE %0d)",
             p, PARA_CLOCK_LANE);
    tb_afe_pkg::idx_seen[idx]++;
  end

  always @(i_ana_p, i_ana_n) begin : p_line
    logic [1:0] pn;
    st_t        nx;
    #0.001;
    pn = {i_ana_p, i_ana_n};
    if (pn !== pn_s) begin
      nx = step(st, pn_s, pn);
      if (PARA_CLOCK_LANE == 0 && nx == S_RQST && st != S_RQST && i_term_en === 1'b1) tb_afe_pkg::dl_term_in_rqst++;
      if (nx == S_BRIDGE && st != S_BRIDGE) begin
        t_bridge  = $realtime;
        wait_term = 1'b1;
        wait_hs   = 1'b1;
        if (PARA_CLOCK_LANE == 0) tb_afe_pkg::dl_entries++;
        else tb_afe_pkg::cl_entries++;
      end
      if (st == S_HS && nx == S_LP) begin
        t_lp11 = $realtime;
        if (wait_term && PARA_CLOCK_LANE == 0) tb_afe_pkg::dl_term_missing++;
        wait_term = 1'b0;
        wait_off  = 1'b1;
      end
      st   = nx;
      pn_s = pn;
      if (idx >= 0) tb_afe_pkg::in_hs[idx] = (st == S_HS);
    end
  end

  always begin : p_noise
    wait (tb_afe_pkg::noise && i_hs_en === 1'b1 && st == S_BRIDGE);
    #(tb_afe_pkg::ui * 0.37);
    nb = 1'($urandom_range(0, 1));
  end

  // ---- published enables and their edge times
  always @(i_hs_en) if (idx >= 0) begin
    tb_afe_pkg::hs_en[idx] = i_hs_en;
    if (i_hs_en === 1'b1) begin
      tb_afe_pkg::t_hs_en_rise[idx] = $realtime;
      tb_afe_pkg::n_hs_en_rise[idx]++;
    end else if (i_hs_en === 1'b0) begin
      tb_afe_pkg::t_hs_en_fall[idx] = $realtime;
      tb_afe_pkg::n_hs_en_fall[idx]++;
    end
  end

  always @(i_term_en) if (idx >= 0) begin
    tb_afe_pkg::term_en[idx] = i_term_en;
    if (i_term_en === 1'b1) begin
      tb_afe_pkg::t_term_rise[idx] = $realtime;
      tb_afe_pkg::n_term_rise[idx]++;
    end else if (i_term_en === 1'b0) begin
      tb_afe_pkg::t_term_fall[idx] = $realtime;
      tb_afe_pkg::n_term_fall[idx]++;
    end
  end

  // ---- enable timing (report only), as afe_model.sv
  always @(posedge i_term_en) if (wait_term) begin : p_term
    real dd;
    dd        = $realtime - t_bridge;
    wait_term = 1'b0;
    if (PARA_CLOCK_LANE == 0) begin
      if (dd > tb_afe_pkg::dl_term_max) tb_afe_pkg::dl_term_max = dd;
      if (dd > 35.0 + 4.0 * tb_afe_pkg::ui) tb_afe_pkg::dl_term_late++;
    end else begin
      if (dd > tb_afe_pkg::cl_term_max) tb_afe_pkg::cl_term_max = dd;
      if (dd > 38.0) tb_afe_pkg::cl_term_late++;
    end
  end

  always @(posedge i_hs_en) if (wait_hs) begin : p_hs
    real dd;
    dd      = $realtime - t_bridge;
    wait_hs = 1'b0;
    if (PARA_CLOCK_LANE == 0 && dd > tb_afe_pkg::dl_hs_max) tb_afe_pkg::dl_hs_max = dd;
  end

  always @(negedge i_term_en) if (wait_off) begin : p_off
    real dd;
    dd       = $realtime - t_lp11;
    wait_off = 1'b0;
    if (PARA_CLOCK_LANE == 0 && dd > tb_afe_pkg::dl_off_max) tb_afe_pkg::dl_off_max = dd;
  end

  assign o_lp_dp = (st == S_HS) ? 1'b0 : pn_s[1];
  assign o_lp_dn = (st == S_HS) ? 1'b0 : pn_s[0];
  assign o_hs    = (st == S_HS && i_hs_en === 1'b1) ? pn_s[1] :
                   ((PARA_CLOCK_LANE == 0 && tb_afe_pkg::noise && i_hs_en === 1'b1 && st == S_BRIDGE) ? nb : 1'b0);
endmodule
