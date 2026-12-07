// TC-002 REQ-047, REQ-063, REQ-084, REQ-085, REQ-086, REQ-549, REQ-550, REQ-097, REQ-098, REQ-099,
// REQ-442, REQ-445, REQ-469, REQ-471, REQ-472, REQ-476
// Initialization: CL_INIT and init_done, en and init_done together (user decisions D1, D4: init_done is
// a level, en sampled Low always wins). (1) en High, init_done held Low for 1 to 200 cycles while
// lp_state takes all four values for random spans (LP-11 included, once longer than the bench tinit)
// and clk_active toggles: CL_INIT throughout; then the model of Block No. 6 raises init_done after
// LP-11: CL_STOP at the next edge. (2) The bench drives init_done: (i) High while en is Low for 1 to 50
// cycles, Low again before en rises; (ii) High across the rise of en; (iii) rising at the edge where
// en rises; (iv) falling at the edge where en rises; (v) en Low for 1 and 2 cycles from CL_STOP,
// CL_HS_CLK, CL_ULPS and CL_WAIT with init_done held High; (vi) the same with the model of Block No. 6,
// init_done falling 0, 1 and 2 edges after en and raised again after the bench tinit of LP-11.
// (3) init_done rising with lp_state LP-01, LP-10 and LP-00 at that edge: CL_STOP, then the exit of
// CL_STOP for that line state. (4) init_done falling and rising again in CL_STOP, CL_HS_CLK, CL_ULPS
// and CL_WAIT: no effect. (5) A one-cycle init_done pulse in CL_INIT: CL_STOP. cfg_clk_settle_cyc 33.
// Expected values: the reference model of the bench (D4 level oracle) and the checker.

