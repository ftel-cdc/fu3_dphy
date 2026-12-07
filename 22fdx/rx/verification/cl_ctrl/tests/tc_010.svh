// TC-010 REQ-047, REQ-084, REQ-086, REQ-087, REQ-088, REQ-089, REQ-091, REQ-092, REQ-093, REQ-094,
// REQ-095, REQ-549, REQ-096, REQ-097, REQ-098, REQ-442, REQ-445, REQ-469, REQ-476
// LP-11 from every state, LP-11 together with another exit (user decision D3: LP-11 first in every
// state but CL_INIT). At cfg_clk_settle_cyc 33 and 1: for each state of codes 1 to 10, reached by its
// regular sequence, lp_state LP-11 for 1 to 10 cycles: CL_STOP at the next edge with stopstate 1 and
// every other output inactive. CL_HS_PRPR: LP-11 at the edge that samples CL_HS_PRPR (LP-00 sampled at
// one edge only). CL_HS_TERM with clk_active High from the entry: LP-11 sampled at the decision edges
// f + M - 2, f + M - 1 and f + M (those >= f): code 1 at the next edge, no code 5 for f + M - 2 and
// f + M - 1, and at f + M code 5 is shown and LP-11 ends CL_HS_CLK. CL_HS_CLK: LP-11 at the same edge
// as clk_active Low, and with clk_active High. CL_INIT: LP-11 for 2 x 64 cycles with init_done Low: no
// exit. Expected values: the reference model of the bench and the checker.

task automatic tc_010();
  int vals [2] = '{33, 1};
  int m;
  b6_set(1'b1);
  lane_up();
  foreach (vals[vi]) begin
    to_stop();
    en_low(3, vals[vi]);
    lane_up();
    m = m_cur();
    // LP-11 for 1 to 10 cycles in each state of codes 1 to 10
    for (int c = CL_STOP; c <= CL_WAIT; c++) begin
      to_stop();
      if (c == CL_WAIT) begin hold_lp(LP01, 3); hold_lp(LP10, 1); end   // aborted HS request
      else reach(c, 3);
      if (c == CL_HS_TERM || c == CL_HS_CLK || c == CL_ULPS || c == CL_WAIT)
        tick($urandom_range(3, 0));
      if (c == CL_ULPS_EXIT) hold_lp(LP10, $urandom_range(3, 0));
      drv_ca($urandom_range(1, 0));
      hold_lp(LP11, $urandom_range(10, 1));
      expect_st(CL_STOP, "TC-010 LP-11");
      to_stop();
    end
    // CL_HS_TERM, clk_active High from the entry: LP-11 at f + M - 2, f + M - 1, f + M
    for (int off = m - 2; off <= m; off++) begin
      if (off < 0) continue;
      to_stop();
      drv_ca(1'b1);
      hold_lp(LP01, 3);
      hold_lp(LP00, 2);              // the next edge is f
      if (off > 0) tick(off);
      drv_lp(LP11);                  // sampled at f + off
      tick(1);
      expect_st(CL_STOP, "TC-010 LP-11 at a decision edge");   // code 5 at f + M only when off = M
      drv_ca(1'b0);
      to_stop();
    end
    // CL_HS_CLK: LP-11 with clk_active Low at the same edge, and with clk_active High
    for (int i = 0; i < 2; i++) begin
      to_stop();
      reach(CL_HS_CLK, 3);
      tick($urandom_range(5, 0));
      if (i == 0) drv_ca(1'b0);
      drv_lp(LP11);
      tick(1);
      expect_st(CL_STOP, "TC-010 LP-11 in CL_HS_CLK");
      to_stop();
    end
  end
  // CL_INIT: LP-11 for 2 x 64 cycles with init_done Low
  b6_set(1'b0);
  set_en(1'b0);
  drv_id(1'b0);
  tick(2);
  set_en(1'b1);
  drv_lp(LP11);
  tick(2 * TINIT_MAX);
  expect_st(CL_INIT, "TC-010 LP-11 in CL_INIT with init_done Low");
  drv_id(1'b1);
  tick(1);
  expect_st(CL_STOP, "TC-010 init_done");
  to_stop();
endtask
