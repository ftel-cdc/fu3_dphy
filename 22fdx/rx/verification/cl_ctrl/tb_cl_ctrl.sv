// Bench of the unit cl_ctrl (Clock Lane Control, Block No. 2): plain SystemVerilog, no UVM. Every
// stimulus and expected value comes from the verification contract (schemas/verification_contract.json,
// approved at Gate 3a on 2026-12-05, revision 0.3 with REQ-550 approved on 2026-12-07), the test plan
// (schemas/selected_testplan.json), the run-time values of schemas/final_config.json and the unit
// specification (spec/ftel_dphy_rx_cl_ctrl_spec.md), never from RTL. u_dut is cl_ctrl_dut: the contract
// shell (syntax only) or the adapter with the RTL (Phase 5). u_sva is the checker cl_ctrl_sva on the
// same signals.
//
// Reference model (in this file, cycle accurate, written apart from the model of the checker), from
// reference_model of the contract. Edge k is the rising edge of core_clk whose index is k; a value "at
// edge k" is the one sampled there (clocking block, input #1step). The bench drives every input except
// core_rst_n at the falling edge before the edge it is meant for, so the FSM samples it at edge k and
// shows the new code and its outputs at edge k + 1.
// - next_state in the order of priority: core_rst_n Low at some time in (k, k + 1] gives CL_INIT, toggle
//   0 and the inactive values at edge k + 1 (asynchronous assertion, E2); en sampled Low gives CL_INIT
//   at k + 1 (D5); in CL_INIT, en and init_done sampled High give CL_STOP (a level, D1, D4); LP-11 gives
//   CL_STOP from every other state (D3); then the row of Table 4-4 (a line state it does not list keeps
//   the state, D9); CL_HS_TERM gives CL_HS_CLK when n(k) >= M and clk_active is sampled High, with
//   f the first edge of the visit, n(k) = k - f + 1, M = max(cfg_clk_settle_cyc, 1) (D1, D2).
// - outputs_per_state: one mask of codes per output; the inactive values are those of CL_INIT.
// - abort_toggle: an abort arc is an edge j with core_rst_n and en sampled High, code 2 and LP-10 (D6);
//   the model keeps E, accepts E or not E at j + 1, requires not E at j + 2, then E = not E, and requires
//   E at every other edge; a fall of core_rst_n sets E to 0 and cancels a pending change (D7).
// The scoreboard compares sts_state, the seven outputs and sts_abort_tgl with the model at every edge.
// Environment (test plan, metadata.environment): core_clk 5 ns from time 0; core_rst_n Low from time
// 0, released at a falling edge, asserted later between two edges; a model of Block No. 6 for init_done
// (falls 0, 1 or 2 edges after a fall of en, rises after LP-11 for 16 to 64 cycles with en High, falls
// on a reset); cfg_clk_settle_cyc written only while en is Low; TC-012 glitches lp_state, clk_active
// and init_done inside a cycle, never within 0.5 ns of a rising edge.
// Coverage: every coverage point of the rows of the contract, with its bins; a point whose bins are all
// hit prints "COVBIN <text of the contract>", one with bins missing prints "COVMISS <text> (<n> of <m>)".
// Ends with "RESULT: ALL PASS (<tc>)" and exit status 0, or "RESULT: FAIL ..." and exit status 1: VCS
// ends with status 0 even after $fatal, so a failed run calls exit() of the C library after $fflush.
// Run: simv +TC=tc_001 (seed: +ntb_random_seed=<n>; +SEED=<n> reseeds the stimulus thread).
`timescale 1ns/1ps
module tb_cl_ctrl;
  import "DPI-C" function void exit(input int status);

  // ------------------------------------------------------------------ codes (HAS 5.4, Table 6-3)
  localparam logic [1:0] LP00 = 2'b00, LP01 = 2'b01, LP10 = 2'b10, LP11 = 2'b11;  // {Dp, Dn}
  localparam int CL_INIT = 0, CL_STOP = 1, CL_HS_RQST = 2, CL_HS_PRPR = 3, CL_HS_TERM = 4;
  localparam int CL_HS_CLK = 5, CL_HS_END = 6, CL_ULPS_RQST = 7, CL_ULPS = 8, CL_ULPS_EXIT = 9;
  localparam int CL_WAIT = 10;
  localparam int TINIT_MAX = 64;     // bench tinit of the model of Block No. 6: 16 to 64 cycles

  // reference_model.outputs_per_state as one mask per output: bit c is the value in code c.
  localparam bit [10:0] MK_STOP  = 11'h002;   // stopstate:      CL_STOP
  localparam bit [10:0] MK_RX    = 11'h020;   // rxclkactivehs:  CL_HS_CLK
  localparam bit [10:0] MK_UANOT = 11'h6FF;   // ulpsactivenot:  0 in CL_ULPS only
  localparam bit [10:0] MK_UCNOT = 11'h4FF;   // ulpsclknot:     0 in CL_ULPS and CL_ULPS_EXIT
  localparam bit [10:0] MK_HS    = 11'h030;   // hs_en:          CL_HS_TERM, CL_HS_CLK
  localparam bit [10:0] MK_TERM  = 11'h078;   // term_en:        CL_HS_PRPR to CL_HS_END
  localparam bit [10:0] MK_BCE   = 11'h020;   // byteclk_en:     CL_HS_CLK

  // ------------------------------------------------------------------ pins
  logic       clk = 1'b0;
  logic       rst_n;                // X before the first delta of time 0, then Low (p_main)
  logic       en = 1'b0;
  logic       init_done = 1'b0;
  logic [1:0] lp_state = LP11;
  logic       clk_active = 1'b0;
  logic [7:0] cfg_settle = 8'd33;   // final_config.json: 33 primary, the first value of every test
  wire        stopstate, ulpsactivenot, ulpsclknot, rxclkactivehs, sts_abort_tgl;
  wire        hs_en, term_en, byteclk_en;
  wire  [3:0] sts_state;

  always #2.5 clk = ~clk;   // core_clk, 200 MHz (Table 4-1), free-running from time 0

  cl_ctrl_dut u_dut (
    .i_core_clk(clk), .i_core_rst_n(rst_n), .i_en(en), .i_init_done(init_done),
    .i_lp_state(lp_state), .i_clk_active(clk_active), .o_stopstate(stopstate),
    .o_ulpsactivenot(ulpsactivenot), .o_ulpsclknot(ulpsclknot), .o_rxclkactivehs(rxclkactivehs),
    .o_sts_state(sts_state), .o_sts_abort_tgl(sts_abort_tgl), .o_hs_en(hs_en), .o_term_en(term_en),
    .o_byteclk_en(byteclk_en), .i_cfg_clk_settle_cyc(cfg_settle)
  );

  cl_ctrl_sva u_sva (
    .i_core_clk(clk), .i_core_rst_n(rst_n), .i_en(en), .i_init_done(init_done),
    .i_lp_state(lp_state), .i_clk_active(clk_active), .o_stopstate(stopstate),
    .o_ulpsactivenot(ulpsactivenot), .o_ulpsclknot(ulpsclknot), .o_rxclkactivehs(rxclkactivehs),
    .o_sts_state(sts_state), .o_sts_abort_tgl(sts_abort_tgl), .o_hs_en(hs_en), .o_term_en(term_en),
    .o_byteclk_en(byteclk_en), .i_cfg_clk_settle_cyc(cfg_settle)
  );

  // ------------------------------------------------------------------ bookkeeping
  int    cyc;          // index of the last rising edge of core_clk
  int    errors;       // scoreboard errors (design) and bench errors
  int    n_checked;    // edges compared with the model
  string tc_name;
  bit    log_visits;   // TC-005: one line per visit of CL_HS_TERM

  function automatic void sb_error(input string msg);
    errors++;
    if (errors <= 30) $display("ERROR at %0t (edge %0d): %s", $realtime, cyc, msg);
  endfunction

  function automatic int slot_now();   // the rising edge that samples a value driven now
    return cyc + 1;
  endfunction

  // ------------------------------------------------------------------ coverage of the contract
  localparam int NCP = 84;
  string cp_name [NCP];
  int    cp_nsub [NCP];
  bit    cp_sub  [NCP][64];

  function automatic void cov(input int p, input int s = 0);
    if (p >= 0 && p < NCP && s >= 0 && s < cp_nsub[p]) cp_sub[p][s] = 1'b1;
  endfunction

  function automatic int cov_n(input int p);   // bins hit of point p
    cov_n = 0;
    for (int s = 0; s < cp_nsub[p]; s++) cov_n += cp_sub[p][s];
  endfunction

  initial begin
    // texts of the coverage points of the contract (requirements[*].coverage_points, "COVBIN " dropped)
    cp_name[ 0] = "every test run with core_clk at 5 ns";
    cp_nsub[ 0] = 1;
    cp_name[ 1] = "cfg_clk_settle_cyc changed while en is Low to each of 33, 1, 255 and 0";
    cp_nsub[ 1] = 4;
    cp_name[ 2] = "an HS entry in the first LP sequence after the change";
    cp_nsub[ 2] = 1;
    cp_name[ 3] = "two aborted HS requests three edges apart (lp_state changed at every edge)";
    cp_nsub[ 3] = 1;
    cp_name[ 4] = "two aborted HS requests with lp_state held 3 cycles";
    cp_nsub[ 4] = 1;
    cp_name[ 5] = "en Low in each of the 11 states";
    cp_nsub[ 5] = 11;
    cp_name[ 6] = "en Low for one cycle and for 10 to 100 cycles";
    cp_nsub[ 6] = 2;
    cp_name[ 7] = "en Low with sts_abort_tgl at 1";
    cp_nsub[ 7] = 1;
    cp_name[ 8] = "en sampled Low at the first and at the second edge after an HS abort arc, with sts_abort_tgl at 0 and at 1";
    cp_nsub[ 8] = 4;
    cp_name[ 9] = "a one-cycle en Low right after an HS abort arc";
    cp_nsub[ 9] = 1;
    cp_name[10] = "a one-cycle en Low from CL_STOP, CL_HS_CLK, CL_ULPS and CL_WAIT with init_done held High";
    cp_nsub[10] = 4;
    cp_name[11] = "every state code 0 to 10";
    cp_nsub[11] = 11;
    cp_name[12] = "every arc of reference_model.legal_arcs";
    cp_nsub[12] = 21;
    cp_name[13] = "every lp_state value in CL_INIT with init_done Low";
    cp_nsub[13] = 4;
    cp_name[14] = "LP-11 in CL_INIT for longer than the bench tinit with init_done Low";
    cp_nsub[14] = 1;
    cp_name[15] = "CL_STOP to CL_HS_RQST";
    cp_nsub[15] = 1;
    cp_name[16] = "CL_STOP to CL_ULPS_RQST";
    cp_nsub[16] = 1;
    cp_name[17] = "LP-00 and LP-11 in CL_STOP (no exit)";
    cp_nsub[17] = 2;
    cp_name[18] = "CL_HS_RQST to CL_HS_PRPR";
    cp_nsub[18] = 1;
    cp_name[19] = "CL_HS_RQST to CL_STOP";
    cp_nsub[19] = 1;
    cp_name[20] = "CL_HS_RQST to CL_WAIT";
    cp_nsub[20] = 1;
    cp_name[21] = "LP-01 held in CL_HS_RQST";
    cp_nsub[21] = 1;
    cp_name[22] = "CL_HS_PRPR for one cycle then CL_HS_TERM";
    cp_nsub[22] = 1;
    cp_name[23] = "LP-11 in CL_HS_PRPR";
    cp_nsub[23] = 1;
    cp_name[24] = "LP-01 and LP-10 sampled in CL_HS_PRPR";
    cp_nsub[24] = 2;
    cp_name[25] = "CL_HS_TERM to CL_HS_CLK at each of the four run-time values";
    cp_nsub[25] = 4;
    cp_name[26] = "lp_state LP-01 and LP-10 sampled in CL_HS_TERM";
    cp_nsub[26] = 2;
    cp_name[27] = "clk_active first sampled High at f + a for a = M - 2, M - 1, M and M + 1";
    cp_nsub[27] = 4;
    cp_name[28] = "LP-11 sampled at the settle-end decision edge with clk_active High";
    cp_nsub[28] = 1;
    cp_name[29] = "CL_HS_CLK to CL_HS_END";
    cp_nsub[29] = 1;
    cp_name[30] = "clock lost after 1 cycle and after 20000 cycles of CL_HS_CLK";
    cp_nsub[30] = 2;
    cp_name[31] = "LP-00, LP-01 and LP-10 sampled in CL_HS_CLK";
    cp_nsub[31] = 3;
    cp_name[32] = "CL_HS_END to CL_STOP";
    cp_nsub[32] = 1;
    cp_name[33] = "clk_active High again in CL_HS_END (no exit)";
    cp_nsub[33] = 1;
    cp_name[34] = "LP-00, LP-01 and LP-10 in CL_HS_END (no exit)";
    cp_nsub[34] = 3;
    cp_name[35] = "CL_ULPS_RQST to CL_ULPS";
    cp_nsub[35] = 1;
    cp_name[36] = "CL_ULPS_RQST to CL_STOP";
    cp_nsub[36] = 1;
    cp_name[37] = "CL_ULPS_RQST to CL_WAIT";
    cp_nsub[37] = 1;
    cp_name[38] = "LP-10 held in CL_ULPS_RQST";
    cp_nsub[38] = 1;
    cp_name[39] = "aborted ULPS entry with sts_abort_tgl at 0 and at 1";
    cp_nsub[39] = 2;
    cp_name[40] = "CL_WAIT of one cycle and of more after an aborted ULPS entry";
    cp_nsub[40] = 2;
    cp_name[41] = "CL_ULPS held more than 1000 cycles";
    cp_nsub[41] = 1;
    cp_name[42] = "LP-00 and LP-01 in CL_ULPS (no exit)";
    cp_nsub[42] = 2;
    cp_name[43] = "CL_ULPS to CL_ULPS_EXIT";
    cp_nsub[43] = 1;
    cp_name[44] = "clk_active toggling in CL_ULPS";
    cp_nsub[44] = 1;
    cp_name[45] = "CL_ULPS_EXIT to CL_STOP";
    cp_nsub[45] = 1;
    cp_name[46] = "LP-00, LP-01 and LP-10 in CL_ULPS_EXIT (no exit)";
    cp_nsub[46] = 3;
    cp_name[47] = "CL_WAIT to CL_STOP";
    cp_nsub[47] = 1;
    cp_name[48] = "LP-00, LP-01 and LP-10 in CL_WAIT for 200 cycles";
    cp_nsub[48] = 3;
    cp_name[49] = "CL_WAIT of one cycle and of more after an aborted HS request and after an aborted ULPS entry";
    cp_nsub[49] = 4;
    cp_name[50] = "LP-11 in each of the 10 states other than CL_INIT";
    cp_nsub[50] = 10;
    cp_name[51] = "LP-11 at the edge that ends CL_HS_PRPR, at the settle end with the clock active, and with the clock lost in CL_HS_CLK";
    cp_nsub[51] = 3;
    cp_name[52] = "every state code with all seven outputs sampled";
    cp_nsub[52] = 11;
    cp_name[53] = "each of lp_state, clk_active and init_done glitched inside a cycle in every state";
    cp_nsub[53] = 33;
    cp_name[54] = "en falling between two edges in every state";
    cp_nsub[54] = 11;
    cp_name[55] = "init_done rising after en with lp_state LP-11";
    cp_nsub[55] = 1;
    cp_name[56] = "init_done High across the rise of en (stale rise)";
    cp_nsub[56] = 1;
    cp_name[57] = "init_done falling at the edge where en rises";
    cp_nsub[57] = 1;
    cp_name[58] = "a one-cycle en Low with init_done held High from CL_STOP, CL_HS_CLK, CL_ULPS and CL_WAIT";
    cp_nsub[58] = 4;
    cp_name[59] = "init_done rising with lp_state LP-01, LP-10 and LP-00";
    cp_nsub[59] = 3;
    cp_name[60] = "CL_HS_TERM length with the clock active from the entry at 33, 1, 255 and 0";
    cp_nsub[60] = 4;
    cp_name[61] = "clk_active first sampled High after a = M + 1, beyond 256 for 255";
    cp_nsub[61] = 2;
    cp_name[62] = "CL_HS_TERM cut by LP-11 and by en Low, then a new entry";
    cp_nsub[62] = 2;
    cp_name[63] = "en sampled Low at n(k) = M - 1, then a new entry";
    cp_nsub[63] = 1;
    cp_name[64] = "clock active before, at and after the settle end";
    cp_nsub[64] = 3;
    cp_name[65] = "clock never active";
    cp_nsub[65] = 1;
    cp_name[66] = "clock active pulse that ends before the settle end";
    cp_nsub[66] = 1;
    cp_name[67] = "the regular late rise: clk_active first High 55 to 120 edges after LP-00 at 33";
    cp_nsub[67] = 1;
    cp_name[68] = "byteclk_en rise and fall with CL_HS_CLK";
    cp_nsub[68] = 2;
    cp_name[69] = "clock lost in CL_HS_CLK after 1, 2, 3 and more cycles";
    cp_nsub[69] = 4;
    cp_name[70] = "each of the four codes of lp_state in CL_STOP";
    cp_nsub[70] = 4;
    cp_name[71] = "sts_abort_tgl from 0 to 1 and from 1 to 0";
    cp_nsub[71] = 2;
    cp_name[72] = "reset with sts_abort_tgl at 1";
    cp_nsub[72] = 1;
    cp_name[73] = "a fall of core_rst_n inside the window of an abort arc";
    cp_nsub[73] = 1;
    cp_name[74] = "the window edge where the change lands, first or second (informational, not a goal)";
    cp_nsub[74] = 2;
    cp_name[75] = "core_rst_n falling between edges in each of the 11 states";
    cp_nsub[75] = 11;
    cp_name[76] = "init_done rise in CL_INIT";
    cp_nsub[76] = 1;
    cp_name[77] = "each code of lp_state in each state";
    cp_nsub[77] = 44;
    cp_name[78] = "clk_active rise in CL_HS_TERM and fall in CL_HS_CLK";
    cp_nsub[78] = 2;
    cp_name[79] = "each of the four outputs at 0 and at 1";
    cp_nsub[79] = 8;
    cp_name[80] = "hs_en and term_en at 0 and at 1";
    cp_nsub[80] = 4;
    cp_name[81] = "byteclk_en at 0 and at 1";
    cp_nsub[81] = 2;
    cp_name[82] = "cfg_clk_settle_cyc at 33, 1, 255 and 0";
    cp_nsub[82] = 4;
    // added with revision 0.3 of the contract (REQ-550), one bin per code 1 to 10
    cp_name[83] = "en sampled Low at the same edge as LP-11 in each of the 10 states other than CL_INIT";
    cp_nsub[83] = 10;
  end

  function automatic int cfg_idx(input int v);   // the four run-time values of final_config.json
    case (v)
      33:      return 0;
      1:       return 1;
      255:     return 2;
      0:       return 3;
      default: return -1;
    endcase
  endfunction

  // ------------------------------------------------------------------ drivers
  // Inputs keep an intended value; a glitch of TC-012 overrides the pin for part of a cycle and puts
  // the intended value back before the next rising edge.
  logic [1:0] lp_int = LP11;
  logic       ca_int = 1'b0;
  logic       id_int = 1'b0;
  bit   [2:0] glitching;          // 0 lp_state, 1 clk_active, 2 init_done

  function automatic void drv_lp(input logic [1:0] v);
    lp_int = v;
    if (!glitching[0]) lp_state = v;
  endfunction

  function automatic void drv_ca(input logic v);
    ca_int = v;
    if (!glitching[1]) clk_active = v;
  endfunction

  function automatic void drv_id(input logic v);
    id_int = v;
    if (!glitching[2]) init_done = v;
  endfunction

  // ------------------------------------------------------------------ model of Block No. 6 (HAS 4.7)
  bit b6_on;              // the model drives init_done (else the test drives it)
  int b6_lag;             // edges between a fall of en and the fall of init_done (0, 1 or 2)
  bit b6_lag_rnd;         // a random lag per disable (TC-013)
  int b6_fall_slot = -1;  // edge that first samples the fall of init_done
  int b6_rise_slot = -1;  // edge that first samples the rise of init_done
  int b6_T;               // bench tinit: LP-11 cycles with en High before init_done rises
  int b6_cnt;             // consecutive edges with en High, LP-11 and init_done Low
  bit b6_rst_drop;        // drop init_done at the next falling edge (core_rst_n asserted)

  function automatic void b6_set(input bit on);
    b6_on        = on;
    b6_fall_slot = -1;
    b6_rise_slot = -1;
    b6_cnt       = 0;
    b6_rst_drop  = 1'b0;
    b6_T         = $urandom_range(TINIT_MAX, 16);
  endfunction

  function automatic void set_en(input logic v);
    int lag;
    if (b6_on && en === 1'b1 && v === 1'b0) begin
      lag          = b6_lag_rnd ? $urandom_range(2, 0) : b6_lag;
      b6_rise_slot = -1;
      b6_cnt       = 0;
      if (lag == 0) drv_id(1'b0);
      else          b6_fall_slot = slot_now() + lag;
    end
    en = v;
  endfunction

  always @(negedge clk) begin : p_b6
    if (b6_on) begin
      if (b6_rst_drop) begin
        drv_id(1'b0);
        b6_rst_drop = 1'b0;
      end
      if (b6_fall_slot >= 0 && b6_fall_slot == slot_now()) begin
        drv_id(1'b0);
        b6_fall_slot = -1;
      end
      if (b6_rise_slot >= 0 && b6_rise_slot == slot_now()) begin
        drv_id(1'b1);
        b6_rise_slot = -1;
        b6_cnt       = 0;
        b6_T         = $urandom_range(TINIT_MAX, 16);
      end
    end
  end

  // cfg_clk_settle_cyc: quasi-static, written only while en is Low (Table 4-2, REQ-057).
  int chg_state;          // coverage: 1 after a change, 2 once the next LP sequence is an HS request

  function automatic void set_cfg(input int v);
    if (en !== 1'b0) sb_error($sformatf("bench: cfg_clk_settle_cyc %0d written while en is High", v));
    if (cfg_settle !== 8'(v)) begin
      cov(1, cfg_idx(v));
      chg_state = 1;
    end
    cfg_settle = 8'(v);
  endfunction

  // ------------------------------------------------------------------ reference model
  clocking cb @(posedge clk);
    default input #1step;
    input rst_n, en, init_done, lp_state, clk_active, cfg_settle, stopstate, ulpsactivenot,
          ulpsclknot, rxclkactivehs, sts_state, sts_abort_tgl, hs_en, term_en, byteclk_en;
  endclocking

  // reference_model.next_state, priority below core_rst_n (handled by the caller).
  function automatic int ref_next(input int c, input logic en_s, input logic [1:0] lp,
                                  input logic ca, input logic idn, input int n, input int m);
    int nx;
    if (en_s !== 1'b1)  return CL_INIT;                              // D5
    if (c == CL_INIT)   return (idn === 1'b1) ? CL_STOP : CL_INIT;   // D1, D4
    if (lp === LP11)    return CL_STOP;                              // D3
    nx = c;
    case (c)
      CL_STOP:      if (lp === LP01) nx = CL_HS_RQST; else if (lp === LP10) nx = CL_ULPS_RQST;
      CL_HS_RQST:   if (lp === LP00) nx = CL_HS_PRPR; else if (lp === LP10) nx = CL_WAIT;
      CL_HS_PRPR:   nx = CL_HS_TERM;
      CL_HS_TERM:   if (ca === 1'b1 && n >= m) nx = CL_HS_CLK;
      CL_HS_CLK:    if (ca !== 1'b1) nx = CL_HS_END;
      CL_ULPS_RQST: if (lp === LP00) nx = CL_ULPS; else if (lp === LP01) nx = CL_WAIT;
      CL_ULPS:      if (lp === LP10) nx = CL_ULPS_EXIT;
      default:      ;   // CL_HS_END, CL_ULPS_EXIT, CL_WAIT: only LP-11 (D9)
    endcase
    return nx;
  endfunction

  function automatic logic [6:0] exp_out(input int c);   // {stop, rx, uanot, ucnot, hs, term, bce}
    return {MK_STOP[c], MK_RX[c], MK_UANOT[c], MK_UCNOT[c], MK_HS[c], MK_TERM[c], MK_BCE[c]};
  endfunction

  int         m_code;        // expected code at edge cyc
  int         m_next;        // expected code at edge cyc + 1: the state of the FSM in this cycle
  bit         m_tg;          // E of abort_toggle
  int         m_arc = -1;    // edge of the abort arc whose window is open
  bit         m_land1;       // the change of the open window was seen at its first edge
  int         m_f;           // f of the current visit of CL_HS_TERM
  int         m_n;           // n(k) at edge cyc (0 outside CL_HS_TERM)
  int         m_m;           // M at edge cyc
  bit         rst_fell;      // core_rst_n fell since the last rising edge
  bit         rst_high_seen; // core_rst_n has been High (a later fall is a fall between edges)
  // samples at the edge (s_) and at the edge before (q_)
  logic       s_rst, s_en, s_id, s_ca, s_tg;
  logic [1:0] s_lp;
  logic [7:0] s_cfg;
  logic [3:0] s_st;
  logic       q_rst = 1'b0, q_en = 1'b0, q_id = 1'b0, q_ca = 1'b0;
  logic [1:0] q_lp = LP11;
  logic [7:0] q_cfg = 8'd33;
  int         q_n, q_m;
  bit         have_q;

  // The state of the FSM during this cycle (the code the next edge samples).
  function automatic int st();
    if (rst_n !== 1'b1 || rst_fell) return CL_INIT;
    return m_next;
  endfunction

  function automatic int m_cur();
    return (cfg_settle == 8'd0) ? 1 : int'(cfg_settle);
  endfunction

  // n(k) of the next edge when the FSM is in CL_HS_TERM during this cycle, 0 otherwise.
  function automatic int n_up();
    if (st() != CL_HS_TERM) return 0;
    if (m_code == CL_HS_TERM) return cyc - m_f + 2;
    return 1;
  endfunction

  // The state of the FSM during the next cycle with the inputs driven now.
  function automatic int st_after();
    if (rst_n !== 1'b1) return CL_INIT;
    return ref_next(st(), en, lp_int, ca_int, id_int, n_up(), m_cur());
  endfunction

  // The toggle once the open window, if any, is closed.
  function automatic bit tg_final();
    return (m_arc >= 0) ? !m_tg : m_tg;
  endfunction

  always @(negedge rst_n) begin : p_rst_fall
    rst_fell = 1'b1;
    if (rst_high_seen) begin
      cov(75, m_next);                    // core_rst_n falling between edges in this state
      if (m_arc >= 0) cov(73);            // inside the window of an abort arc
      else if (m_tg) cov(72);             // with sts_abort_tgl at 1
    end
    if (b6_on) begin
      b6_rst_drop  = 1'b1;
      b6_fall_slot = -1;
      b6_rise_slot = -1;
      b6_cnt       = 0;
    end
  end

  always @(posedge rst_n) rst_high_seen = 1'b1;

  // ------------------------------------------------------------------ coverage state
  realtime t_pos_prev = -1.0;
  bit      clk_bad;
  int      n_pos;
  int      run_init11;                 // edges of LP-11 in CL_INIT, en High, init_done Low
  int      en_run;                     // en Low run: edges, start code, init_done held High
  int      en_code;
  bit      en_id_ok, en_after_arc1;
  int      last_arc_j = -100;
  bit      last_arc_tg;
  int      prev_arc_j = -1;            // previous arc (no reset in between)
  int      min_run;                    // shortest line-state run since that arc
  logic [1:0] lr_val = LP11;
  int      lr_len, lr_start;
  int      clk_len, ulps_len, wait_len, wait_kind, w_lp_run;
  logic [1:0] w_lp;
  int      v_lastlow, v_e00 = -1, v_first_high = -1;
  bit      v_any_high, v_all_high, v_pulse, v_pulse_pre;
  bit      pend_cut_lp, pend_cut_en, pend_mm1;
  int      prev_code;                  // code at edge cyc - 2 (CL_HS_PRPR of one cycle)

  always @(posedge clk) begin : p_clk_period
    if (t_pos_prev >= 0.0 && ($realtime - t_pos_prev) != 5.0) clk_bad = 1'b1;
    t_pos_prev = $realtime;
    n_pos++;
  end

  // Coverage at edge cyc: c the code at cyc, pc the code at cyc - 1, riv a reset in (cyc - 1, cyc].
  function automatic void cov_step(input int c, input int pc, input bit riv);
    logic [6:0] o;
    int a, m, k;
    o = exp_out(c);
    cov(11, c);
    if (!$isunknown({stopstate, rxclkactivehs, ulpsactivenot, ulpsclknot, hs_en, term_en,
                     byteclk_en})) cov(52, c);
    cov(79, 0 + o[6]);  cov(79, 2 + o[4]);  cov(79, 4 + o[3]);  cov(79, 6 + o[5]);
    cov(80, 0 + o[2]);  cov(80, 2 + o[1]);
    cov(81, o[0]);
    if (riv && pc != CL_INIT) cov(12, 20);
    if (s_rst !== 1'b1) begin
      run_init11 = 0;
      en_run     = 0;
      return;
    end
    cov(77, 4 * c + s_lp);
    if (c == CL_STOP && s_en) cov(70, s_lp);
    // REQ-550: en sampled Low with LP-11 at an edge with code 1 to 10
    if (c != CL_INIT && !s_en && s_lp == LP11) cov(83, c - 1);
    // CL_INIT
    if (c == CL_INIT && s_en && !s_id) cov(13, s_lp);
    if (c == CL_INIT && s_en && !s_id && s_lp == LP11) run_init11++;
    else run_init11 = 0;
    if (run_init11 > TINIT_MAX) cov(14);
    if (have_q && !riv && c == CL_INIT && s_id && !q_id) begin
      cov(76);
      if (s_en && q_en && s_lp == LP11) cov(55);
      if (s_en && s_lp != LP11) cov(59, s_lp);
    end
    if (have_q && !riv && s_en && !q_en && q_id && s_id && c == CL_INIT) cov(56);
    if (have_q && !riv && s_en && !q_en && q_id && !s_id) cov(57);
    // settle value, clock activity
    if (c == CL_HS_TERM) cov(82, cfg_idx(s_cfg));
    if (have_q && !riv && c == CL_HS_TERM && s_ca && !q_ca) cov(78, 0);
    if (have_q && !riv && c == CL_HS_CLK && !s_ca && q_ca) cov(78, 1);
    if (have_q && !riv && c == CL_ULPS && pc == CL_ULPS && s_ca != q_ca) cov(44);
    // en Low runs
    if (!riv && have_q) begin
      if (!s_en && q_en) begin
        en_run        = 1;
        en_code       = c;
        en_id_ok      = q_id && s_id;
        en_after_arc1 = (cyc == last_arc_j + 1);
        cov(5, c);
        cov(54, c);
        if (s_tg === 1'b1) cov(7);
        if (cyc == last_arc_j + 1) cov(8, 0 + last_arc_tg);
        if (cyc == last_arc_j + 2) cov(8, 2 + last_arc_tg);
        if (c == CL_HS_TERM && m_m >= 2 && m_n == m_m - 1) pend_mm1 = 1'b1;
      end else if (!s_en && en_run > 0) begin
        en_run++;
        if (!s_id) en_id_ok = 1'b0;
      end else if (s_en && !q_en && en_run > 0) begin
        if (en_run == 1) cov(6, 0);
        if (en_run >= 10 && en_run <= 100) cov(6, 1);
        if (en_run == 1 && en_after_arc1) cov(9);
        if (en_run == 1 && en_id_ok && s_id) begin
          k = (en_code == CL_STOP) ? 0 : (en_code == CL_HS_CLK) ? 1 : (en_code == CL_ULPS) ? 2 :
              (en_code == CL_WAIT) ? 3 : -1;
          cov(10, k);
          cov(58, k);
        end
        en_run = 0;
      end
    end else en_run = 0;
    // visits
    if (c == CL_HS_CLK) clk_len = (pc == CL_HS_CLK && !riv) ? clk_len + 1 : 1;
    if (c == CL_ULPS) begin
      ulps_len = (pc == CL_ULPS && !riv) ? ulps_len + 1 : 1;
      if (ulps_len > 1000) cov(41);
    end
    if (c == CL_WAIT) begin
      if (pc != CL_WAIT || riv) begin
        wait_len  = 1;
        wait_kind = (pc == CL_HS_RQST) ? 0 : (pc == CL_ULPS_RQST) ? 1 : -1;
        w_lp      = s_lp;
        w_lp_run  = 1;
      end else begin
        wait_len++;
        if (s_lp == w_lp) w_lp_run++;
        else begin
          w_lp     = s_lp;
          w_lp_run = 1;
        end
      end
      if (w_lp_run >= 200 && w_lp != LP11) cov(48, w_lp);
    end
    if (c == CL_STOP) v_pulse_pre = 1'b0;
    if ((c == CL_HS_RQST || c == CL_HS_PRPR) && s_ca) v_pulse_pre = 1'b1;
    if (c == CL_HS_TERM) begin
      if (pc != CL_HS_TERM || riv) begin
        v_lastlow  = -1;
        v_any_high = 1'b0;
        v_all_high = 1'b1;
        v_pulse    = v_pulse_pre;
      end
      if (s_ca) v_any_high = 1'b1;
      else begin
        v_lastlow  = cyc;
        v_all_high = 1'b0;
      end
      if (s_ca && m_n < m_m) v_pulse = 1'b1;
      if (m_n == m_m && !s_ca && v_pulse) cov(66);
    end
    if ((c == CL_HS_PRPR || c == CL_HS_TERM) && v_first_high < 0 && v_e00 >= 0 && s_ca)
      v_first_high = cyc;
    // pairs (pc at cyc - 1, c at cyc) with core_rst_n High in (cyc - 1, cyc]
    if (have_q && !riv) begin
      if (pc != c) begin
        case ({4'(pc), 4'(c)})
          {4'd0, 4'd1}:  k = 0;   {4'd1, 4'd2}:  k = 1;   {4'd1, 4'd7}:  k = 2;
          {4'd2, 4'd3}:  k = 3;   {4'd2, 4'd10}: k = 4;   {4'd2, 4'd1}:  k = 5;
          {4'd3, 4'd4}:  k = 6;   {4'd3, 4'd1}:  k = 7;   {4'd4, 4'd5}:  k = 8;
          {4'd4, 4'd1}:  k = 9;   {4'd5, 4'd6}:  k = 10;  {4'd5, 4'd1}:  k = 11;
          {4'd6, 4'd1}:  k = 12;  {4'd7, 4'd8}:  k = 13;  {4'd7, 4'd10}: k = 14;
          {4'd7, 4'd1}:  k = 15;  {4'd8, 4'd9}:  k = 16;  {4'd8, 4'd1}:  k = 17;
          {4'd9, 4'd1}:  k = 18;  {4'd10, 4'd1}: k = 19;
          default:       k = (c == CL_INIT) ? 20 : -1;
        endcase
        cov(12, k);
      end
      if (pc == CL_STOP && c == CL_HS_RQST) cov(15);
      if (pc == CL_STOP && c == CL_ULPS_RQST) cov(16);
      if (pc == CL_STOP && c == CL_STOP && q_en && q_lp == LP00) cov(17, 0);
      if (pc == CL_STOP && c == CL_STOP && q_en && q_lp == LP11) cov(17, 1);
      if (pc == CL_HS_RQST && c == CL_HS_PRPR) cov(18);
      if (pc == CL_HS_RQST && c == CL_STOP) cov(19);
      if (pc == CL_HS_RQST && c == CL_WAIT) cov(20);
      if (pc == CL_HS_RQST && c == CL_HS_RQST && q_lp == LP01) cov(21);
      if (pc == CL_HS_PRPR && c == CL_HS_TERM && prev_code != CL_HS_PRPR) cov(22);
      if (pc == CL_HS_PRPR && q_en && q_lp == LP11) begin
        cov(23);
        cov(51, 0);
      end
      if (pc == CL_HS_PRPR && q_en && (q_lp == LP01 || q_lp == LP10)) cov(24, q_lp - 1);
      if (pc == CL_HS_TERM && c == CL_HS_CLK) cov(25, cfg_idx(q_cfg));
      if (pc == CL_HS_TERM && q_en && (q_lp == LP01 || q_lp == LP10)) cov(26, q_lp - 1);
      if (pc == CL_HS_TERM && q_en && q_lp == LP11 && q_ca && q_n == q_m) cov(28);
      if (pc == CL_HS_TERM && q_en && q_lp == LP11 && q_ca && q_n >= q_m) cov(51, 1);
      if (pc == CL_HS_CLK && c == CL_HS_END) begin
        cov(29);
        if (clk_len == 1) cov(30, 0);
        if (clk_len >= 20000) cov(30, 1);
        cov(69, (clk_len >= 4) ? 3 : clk_len - 1);
      end
      if (pc == CL_HS_CLK && q_en && q_ca && q_lp != LP11) cov(31, q_lp);
      if (pc == CL_HS_CLK && q_en && !q_ca && q_lp == LP11) cov(51, 2);
      if (pc == CL_HS_END && c == CL_STOP) cov(32);
      if (pc == CL_HS_END && c == CL_HS_END && q_ca) cov(33);
      if (pc == CL_HS_END && c == CL_HS_END && q_lp != LP11) cov(34, q_lp);
      if (pc == CL_ULPS_RQST && c == CL_ULPS) cov(35);
      if (pc == CL_ULPS_RQST && c == CL_STOP) cov(36);
      if (pc == CL_ULPS_RQST && c == CL_WAIT) begin
        cov(37);
        cov(39, m_tg);
      end
      if (pc == CL_ULPS_RQST && c == CL_ULPS_RQST && q_lp == LP10) cov(38);
      if (pc == CL_ULPS && c == CL_ULPS && (q_lp == LP00 || q_lp == LP01)) cov(42, q_lp);
      if (pc == CL_ULPS && c == CL_ULPS_EXIT) cov(43);
      if (pc == CL_ULPS_EXIT && c == CL_STOP) cov(45);
      if (pc == CL_ULPS_EXIT && c == CL_ULPS_EXIT && q_lp != LP11) cov(46, q_lp);
      if (pc == CL_WAIT && c == CL_STOP) cov(47);
      if (pc == CL_WAIT && c != CL_WAIT && wait_kind >= 0) begin
        cov(49, 2 * wait_kind + ((wait_len > 1) ? 1 : 0));
        if (wait_kind == 1) cov(40, (wait_len > 1) ? 1 : 0);
      end
      if (pc != CL_INIT && q_en && q_lp == LP11) cov(50, pc - 1);
      if (c == CL_HS_CLK && pc != CL_HS_CLK) cov(68, 0);
      if (pc == CL_HS_CLK && c != CL_HS_CLK) cov(68, 1);
      // HS entry
      if (pc == CL_HS_RQST && c == CL_HS_PRPR && q_lp == LP00) begin
        v_e00        = cyc - 1;
        v_first_high = q_ca ? cyc - 1 : s_ca ? cyc : -1;
      end
      if (chg_state == 1 && pc == CL_STOP && c != CL_STOP)
        chg_state = (c == CL_HS_RQST) ? 2 : 0;
      if (chg_state == 2 && pc == CL_HS_RQST && c != CL_HS_RQST && c != CL_HS_PRPR) chg_state = 0;
      if (pc == CL_HS_PRPR && c == CL_HS_TERM) begin
        if (chg_state == 2) cov(2);
        chg_state = 0;
        if (pend_cut_lp) cov(62, 0);
        if (pend_cut_en) cov(62, 1);
        if (pend_mm1) cov(63);
        pend_cut_lp = 1'b0;
        pend_cut_en = 1'b0;
        pend_mm1    = 1'b0;
      end
      // end of a visit of CL_HS_TERM (m_f is the f of that visit)
      if (pc == CL_HS_TERM && c != CL_HS_TERM) begin
        m = q_m;
        if (c == CL_HS_CLK) begin
          a = (v_lastlow >= m_f) ? v_lastlow - m_f + 1 : 0;
          if (a - m >= -2 && a - m <= 1) cov(27, a - m + 2);
          if (a >= m + 2) cov(61, 0);
          if (q_cfg == 8'd255 && a > 256) cov(61, 1);
          cov(64, (a < m - 1) ? 0 : (a == m - 1) ? 1 : 2);
          if (v_all_high) cov(60, cfg_idx(q_cfg));
          if (q_cfg == 8'd33 && v_e00 >= 0 && v_first_high >= 0 &&
              v_first_high - v_e00 >= 55 && v_first_high - v_e00 <= 120) cov(67);
        end else begin
          if (!v_any_high && cyc - m_f > m) cov(65);
          if (c == CL_STOP && q_lp == LP11) pend_cut_lp = 1'b1;
          if (c == CL_INIT && !q_en) pend_cut_en = 1'b1;
        end
        if (log_visits)
          $display("VISIT CL_HS_TERM f %0d length %0d cfg_clk_settle_cyc %0d M %0d a %0d exit code %0d",
                   m_f, cyc - m_f, q_cfg, m,
                   (c == CL_HS_CLK) ? ((v_lastlow >= m_f) ? v_lastlow - m_f + 1 : 0) : -1, c);
        v_e00        = -1;
        v_first_high = -1;
      end
    end
  endfunction

  always @(cb) begin : p_model
    bit         riv;
    int         pc;
    logic [6:0] got_o, exp_o;
    cyc++;
    s_rst = cb.rst_n;
    s_en  = cb.en;
    s_id  = cb.init_done;
    s_lp  = cb.lp_state;
    s_ca  = cb.clk_active;
    s_cfg = cb.cfg_settle;
    s_st  = cb.sts_state;
    s_tg  = cb.sts_abort_tgl;
    got_o = {cb.stopstate, cb.rxclkactivehs, cb.ulpsactivenot, cb.ulpsclknot, cb.hs_en,
             cb.term_en, cb.byteclk_en};
    // core_rst_n Low at some time in (cyc - 1, cyc]: sampled Low before, a fall between, or Low now
    riv      = rst_fell || (q_rst !== 1'b1) || (s_rst !== 1'b1);
    rst_fell = 1'b0;
    pc       = m_code;
    m_code   = riv ? CL_INIT : m_next;
    m_m      = (s_cfg == 8'd0) ? 1 : int'(s_cfg);
    if (m_code == CL_HS_TERM) begin
      if (pc != CL_HS_TERM || riv) m_f = cyc;
      m_n = cyc - m_f + 1;
    end else m_n = 0;

    // ---------------------------------------------------------------- scoreboard
    n_checked++;
    exp_o = exp_out(m_code);
    if (s_st !== 4'(m_code))
      sb_error($sformatf("sts_state %0d, model %0d", s_st, m_code));
    if (got_o !== exp_o)
      sb_error($sformatf("outputs {stopstate,rxclkactivehs,ulpsactivenot,ulpsclknot,hs_en,term_en,byteclk_en} %b, model %b (code %0d)",
                         got_o, exp_o, m_code));
    if (riv) begin
      if (s_tg !== 1'b0) sb_error($sformatf("sts_abort_tgl %b in reset, model 0", s_tg));
      m_tg  = 1'b0;
      m_arc = -1;
    end else if (m_arc >= 0 && cyc == m_arc + 1) begin
      if ($isunknown(s_tg)) sb_error("sts_abort_tgl X in the window of an abort arc");
      m_land1 = (s_tg === !m_tg);
      if (m_land1) cov(74, 0);
    end else if (m_arc >= 0 && cyc == m_arc + 2) begin
      if (s_tg !== !m_tg)
        sb_error($sformatf("sts_abort_tgl %b at the second edge after the abort arc at %0d, model %b",
                           s_tg, m_arc, !m_tg));
      if (!m_land1) cov(74, 1);
      cov(71, m_tg);
      m_tg  = !m_tg;
      m_arc = -1;
    end else if (s_tg !== m_tg)
      sb_error($sformatf("sts_abort_tgl %b, model %b", s_tg, m_tg));

    // line-state runs between two abort arcs (coverage of REQ-061): a run that ended before this edge
    // and started at or after the previous arc counts
    if (riv) prev_arc_j = -1;
    if (s_lp === lr_val) lr_len++;
    else begin
      if (prev_arc_j >= 0 && lr_start >= prev_arc_j && lr_len < min_run) min_run = lr_len;
      lr_val   = s_lp;
      lr_len   = 1;
      lr_start = cyc;
    end

    cov_step(m_code, pc, riv);

    // abort arc at this edge (D6): the window is the edges cyc + 1 and cyc + 2
    if (!riv && s_rst === 1'b1 && s_en === 1'b1 && m_code == CL_HS_RQST && s_lp === LP10) begin
      if (prev_arc_j >= 0) begin
        if (cyc - prev_arc_j == 3) cov(3);
        if (min_run >= 3) cov(4);
      end
      prev_arc_j  = cyc;
      min_run     = 1000000;
      m_arc       = cyc;
      m_land1     = 1'b0;
      last_arc_j  = cyc;
      last_arc_tg = m_tg;
    end

    // ---------------------------------------------------------------- prediction for cyc + 1
    m_next = (s_rst !== 1'b1) ? CL_INIT : ref_next(m_code, s_en, s_lp, s_ca, s_id, m_n, m_m);

    // ---------------------------------------------------------------- model of Block No. 6: rise
    if (b6_on && b6_rise_slot < 0) begin
      if (s_rst === 1'b1 && s_en === 1'b1 && s_id === 1'b0 && s_lp === LP11) b6_cnt++;
      else b6_cnt = 0;
      if (b6_cnt >= b6_T) b6_rise_slot = cyc + 1;
    end

    prev_code = pc;
    q_rst     = s_rst;
    q_en      = s_en;
    q_id      = s_id;
    q_lp      = s_lp;
    q_ca      = s_ca;
    q_cfg     = s_cfg;
    q_n       = m_n;
    q_m       = m_m;
    have_q    = 1'b1;
  end

  // ------------------------------------------------------------------ glitches (TC-012)
  bit glitch_on;

  function automatic logic [1:0] other_lp(input logic [1:0] v);
    logic [1:0] g;
    g = 2'($urandom_range(3, 0));
    if (g == v) g = ~v;
    return g;
  endfunction

  // Another value applied 1.0 ns after a rising edge and removed at 3.5 ns, or applied at 2.5 ns
  // (after the drives of that falling edge) and removed at 4.0 ns: the value sampled at the next rising
  // edge is the intended one.
  task automatic do_glitch(input int sig, input bit late);
    if (late) begin
      #2.5;
      #0;
    end else #1.0;
    if (glitching[sig] || rst_n !== 1'b1) return;
    glitching[sig] = 1'b1;
    cov(53, 11 * sig + st());
    case (sig)
      0:       lp_state   = other_lp(lp_int);
      1:       clk_active = !ca_int;
      default: init_done  = !id_int;
    endcase
    if (late) #1.5;
    else      #2.5;
    case (sig)
      0:       lp_state   = lp_int;
      1:       clk_active = ca_int;
      default: init_done  = id_int;
    endcase
    glitching[sig] = 1'b0;
  endtask

  always @(posedge clk)
    if (glitch_on && rst_n === 1'b1 && $urandom_range(99, 0) < 75)
      fork
        do_glitch($urandom_range(2, 0), $urandom_range(1, 0));
      join_none

  // ------------------------------------------------------------------ helpers of the tests
  task automatic tick(input int n = 1);
    repeat (n) @(negedge clk);
  endtask

  task automatic hold_lp(input logic [1:0] v, input int n);
    drv_lp(v);
    tick(n);
  endtask

  task automatic wait_st(input int s, input int max = 2000);
    int i;
    i = 0;
    while (st() != s && i < max) begin
      tick();
      i++;
    end
    if (st() != s) sb_error($sformatf("bench: state %0d not reached in %0d cycles (state %0d)", s, max, st()));
  endtask

  function automatic void expect_st(input int s, input string what);
    if (st() != s) sb_error($sformatf("bench: %s: state %0d, expected %0d", what, st(), s));
  endfunction

  // en High, LP-11 until CL_STOP (init_done from the model of Block No. 6, or driven High), then LP-11
  // held 3 cycles in CL_STOP.
  task automatic lane_up();
    drv_lp(LP11);
    drv_ca(1'b0);
    if (!b6_on) drv_id(1'b1);
    set_en(1'b1);
    wait_st(CL_STOP, 4 * TINIT_MAX + 20);
    tick(3);
  endtask

  // LP-11 until CL_STOP from any state but CL_INIT, held 3 cycles.
  task automatic to_stop();
    drv_ca(1'b0);
    drv_lp(LP11);
    if (st() == CL_INIT) lane_up();
    else begin
      wait_st(CL_STOP, 4);
      tick(3);
    end
  endtask

  // en Low for n sampled edges; a new value of cfg_clk_settle_cyc (new_cfg >= 0) is written at the
  // second falling edge, while en is Low, when n >= 2. en is left Low.
  task automatic en_low(input int n, input int new_cfg = -1);
    set_en(1'b0);
    tick(1);
    if (new_cfg >= 0 && n >= 2) set_cfg(new_cfg);
    if (n > 1) tick(n - 1);
  endtask

  // From CL_STOP by the regular sequences (each line state held h cycles before the one that moves on).
  task automatic reach(input int s, input int h = 3);
    case (s)
      CL_STOP:      ;
      CL_HS_RQST:   hold_lp(LP01, h);
      CL_HS_PRPR:   begin hold_lp(LP01, h); hold_lp(LP00, 1); end
      CL_HS_TERM:   begin drv_ca(1'b0); hold_lp(LP01, h); hold_lp(LP00, 2); end
      CL_HS_CLK:    begin reach(CL_HS_TERM, h); drv_ca(1'b1); wait_st(CL_HS_CLK, 300); end
      CL_HS_END:    begin reach(CL_HS_CLK, h); drv_ca(1'b0); tick(1); end
      CL_ULPS_RQST: hold_lp(LP10, h);
      CL_ULPS:      begin hold_lp(LP10, h); hold_lp(LP00, 1); end
      CL_ULPS_EXIT: begin hold_lp(LP10, h); hold_lp(LP00, h); hold_lp(LP10, 1); end
      CL_WAIT:      begin hold_lp(LP10, h); hold_lp(LP01, 1); end   // aborted ULPS entry (D6)
      default:      ;
    endcase
    expect_st(s, "reach");
  endtask

  // Aborted HS request from CL_STOP (one change of sts_abort_tgl), back to CL_STOP.
  task automatic hs_abort(input int h = 3);
    hold_lp(LP01, h);
    hold_lp(LP10, h);
    hold_lp(LP11, 3);
    expect_st(CL_STOP, "hs_abort");
  endtask

  task automatic ensure_tgl(input bit v);
    if (tg_final() != v) hs_abort(3);
  endtask

  // An HS entry from CL_STOP with clk_active High from before the entry, CL_HS_CLK for hold cycles,
  // the clock lost, LP-11.
  task automatic hs_burst(input int hold = 5);
    drv_ca(1'b1);
    hold_lp(LP01, 3);
    hold_lp(LP00, 2);
    wait_st(CL_HS_CLK, 300);
    if (hold > 1) tick(hold - 1);
    drv_ca(1'b0);
    tick(2);
    to_stop();
  endtask

  // Includes of the tests: each defines one task tc_0nn.
`include "tests/tc_001.svh"
`include "tests/tc_002.svh"
`include "tests/tc_003.svh"
`include "tests/tc_004.svh"
`include "tests/tc_005.svh"
`include "tests/tc_006.svh"
`include "tests/tc_007.svh"
`include "tests/tc_008.svh"
`include "tests/tc_009.svh"
`include "tests/tc_010.svh"
`include "tests/tc_011.svh"
`include "tests/tc_012.svh"
`include "tests/tc_013.svh"

  // ------------------------------------------------------------------ main
  initial begin : p_main
    int seed, nrst, nhit;
    if (!$value$plusargs("TC=%s", tc_name)) tc_name = "tc_001";
    if ($value$plusargs("SEED=%d", seed)) process::self().srandom(seed);
    else if (!$value$plusargs("ntb_random_seed=%d", seed)) seed = 1;
    $display("tb_cl_ctrl: %s, seed %0d, one configuration (no parameter), cfg_clk_settle_cyc %0d",
             tc_name, seed, cfg_settle);
    b6_set(1'b0);
    // core_rst_n asserted at time 0, after the first delta so that every process sees the fall
    rst_n = 1'bx;
    #0;
    rst_n = 1'b0;
    nrst  = (tc_name == "tc_001") ? 5 : 3;
    repeat (nrst) @(posedge clk);
    @(negedge clk);
    rst_n = 1'b1;   // released at a falling edge, en and init_done Low
    tick(2);
    case (tc_name)
      "tc_001": tc_001();
      "tc_002": tc_002();
      "tc_003": tc_003();
      "tc_004": tc_004();
      "tc_005": tc_005();
      "tc_006": tc_006();
      "tc_007": tc_007();
      "tc_008": tc_008();
      "tc_009": tc_009();
      "tc_010": tc_010();
      "tc_011": tc_011();
      "tc_012": tc_012();
      "tc_013": tc_013();
      default: begin
        $display("RESULT: FAIL (unknown test %s)", tc_name);
        $fflush();
        exit(1);
      end
    endcase
    glitch_on = 1'b0;
    tick(8);
    u_sva.report();
    if (!clk_bad && n_pos > 2) cov(0);
    nhit = 0;
    for (int p = 0; p < NCP; p++)
      if (cov_n(p) == cp_nsub[p] || (p == 74 && cov_n(p) > 0)) begin
        $display("COVBIN %s", cp_name[p]);
        nhit++;
      end else if (cov_n(p) > 0)
        $display("COVMISS %s (%0d of %0d bins)", cp_name[p], cov_n(p), cp_nsub[p]);
    $display("coverage points hit in this test: %0d of %0d; edges compared with the model: %0d",
             nhit, NCP, n_checked);
    if (errors == 0 && u_sva.fail_total() == 0 && u_sva.env_fail_total() == 0 && n_checked > 0) begin
      $display("RESULT: ALL PASS (%s)", tc_name);
      $finish;
    end
    $display({"RESULT: FAIL (%s: %0d scoreboard errors, %0d assertion failures,",
              " %0d environment faults)"}, tc_name, errors, u_sva.fail_total(),
             u_sva.env_fail_total());
    $fflush();
    exit(1);
  end

  initial begin : p_watchdog
    #20ms;
    $display("RESULT: FAIL (%s: watchdog)", tc_name);
    $fflush();
    exit(1);
  end
endmodule