// CL_INIT with en High and init_done Low (driven), from any state.
task automatic tc002_init_wait(input logic [1:0] lp);
  set_en(1'b0);
  drv_id(1'b0);
  tick(1);
  drv_lp(lp);
  set_en(1'b1);
  tick(2);
  expect_st(CL_INIT, "TC-002 CL_INIT with en High");
endtask

// (1): n cycles with en High and init_done Low, random line states; long: an LP-11 span past tinit.
task automatic tc002_ignore(input int n, input bit long_lp11);
  int left, span;
  b6_set(1'b0);
  tc002_init_wait(LP01);
  left = n;
  if (long_lp11) begin
    for (int v = 0; v < 4; v++) begin   // every line state once, then LP-11 past the bench tinit
      drv_lp(2'(v));
      drv_ca(!ca_int);
      tick(2);
      left -= 2;
    end
    drv_lp(LP11);
    span = $urandom_range(100, TINIT_MAX + 6);
    tick(span);
    left -= span;
  end
  while (left > 0) begin
    span = $urandom_range(left < 5 ? left : 5, 1);
    drv_lp(2'($urandom_range(3, 0)));
    drv_ca($urandom_range(1, 0));
    tick(span);
    left -= span;
  end
  expect_st(CL_INIT, "TC-002 (1) init_done Low");
  // init_done from the model of Block No. 6 after LP-11
  b6_set(1'b1);
  drv_ca(1'b0);
  drv_lp(LP11);
  wait_st(CL_STOP, 4 * TINIT_MAX);
  tick(3);
endtask

task automatic tc_002();
  int s4 [4] = '{CL_STOP, CL_HS_CLK, CL_ULPS, CL_WAIT};
  // (1)
  tc002_ignore(200, 1'b1);
  tc002_ignore($urandom_range(20, 1), 1'b0);
  tc002_ignore($urandom_range(200, 1), 1'b0);
  tc002_ignore($urandom_range(200, 80), 1'b1);
  // (2) the bench drives init_done
  b6_set(1'b0);
  lane_up();
  // (i) High while en is Low, Low again before en rises
  for (int i = 0; i < 4; i++) begin
    set_en(1'b0);
    drv_id(1'b0);
    tick(2);
    drv_id(1'b1);
    tick((i == 0) ? 1 : (i == 1) ? 50 : $urandom_range(50, 1));
    drv_id(1'b0);
    tick($urandom_range(3, 1));
    set_en(1'b1);
    tick($urandom_range(10, 3));
    expect_st(CL_INIT, "TC-002 (2)(i)");
    drv_id(1'b1);
    tick(1);
    expect_st(CL_STOP, "TC-002 (2)(i) init_done");
    tick(3);
  end
  // (ii) High across the rise of en (stale rise)
  for (int i = 0; i < 3; i++) begin
    set_en(1'b0);
    tick($urandom_range(5, 1));
    set_en(1'b1);
    expect_st(CL_INIT, "TC-002 (2)(ii) cycle before the first edge with en High");
    tick(1);
    expect_st(CL_STOP, "TC-002 (2)(ii) stale rise");
    tick(3);
  end
  // (iii) init_done rising at the edge where en rises
  for (int i = 0; i < 3; i++) begin
    set_en(1'b0);
    drv_id(1'b0);
    tick($urandom_range(5, 2));
    set_en(1'b1);
    drv_id(1'b1);
    tick(2);
    expect_st(CL_STOP, "TC-002 (2)(iii)");
    tick(3);
  end
  // (iv) init_done falling at the edge where en rises
  for (int i = 0; i < 3; i++) begin
    set_en(1'b0);
    tick($urandom_range(5, 1));
    set_en(1'b1);
    drv_id(1'b0);
    tick($urandom_range(20, 3));
    expect_st(CL_INIT, "TC-002 (2)(iv)");
    drv_id(1'b1);
    tick(1);
    expect_st(CL_STOP, "TC-002 (2)(iv) init_done");
    tick(3);
  end
  // (v) en Low for 1 and 2 cycles from four states, init_done held High
  foreach (s4[i])
    for (int d = 1; d <= 2; d++) begin
      to_stop();
      if (s4[i] == CL_WAIT) begin hold_lp(LP10, 3); hold_lp(LP01, 3); end
      else reach(s4[i], 3);
      tick(2);
      set_en(1'b0);
      tick(d);
      set_en(1'b1);
      expect_st(CL_INIT, "TC-002 (2)(v) cycle before the first edge with en High");
      tick(1);
      expect_st(CL_STOP, "TC-002 (2)(v) init_done held High");
      to_stop();
    end
  // (vi) the same with the model of Block No. 6: lag 0, 1 and 2 edges
  b6_set(1'b1);
  for (int lag = 0; lag <= 2; lag++)
    foreach (s4[i])
      for (int d = 1; d <= 2; d++) begin
        b6_lag = lag;
        to_stop();
        if (s4[i] == CL_WAIT) begin hold_lp(LP10, 3); hold_lp(LP01, 3); end
        else reach(s4[i], 3);
        tick(2);
        set_en(1'b0);
        tick(d);
        set_en(1'b1);
        drv_lp(LP11);
        drv_ca(1'b0);
        wait_st(CL_STOP, 4 * TINIT_MAX);
        tick(3);
      end
  b6_lag = 0;
  // (3) init_done rising with LP-01, LP-10 and LP-00 at that edge
  b6_set(1'b0);
  for (int v = 0; v < 3; v++) begin
    tc002_init_wait(LP11);
    drv_lp(2'(v == 0 ? LP01 : v == 1 ? LP10 : LP00));
    drv_id(1'b1);
    tick(1);
    expect_st(CL_STOP, "TC-002 (3) init_done");
    tick(1);
    expect_st(v == 0 ? CL_HS_RQST : v == 1 ? CL_ULPS_RQST : CL_STOP, "TC-002 (3) exit of CL_STOP");
    tick(2);
    to_stop();
  end
  // (4) init_done falls and rises again in CL_STOP, CL_HS_CLK, CL_ULPS and CL_WAIT: no effect
  foreach (s4[i]) begin
    to_stop();
    if (s4[i] == CL_WAIT) begin hold_lp(LP10, 3); hold_lp(LP01, 3); end
    else reach(s4[i], 3);
    drv_id(1'b0);
    tick($urandom_range(5, 1));
    drv_id(1'b1);
    tick($urandom_range(5, 1));
    expect_st(s4[i], "TC-002 (4) init_done changed");
    to_stop();
  end
  // (5) a one-cycle init_done pulse in CL_INIT
  for (int i = 0; i < 3; i++) begin
    tc002_init_wait($urandom_range(1, 0) ? LP11 : LP00);
    drv_id(1'b1);
    tick(1);
    drv_id(1'b0);
    tick(1);
    expect_st(CL_STOP, "TC-002 (5) init_done pulse");
    drv_id(1'b1);
    to_stop();
  end
endtask
