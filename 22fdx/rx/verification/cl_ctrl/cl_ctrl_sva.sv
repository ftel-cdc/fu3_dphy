// Checker of the unit cl_ctrl (Clock Lane Control, Block No. 2): the properties SVA-001 to SVA-012 of
// the verification contract (schemas/selected_testplan.json, key "properties"), derived from the
// contract only (schemas/verification_contract.json: reference_model and the user decisions D1 to D10
// of Gate 3a), never from RTL. Every port of the design is an input; the bench instantiates the
// checker on its own signals (no bind file).
// Sampling: every check of a rising edge runs on the values sampled at that edge (clocking block,
// input #1step: the values of the cycle that ends there, before the flip-flops of the design update).
// "At edge k" is the value sampled at rising edge k (reference_model.convention). Two checks are
// event-based: SVA-001 checks the values in the time step of every fall of core_rst_n (1 ps after the
// fall, no clock edge in between), and SVA-010 sees every change of an output at any time step.
// Reset rule E2 of Gate 3a: a property that relates edge k to edge k + 1 is disabled when core_rst_n is
// Low at any time in (k, k + 1] (it was sampled Low at k, it fell between k and k + 1, or it is sampled
// Low at k + 1); SVA-001 owns that interval. No property is ever disabled on en.
// The model of this file is written apart from the reference model of the bench: the next state of
// reference_model.next_state in the order of reference_model.priority, the settle rule with
// n(k) = k - f + 1 and M = max(cfg_clk_settle_cyc, 1) (settle_notation, D1, D2), and the abort windows
// of reference_model.abort_toggle (D6, D7), all computed from the observed sts_state.
// Each property counts its triggers (hits) and its failures (fails); report() prints one line per
// property: "SVA  <id> <text> <requirements> hits <n> fails <n>". SVA-012 checks the environment
// (the bench), not the design: its failures are faults of the bench, counted apart.
`timescale 1ns/1ps
module cl_ctrl_sva (
  input logic       i_core_clk,
  input logic       i_core_rst_n,
  input logic       i_en,
  input logic       i_init_done,
  input logic [1:0] i_lp_state,
  input logic       i_clk_active,
  input logic       o_stopstate,
  input logic       o_ulpsactivenot,
  input logic       o_ulpsclknot,
  input logic       o_rxclkactivehs,
  input logic [3:0] o_sts_state,
  input logic       o_sts_abort_tgl,
  input logic       o_hs_en,
  input logic       o_term_en,
  input logic       o_byteclk_en,
  input logic [7:0] i_cfg_clk_settle_cyc
);
  localparam int NP = 12;

  // ------------------------------------------------------------------ property table
  string id   [NP] = '{"SVA-001", "SVA-002", "SVA-003", "SVA-004", "SVA-005", "SVA-006",
                       "SVA-007", "SVA-008", "SVA-009", "SVA-010", "SVA-011", "SVA-012"};
  string req  [NP] = '{"REQ-097,REQ-446,REQ-470,REQ-475",
                       "REQ-445,REQ-476",
                       {"REQ-063,REQ-084,REQ-085,REQ-086,REQ-087,REQ-088,REQ-089,REQ-090,REQ-091,",
                        "REQ-092,REQ-093,REQ-094,REQ-095,REQ-097,REQ-551,REQ-102,REQ-445,REQ-475,",
                        "REQ-476,REQ-478,REQ-479"},
                       "REQ-084,REQ-086,REQ-087,REQ-092,REQ-096",
                       {"REQ-084,REQ-085,REQ-086,REQ-087,REQ-088,REQ-090,REQ-091,REQ-092,REQ-093,",
                        "REQ-094,REQ-095,REQ-549,REQ-096,REQ-550,REQ-551,REQ-552,REQ-099,REQ-444,",
                        "REQ-445,REQ-472,REQ-473"},
                       "REQ-047,REQ-057,REQ-084,REQ-089,REQ-549,REQ-100,REQ-101,REQ-474,REQ-480",
                       "REQ-063,REQ-550,REQ-097,REQ-471",
                       "REQ-061,REQ-087,REQ-092,REQ-551,REQ-552,REQ-446,REQ-477",
                       "REQ-061,REQ-446,REQ-477",
                       "REQ-047,REQ-063,REQ-098,REQ-469",
                       "REQ-089,REQ-090,REQ-549,REQ-101,REQ-102,REQ-103,REQ-474,REQ-479",
                       "REQ-057,REQ-480"};
  string text [NP] = '{"reset: code 0, toggle 0, inactive values at the fall and in reset",
                       "codes 0 to 10 only, no output X or Z",
                       "outputs equal the row of the code (outputs_per_state)",
                       "legal arcs; to code 0 only on en Low or reset",
                       "next state = reference_model.next_state (one edge, total)",
                       "settle: code 5 at k + 1 iff n(k) >= M and clk_active at k",
                       "en Low: synchronous hold, toggle kept but the owed change",
                       "abort toggle: one change per HS abort arc window, none else",
                       "toggle spacing: changes 3 edges apart, CL_STOP between arcs",
                       "outputs change only at a rising edge or a fall of core_rst_n",
                       "rxclkactivehs = byteclk_en; rise on code 4, fall on clock loss",
                       "environment: cfg changed only with en Low, inputs known"};
  int unsigned hits  [NP];
  int unsigned fails [NP];

  // Counts a trigger and returns 1 when a failure is to be printed (the first 10 of a property).
  function automatic bit fail_now(input int k, input logic ok);
    hits[k]++;
    if (ok !== 1'b1) begin
      fails[k]++;
      return (fails[k] <= 10);
    end
    return 1'b0;
  endfunction

  // ------------------------------------------------------------------ reference_model tables
  // Output vector, bit order: {stopstate, rxclkactivehs, ulpsactivenot, ulpsclknot, hs_en, term_en,
  // byteclk_en}. Inactive values = reset values = the row of CL_INIT (HAS 5.1, Table 4-3).
  localparam logic [6:0] INACT = 7'b0011000;

  // reference_model.outputs_per_state (Table 4-4, its bullets, Figure 4-4)
  function automatic logic [6:0] row_of(input logic [3:0] c);
    case (c)
      4'd1:    return 7'b1011000;   // CL_STOP:      stopstate 1
      4'd3:    return 7'b0011010;   // CL_HS_PRPR:   term_en 1
      4'd4:    return 7'b0011110;   // CL_HS_TERM:   hs_en 1, term_en 1
      4'd5:    return 7'b0111111;   // CL_HS_CLK:    rxclkactivehs, hs_en, term_en, byteclk_en 1
      4'd6:    return 7'b0011010;   // CL_HS_END:    term_en 1 (HS-RX disabled)
      4'd8:    return 7'b0000000;   // CL_ULPS:      ulpsactivenot 0, ulpsclknot 0
      4'd9:    return 7'b0010000;   // CL_ULPS_EXIT: ulpsactivenot 1, ulpsclknot 0
      default: return INACT;        // CL_INIT, CL_HS_RQST, CL_ULPS_RQST, CL_WAIT
    endcase
  endfunction

  // A known code of Table 6-3 for the clock lane (0 to 10).
  function automatic bit code_ok(input logic [3:0] c);
    return !$isunknown(c) && (c <= 4'd10);
  endfunction

  // reference_model.legal_arcs, the arcs to a code other than 0 (the arc to CL_INIT is in SVA-004).
  function automatic bit arc_ok(input int a, input int b);
    case (a)
      0:  return b == 1;
      1:  return b == 2 || b == 7;
      2:  return b == 3 || b == 10 || b == 1;
      3:  return b == 4 || b == 1;
      4:  return b == 5 || b == 1;
      5:  return b == 6 || b == 1;
      6:  return b == 1;
      7:  return b == 8 || b == 10 || b == 1;
      8:  return b == 9 || b == 1;
      9:  return b == 1;
      10: return b == 1;
      default: return 1'b0;
    endcase
  endfunction

  // reference_model.next_state in the order of reference_model.priority: en sampled Low (D5); in
  // CL_INIT init_done as a level (D1, D4); LP-11 in every other state (D3); the exit of the row of
  // Table 4-4, a line state the row does not list keeping the state (D9); the settle rule in
  // CL_HS_TERM (D1, D2). n = n(k), m = M. Lines: LP-11 2'b11, LP-10 2'b10, LP-01 2'b01, LP-00 2'b00.
  function automatic int nxt(input logic en, input logic [3:0] c, input logic [1:0] lp,
                             input logic ca, input logic idn, input int n, input int m);
    if (en == 1'b0)          return 0;
    if (c == 4'd0)           return (idn == 1'b1) ? 1 : 0;
    if (lp == 2'b11)         return 1;
    case (c)
      4'd1:  return (lp == 2'b01) ? 2 : (lp == 2'b10) ? 7 : 1;
      4'd2:  return (lp == 2'b00) ? 3 : (lp == 2'b10) ? 10 : 2;
      4'd3:  return 4;
      4'd4:  return (n >= m && ca == 1'b1) ? 5 : 4;
      4'd5:  return (ca == 1'b1) ? 5 : 6;
      4'd6:  return 6;
      4'd7:  return (lp == 2'b00) ? 8 : (lp == 2'b01) ? 10 : 7;
      4'd8:  return (lp == 2'b10) ? 9 : 8;
      4'd9:  return 9;
      default: return 10;
    endcase
  endfunction

  // ------------------------------------------------------------------ sampling
  clocking cb @(posedge i_core_clk);
    default input #1step;
    input i_core_rst_n, i_en, i_init_done, i_lp_state, i_clk_active, i_cfg_clk_settle_cyc,
          o_stopstate, o_ulpsactivenot, o_ulpsclknot, o_rxclkactivehs, o_sts_state,
          o_sts_abort_tgl, o_hs_en, o_term_en, o_byteclk_en;
  endclocking

  // Values at the current edge (c_) and at the edge before (p_), and the toggle two edges before.
  logic       c_rst, c_en, c_id, c_ca, c_tg;
  logic [1:0] c_lp;
  logic [3:0] c_st;
  logic [7:0] c_cfg;
  logic [6:0] c_out;
  logic       p_rst = 1'b0;   // core_rst_n is Low from time 0
  logic       p_en, p_id, p_ca, p_tg, pp_tg;
  logic [1:0] p_lp;
  logic [3:0] p_st;
  logic [7:0] p_cfg;
  logic [6:0] p_out;
  int         p_n;            // n(k) at the edge before (0 outside CL_HS_TERM)
  int         p_m;            // M at the edge before
  bit         have_p;         // the edge before exists
  bit         rst_fell_q;     // core_rst_n fell since the last rising edge
  bit         released;       // core_rst_n has been sampled High after time 0
  int         ncyc;           // index of the current rising edge (1 = the first)
  int         f_edge;         // f: first edge of the current visit of code 4
  int         last_stop = -100;   // last edge with code 1 sampled

  // Abort arcs (reference_model.abort_toggle): edge j, changes counted in the window j + 1, j + 2,
  // the last edge with code 1 before j (SVA-009).
  typedef struct {
    int j;
    int cnt;
    int stop_e;
  } arc_t;
  arc_t aq[$];
  int   chg_e = -1;           // SVA-009: edge of the last change made while core_rst_n was High
  int   chg_j = -1;           // its arc, -1 when it lies in no window
  int   chg_stop = -100;

  // ------------------------------------------------------------------ SVA-001 and SVA-010 (events)
  realtime t_pos = -1.0;
  realtime t_rf  = -1.0;
  bit      edge_seen;

  always @(posedge i_core_clk) begin
    t_pos     = $realtime;
    edge_seen = 1'b1;
  end

  always @(negedge i_core_rst_n) begin
    t_rf       = $realtime;
    rst_fell_q = 1'b1;
    fork
      chk001_fall();
    join_none
  end

  // REQ-097, REQ-446, REQ-470, REQ-475
  // NL: in the time step of every fall of core_rst_n (asynchronous assertion, Table 4-3), sts_state is
  // 0 (CL_INIT), sts_abort_tgl is 0 (HAS 4.10) and the seven outputs have their inactive values; checked
  // 1 ps after the fall, which no clock edge follows that closely (SVA-001, event part).
  task automatic chk001_fall();
    #0.001;
    if (i_core_rst_n === 1'b0)
      if (fail_now(0, (o_sts_state === 4'd0) && (o_sts_abort_tgl === 1'b0) &&
                      ({o_stopstate, o_rxclkactivehs, o_ulpsactivenot, o_ulpsclknot, o_hs_en,
                        o_term_en, o_byteclk_en} === INACT)))
        $error("SVA-001 failed at %0t: after the fall of core_rst_n sts_state %0d tgl %b outputs %b",
               $realtime, o_sts_state, o_sts_abort_tgl, {o_stopstate, o_rxclkactivehs,
               o_ulpsactivenot, o_ulpsclknot, o_hs_en, o_term_en, o_byteclk_en});
  endtask

  always @(o_stopstate or o_ulpsactivenot or o_ulpsclknot or o_rxclkactivehs or o_sts_state or
           o_sts_abort_tgl or o_hs_en or o_term_en or o_byteclk_en)
    if (edge_seen)
      fork
        chk010($realtime);
      join_none

  // REQ-047, REQ-063, REQ-098, REQ-469
  // NL: from the first rising edge on, an output changes only in the time step of a rising edge of
  // core_clk or of a fall of core_rst_n; a change of an input between two edges (en, lp_state,
  // clk_active, init_done, cfg_clk_settle_cyc, or the release of core_rst_n) never changes an output
  // before the next rising edge. Event-based: every change of an output at any time step is checked,
  // after the other processes of that time step (#0) have recorded the edge.
  task automatic chk010(input realtime t);
    #0;
    if (fail_now(9, (t == t_pos) || (t == t_rf)))
      $error("SVA-010 failed at %0t: an output changed outside a rising edge and a fall of core_rst_n",
             $realtime);
  endtask

  // ------------------------------------------------------------------ checks at the rising edge
  always @(cb) begin : p_edge
    bit   riv;          // core_rst_n Low at some time in (k, k + 1], this edge being k + 1
    bit   in_win;
    int   e, exp_c, n_now, m_now, wi;
    arc_t r;
    ncyc++;
    e     = ncyc;
    c_rst = cb.i_core_rst_n;
    c_en  = cb.i_en;
    c_id  = cb.i_init_done;
    c_lp  = cb.i_lp_state;
    c_ca  = cb.i_clk_active;
    c_cfg = cb.i_cfg_clk_settle_cyc;
    c_st  = cb.o_sts_state;
    c_tg  = cb.o_sts_abort_tgl;
    c_out = {cb.o_stopstate, cb.o_rxclkactivehs, cb.o_ulpsactivenot, cb.o_ulpsclknot, cb.o_hs_en,
             cb.o_term_en, cb.o_byteclk_en};
    riv        = rst_fell_q || (p_rst !== 1'b1) || (c_rst !== 1'b1);
    rst_fell_q = 1'b0;
    if (c_rst === 1'b1) released = 1'b1;

    // ---------------------------------------------------------------- SVA-001
    // REQ-097, REQ-446, REQ-470, REQ-475
    // NL: at every rising edge k + 1 such that core_rst_n was Low at some time in (k, k + 1] (in reset,
    // or the first edge after the release, which samples the values set while it was Low), sts_state
    // is 0, sts_abort_tgl is 0 (a pending change cancelled) and the outputs have their inactive values,
    // whatever the other inputs are.
    if (riv)
      if (fail_now(0, (c_st === 4'd0) && (c_tg === 1'b0) && (c_out === INACT)))
        $error("SVA-001 failed at %0t (edge %0d): in reset sts_state %0d tgl %b outputs %b", $realtime,
               e, c_st, c_tg, c_out);

    // ---------------------------------------------------------------- SVA-002
    // REQ-445, REQ-476
    // NL: at every rising edge, sts_state is one of the codes 0 to 10 of Table 6-3 (11 to 15 never
    // appear) and no output is X or Z.
    if (fail_now(1, code_ok(c_st) && !$isunknown({c_out, c_tg})))
      $error("SVA-002 failed at %0t (edge %0d): sts_state %h tgl %b outputs %b", $realtime, e, c_st,
             c_tg, c_out);

    // ---------------------------------------------------------------- SVA-003
    // REQ-063, REQ-084 to REQ-095, REQ-097, REQ-102, REQ-445, REQ-475, REQ-476, REQ-478, REQ-479
    // NL: at every rising edge, the seven outputs equal the row of reference_model.outputs_per_state
    // for the code at sts_state (Table 4-4, its bullets, Figure 4-4).
    if (code_ok(c_st))
      if (fail_now(2, c_out === row_of(c_st)))
        $error("SVA-003 failed at %0t (edge %0d): code %0d outputs %b, row %b", $realtime, e, c_st,
               c_out, row_of(c_st));

    // ---------------------------------------------------------------- SVA-011 (a)
    // REQ-089, REQ-090, REQ-101, REQ-102, REQ-103, REQ-474, REQ-479
    // NL: rxclkactivehs equals byteclk_en at every rising edge.
    if (fail_now(10, cb.o_rxclkactivehs === cb.o_byteclk_en))
      $error("SVA-011 failed at %0t (edge %0d): rxclkactivehs %b byteclk_en %b", $realtime, e,
             cb.o_rxclkactivehs, cb.o_byteclk_en);

    // ---------------------------------------------------------------- the pair of edges k, k + 1
    if (have_p && !riv) begin
      // -------------------------------------------------------------- SVA-004
      // REQ-084, REQ-086, REQ-087, REQ-092, REQ-096
      // NL: from one rising edge k to the next, sts_state keeps its code or changes along an arc of
      // reference_model.legal_arcs; it changes to 0 only if the code at k is 0 or en was sampled Low
      // at k (the reset case is disabled: SVA-001 owns it); never disabled on en.
      if (code_ok(p_st) && code_ok(c_st))
        if (fail_now(3, (c_st == p_st) || arc_ok(p_st, c_st) || (c_st == 4'd0 && p_en === 1'b0)))
          $error("SVA-004 failed at %0t (edge %0d): code %0d -> %0d (en at k %b) is no legal arc",
                 $realtime, e, p_st, c_st, p_en);

      if (code_ok(p_st) && !$isunknown({p_en, p_lp, p_ca, p_id})) begin
        exp_c = nxt(p_en, p_st, p_lp, p_ca, p_id, p_n, p_m);
        // ------------------------------------------------------------ SVA-005
        // REQ-084 to REQ-088, REQ-090 to REQ-096, REQ-099, REQ-444, REQ-445, REQ-472, REQ-473
        // NL: at every rising edge k with core_rst_n High in (k, k + 1], the code at k + 1 equals
        // reference_model.next_state of en, sts_state, lp_state, clk_active and init_done at k, in the
        // order of reference_model.priority (en Low gives 0, D5; init_done a level in CL_INIT, D4;
        // LP-11 first elsewhere, D3; a line state no row lists keeps the state, D9; settle, D1, D2).
        if (fail_now(4, c_st === 4'(exp_c)))
          $error({"SVA-005 failed at %0t (edge %0d): code %0d, expected %0d from code %0d en %b",
                  " lp %b clk_active %b init_done %b n %0d M %0d"}, $realtime, e, c_st, exp_c, p_st,
                 p_en, p_lp, p_ca, p_id, p_n, p_m);

        // ------------------------------------------------------------ SVA-006
        // REQ-047, REQ-057, REQ-084, REQ-089, REQ-100, REQ-101, REQ-474, REQ-480
        // NL: at an edge k with code 4, en and core_rst_n High, no fall of core_rst_n before k + 1
        // and lp_state not LP-11, the code at k + 1 is 5 if and only if n(k) = k - f + 1 >= M =
        // max(cfg_clk_settle_cyc, 1) and clk_active is sampled High at k, and 4 otherwise; each visit
        // counts from its own f (D1, D2).
        if (p_st == 4'd4 && p_en === 1'b1 && p_lp !== 2'b11)
          if (fail_now(5, c_st === ((p_n >= p_m && p_ca === 1'b1) ? 4'd5 : 4'd4)))
            $error("SVA-006 failed at %0t (edge %0d): code %0d after CL_HS_TERM with n %0d M %0d clk_active %b",
                   $realtime, e, c_st, p_n, p_m, p_ca);

        // ------------------------------------------------------------ SVA-007 (a)
        // REQ-063, REQ-097, REQ-471
        // NL: when en is sampled Low at edge j with core_rst_n High, the code sampled at j is the
        // one SVA-005 gives from edge j - 1 (synchronous hold, D5: never CL_INIT at once).
        if (c_en === 1'b0 && c_rst === 1'b1)
          if (fail_now(6, c_st === 4'(exp_c)))
            $error("SVA-007 failed at %0t (edge %0d): en sampled Low, code %0d, expected %0d (no hold yet)",
                   $realtime, e, c_st, exp_c);
      end

      // -------------------------------------------------------------- SVA-007 (b), (c)
      // REQ-063, REQ-097, REQ-471
      // NL: at every edge m > j with en sampled Low at m - 1 (and core_rst_n High in (m - 1, m]),
      // sts_state is 0 and the seven outputs have their inactive values; sts_abort_tgl equals its
      // value at the edge before, except the one change owed to an abort arc at m - 2 not yet made at
      // m - 1 (D7: en neither causes nor cancels a change).
      if (p_en === 1'b0) begin
        if (fail_now(6, (c_st === 4'd0) && (c_out === INACT)))
          $error("SVA-007 failed at %0t (edge %0d): en Low at the edge before, code %0d outputs %b",
                 $realtime, e, c_st, c_out);
        in_win = 1'b0;
        foreach (aq[i]) if (aq[i].j == e - 2 && p_tg === pp_tg) in_win = 1'b1;
        if (fail_now(6, (c_tg === p_tg) || in_win))
          $error("SVA-007 failed at %0t (edge %0d): sts_abort_tgl changed %b -> %b while en is Low",
                 $realtime, e, p_tg, c_tg);
      end

      // -------------------------------------------------------------- SVA-011 (b), (c)
      // REQ-089, REQ-090, REQ-101, REQ-102, REQ-103, REQ-474, REQ-479
      // NL: rxclkactivehs is 0 at k and 1 at k + 1 only if code 4 and clk_active High are sampled at
      // k; with code 5 and clk_active Low sampled at k (en High, lp_state not LP-11), rxclkactivehs and
      // byteclk_en are 0 and sts_state is 6 at k + 1 (HAS 4.3: one core_clk cycle).
      if (p_out[5] === 1'b0 && c_out[5] === 1'b1)
        if (fail_now(10, (p_st === 4'd4) && (p_ca === 1'b1)))
          $error("SVA-011 failed at %0t (edge %0d): rxclkactivehs rose after code %0d clk_active %b",
                 $realtime, e, p_st, p_ca);
      if (p_st === 4'd5 && p_ca === 1'b0 && p_en === 1'b1 && !$isunknown(p_lp) && p_lp != 2'b11)
        if (fail_now(10, (c_out[5] === 1'b0) && (c_out[0] === 1'b0) && (c_st === 4'd6)))
          $error("SVA-011 failed at %0t (edge %0d): clock lost in CL_HS_CLK, code %0d rx %b byteclk %b",
                 $realtime, e, c_st, c_out[5], c_out[0]);
    end

    // ---------------------------------------------------------------- SVA-008, SVA-009
    // REQ-061, REQ-087, REQ-092, REQ-446, REQ-477
    // NL (SVA-008): an abort arc is an edge j with core_rst_n and en sampled High, sts_state 2 and
    // lp_state LP-10 (D6: the HS request only); its window is the edges j + 1 and j + 2. (a) With
    // core_rst_n High through j + 2, sts_abort_tgl changes at exactly one edge of the window, counted
    // over the two edges (never ##[0:1] $changed), whatever en does. (b) After the release of
    // core_rst_n it changes at no edge outside a window; a change at k + 1 with core_rst_n Low in
    // (k, k + 1] belongs to SVA-001. (c) A fall of core_rst_n ends every window.
    // NL (SVA-009): two changes made while core_rst_n is High lie in the windows of two different arcs
    // j1 < j2, are at least 3 rising edges apart, and code 1 is sampled at an edge e with j1 + 1 < e
    // < j2.
    if (riv) aq.delete();
    in_win = 1'b0;
    r      = '{j: -1, cnt: 0, stop_e: -100};
    if (have_p && !riv)
      foreach (aq[i])
        if (e == aq[i].j + 1 || e == aq[i].j + 2) begin
          in_win = 1'b1;
          r      = aq[i];
          if (c_tg !== p_tg) aq[i].cnt++;
        end
    if (have_p && !riv && released && c_tg !== p_tg) begin
      if (fail_now(7, in_win))
        $error("SVA-008 failed at %0t (edge %0d): sts_abort_tgl changed %b -> %b outside a window",
               $realtime, e, p_tg, c_tg);
      if (chg_e >= 0)
        if (fail_now(8, (e - chg_e >= 3) && (chg_j >= 0) && in_win && (r.j > chg_j) &&
                        (r.stop_e > chg_j + 1)))
          $error({"SVA-009 failed at %0t (edge %0d): toggle changes at edges %0d and %0d (arcs %0d",
                  " and %0d, last CL_STOP before the second at %0d)"}, $realtime, e, chg_e, e, chg_j,
                 r.j, r.stop_e);
      chg_e = e;
      chg_j = in_win ? r.j : -1;
    end
    // (a) at the second edge of a window
    wi = -1;
    foreach (aq[i]) if (e == aq[i].j + 2) wi = i;
    if (wi >= 0) begin
      if (fail_now(7, aq[wi].cnt == 1))
        $error("SVA-008 failed at %0t (edge %0d): %0d changes of sts_abort_tgl in the window of the arc at %0d",
               $realtime, e, aq[wi].cnt, aq[wi].j);
      aq.delete(wi);
    end
    // new arc at this edge
    if (c_rst === 1'b1 && c_en === 1'b1 && c_st === 4'd2 && c_lp === 2'b10)
      aq.push_back('{j: e, cnt: 0, stop_e: last_stop});
    if (c_st === 4'd1) last_stop = e;

    // ---------------------------------------------------------------- SVA-012
    // REQ-057, REQ-480
    // NL: environment (faults of the bench): after the release of core_rst_n, en, init_done, lp_state,
    // clk_active and cfg_clk_settle_cyc are known at every rising edge; cfg_clk_settle_cyc changes only
    // while en or core_rst_n is Low (a new value is first sampled with en Low or in reset). No rule ties
    // init_done to en (D4: the oracle is total).
    if (released && c_rst === 1'b1)
      if (fail_now(11, !$isunknown({c_en, c_id, c_lp, c_ca, c_cfg})))
        $error("SVA-012 ENVIRONMENT fault at %0t (edge %0d): an input is X or Z", $realtime, e);
    if (have_p && c_cfg !== p_cfg)
      if (fail_now(11, (c_en === 1'b0) || riv))
        $error("SVA-012 ENVIRONMENT fault at %0t (edge %0d): cfg_clk_settle_cyc %0d -> %0d with en High",
               $realtime, e, p_cfg, c_cfg);

    // ---------------------------------------------------------------- state for the next edge
    if (c_st === 4'd4) begin
      if (p_st !== 4'd4 || riv || !have_p) f_edge = e;
      n_now = e - f_edge + 1;
    end else n_now = 0;
    m_now  = (c_cfg == 8'd0) ? 1 : int'(c_cfg);
    pp_tg  = p_tg;
    p_rst  = c_rst;
    p_en   = c_en;
    p_id   = c_id;
    p_lp   = c_lp;
    p_ca   = c_ca;
    p_cfg  = c_cfg;
    p_st   = c_st;
    p_tg   = c_tg;
    p_out  = c_out;
    p_n    = n_now;
    p_m    = m_now;
    have_p = 1'b1;
  end

  // ------------------------------------------------------------------ report
  function automatic int unsigned fail_total();       // faults of the design: SVA-001 to SVA-011
    fail_total = 0;
    for (int k = 0; k < NP - 1; k++) fail_total += fails[k];
  endfunction

  function automatic int unsigned env_fail_total();   // faults of the environment: SVA-012
    return fails[NP-1];
  endfunction

  task automatic report();
    string tail;
    for (int k = 0; k < NP; k++) begin
      tail = "";
      if (hits[k] == 0) tail = "  (not exercised in this test)";
      $display("SVA  %-8s %-64s %s hits %0d fails %0d%s", id[k], text[k], req[k], hits[k],
               fails[k], tail);
    end
  endtask
endmodule
