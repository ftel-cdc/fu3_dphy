// TC-005 REQ-047, REQ-057, REQ-084, REQ-088, REQ-089, REQ-549, REQ-097, REQ-098, REQ-100, REQ-101,
// REQ-102, REQ-442, REQ-445, REQ-469, REQ-474, REQ-476, REQ-478, REQ-480
// Settle counter at the four run-time values 33, 1, 255, 0 of cfg_clk_settle_cyc (each written while en
// is Low). M = max(N, 1), f the first edge of a visit with code 4 sampled, a the offset of the first
// edge f + a from which clk_active is sampled High and stays High until code 5 is shown
// (reference_model.settle_notation): (a) High from before the entry; (b) a = M - 2, M - 1, M, M + 1
// (those >= 0); (c) a = M + 2 to M + 300 at random (past 256 for 255); (d) never: Low for 2 x N + 600
// cycles, then LP-11 or en Low; (e) a pulse High for 1 to 4 cycles that ends before n(k) = M (for M = 1
// in CL_HS_RQST and CL_HS_PRPR, before f), Low at n(k) = M, High again later and staying High; (f) High
// from the entry, Low for 1 to 3 edges around n(k) = M; (g) two entries back to back, and an entry after
// a CL_HS_TERM cut by LP-11 at n(k) = M / 2; (h) at 33, clk_active first High 5 to 25 edges after the
// first edge that samples LP-00. Checked by SVA-006, SVA-011 and the reference model: code 5 at k + 1 if
// and only if n(k) >= M and clk_active is sampled High at k, so first at f + max(M, a + 1) while the
// clock stays High (D1, D2). The length of each visit is written to the log ("VISIT" lines).

// From CL_STOP: the HS request, the FSM in CL_HS_TERM during the next cycle, which is edge f.
task automatic tc005_enter(input bit ca_before);
  drv_ca(ca_before);
  hold_lp(LP01, 3);
  hold_lp(LP00, 2);
  if (n_up() != 1) sb_error("bench: TC-005 entry of CL_HS_TERM");
endtask

// After code 5: some cycles of CL_HS_CLK, the clock lost, LP-11.
task automatic tc005_leave();
  wait_st(CL_HS_CLK, 700);
  tick($urandom_range(10, 1));
  drv_ca(1'b0);
  tick(2);
  to_stop();
endtask

// clk_active first sampled High at f + a and staying High.
task automatic tc005_a(input int a);
  tc005_enter(1'b0);
  if (a > 0) tick(a);
  drv_ca(1'b1);
  tc005_leave();
endtask

task automatic tc_005();
  int vals [4] = '{33, 1, 255, 0};
  int n, m, p0, pl, s0, ln;
  log_visits = 1'b1;
  b6_set(1'b1);
  foreach (vals[vi]) begin
    n = vals[vi];
    m = (n == 0) ? 1 : n;
    to_stop();
    en_low(3, n);
    lane_up();
    $display("TC-005: cfg_clk_settle_cyc %0d, M %0d", n, m);
    // (a) High from before the entry
    tc005_enter(1'b1);
    tc005_leave();
    // (b) a = M - 2 to M + 1
    for (int a = m - 2; a <= m + 1; a++) if (a >= 0) tc005_a(a);
    // (c) a = M + 2 to M + 300 at random (past 256 for 255)
    for (int i = 0; i < 3; i++) tc005_a($urandom_range(m + 300, m + 2));
    // (d) never active: Low for 2 x N + 600 cycles, then LP-11 or en Low
    for (int i = 0; i < 2; i++) begin
      tc005_enter(1'b0);
      tick(2 * n + 600);
      if (i == 0) to_stop();
      else begin
        en_low($urandom_range(5, 1), -1);
        lane_up();
      end
    end
    // (e) a pulse that ends before n(k) = M, Low at n(k) = M, High again later and staying High
    for (int i = 0; i < 2; i++) begin
      pl = $urandom_range(4, 1);
      if (m == 1) begin
        drv_ca(1'b0);
        hold_lp(LP01, 3);
        drv_ca(1'b1);              // High at the last edges of CL_HS_RQST and in CL_HS_PRPR
        hold_lp(LP01, (pl > 1) ? pl - 1 : 1);
        hold_lp(LP00, 1);
        drv_ca(1'b0);              // Low at f, where n(k) = M = 1
        tick(1);
      end else begin
        tc005_enter(1'b0);
        p0 = $urandom_range((m - pl > 1) ? m - pl : 1, 1);   // pulse at n(k) = p0 .. p0 + pl - 1 < M
        if (p0 + pl - 1 >= m) pl = m - p0;
        if (p0 > 1) tick(p0 - 1);
        drv_ca(1'b1);
        tick(pl);
        drv_ca(1'b0);
        while (st() == CL_HS_TERM && n_up() <= m) tick(1);   // Low at n(k) = M
      end
      tick($urandom_range(10, 0));
      drv_ca(1'b1);
      tc005_leave();
    end
    // (f) High from the entry, Low for 1 to 3 edges around n(k) = M
    for (int i = 0; i < 4; i++) begin
      ln = $urandom_range(3, 1);
      s0 = m - 1 + $urandom_range(2, 0) - 1;   // first Low edge at n(k) = M - 2, M - 1 or M
      if (s0 < 1) s0 = 1;
      tc005_enter(1'b1);
      while (st() == CL_HS_TERM && n_up() < s0) tick(1);
      if (st() == CL_HS_TERM) begin
        drv_ca(1'b0);
        tick(ln);
        drv_ca(1'b1);
      end
      tc005_leave();
    end
    // (g) two entries back to back
    tc005_enter(1'b1);
    wait_st(CL_HS_CLK, 700);
    tick(2);
    drv_ca(1'b0);
    tick(1);
    hold_lp(LP11, 1);
    drv_ca(1'b1);
    hold_lp(LP01, 1);
    hold_lp(LP00, 2);
    tc005_leave();
    // (g) an entry after a CL_HS_TERM cut by LP-11 at n(k) = M / 2
    if (m / 2 >= 1) begin
      tc005_enter(1'b0);
      while (st() == CL_HS_TERM && n_up() < m / 2) tick(1);
      hold_lp(LP11, 3);
      tc005_enter(1'b1);
      tc005_leave();
    end
    // (h) stress at 33: clk_active first High 5 to 25 edges after the first edge that samples LP-00
    if (n == 33)
      for (int i = 0; i < 4; i++) begin
        drv_ca(1'b0);
        hold_lp(LP01, 3);
        drv_lp(LP00);
        tick($urandom_range(25, 5));
        drv_ca(1'b1);
        tc005_leave();
      end
  end
  log_visits = 1'b0;
endtask
