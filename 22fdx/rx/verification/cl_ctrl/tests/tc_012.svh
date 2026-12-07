// TC-012 REQ-047, REQ-084, REQ-097, REQ-098, REQ-442, REQ-445, REQ-469, REQ-476
// Registered outputs: inputs changing inside a cycle. The sequences of TC-004, TC-006, TC-007 and
// TC-008 (shortened), and a CL_INIT segment, with glitches on lp_state, clk_active and init_done: at 75
// percent of the rising edges one of the three gets another value 1.0 ns after the edge, removed at
// 3.5 ns, or at 2.5 ns, removed at 4.0 ns (never within 0.5 ns of a rising edge), so that the value
// sampled at the next rising edge is unchanged; repeated until every kind of glitch has been applied in
// every state (or 30 rounds). No output changes between rising edges (SVA-010, event-based) and the FSM
// ignores what it does not sample (SVA-005, the reference model). en and core_rst_n are not glitched
// (en changing between edges is in TC-003). cfg_clk_settle_cyc 33.

task automatic tc_012();
  int round;
  b6_set(1'b1);
  lane_up();
  glitch_on = 1'b1;
  round     = 0;
  while (round < 30 && cov_n(53) < cp_nsub[53]) begin
    // CL_INIT with en High and init_done Low
    b6_lag = 0;
    set_en(1'b0);
    tick(1);
    drv_lp(LP01);
    set_en(1'b1);
    tick($urandom_range(20, 8));
    lane_up();
    // TC-004 and TC-006: HS bursts, a clock loss, CL_HS_END
    for (int i = 0; i < 3; i++) begin
      drv_ca(1'b0);
      hold_lp(LP01, $urandom_range(6, 3));
      drv_lp(LP00);
      tick($urandom_range(60, 36));
      drv_ca(1'b1);
      wait_st(CL_HS_CLK, 200);
      tick($urandom_range(20, 3));
      drv_ca(1'b0);
      tick($urandom_range(10, 3));
      hold_lp(LP11, 3);
    end
    // TC-007: aborted HS requests, CL_WAIT
    for (int i = 0; i < 3; i++) begin
      hold_lp(LP01, 3);
      hold_lp(LP10, $urandom_range(10, 3));
      hold_lp(LP00, $urandom_range(10, 3));
      hold_lp(LP11, 3);
    end
    // TC-008: ULPS entry and exit
    for (int i = 0; i < 2; i++) begin
      hold_lp(LP10, $urandom_range(6, 3));
      hold_lp(LP00, $urandom_range(20, 5));
      hold_lp(LP10, $urandom_range(10, 3));
      hold_lp(LP11, 3);
    end
    round++;
  end
  glitch_on = 1'b0;
  tick(4);
  $display("TC-012: %0d rounds, %0d of %0d (signal, state) glitch bins", round, cov_n(53), cp_nsub[53]);
  to_stop();
endtask
