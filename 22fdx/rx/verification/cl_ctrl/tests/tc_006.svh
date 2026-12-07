// TC-006 REQ-047, REQ-084, REQ-090, REQ-091, REQ-549, REQ-097, REQ-098, REQ-102, REQ-103, REQ-442,
// REQ-445, REQ-469, REQ-474, REQ-476, REQ-478, REQ-479
// Clock loss in CL_HS_CLK and CL_HS_END. CL_HS_CLK reached as in TC-004, clk_active Low after 1, 2, 3
// and 4 to 5000 cycles (random): at the next edge CL_HS_END, rxclkactivehs, byteclk_en and hs_en 0,
// term_en 1 (HAS 4.3: one core_clk cycle). In CL_HS_CLK lp_state LP-00, LP-01 and LP-10 for 3 to 100
// cycles each with clk_active High: CL_HS_CLK kept (user decision D9). In CL_HS_END clk_active High
// again for 1 to 100 cycles and lp_state LP-00, LP-01, LP-10 for 3 to 100 cycles each: CL_HS_END kept,
// outputs unchanged (D9); then LP-11: CL_STOP, term_en 0, stopstate 1. clk_active Low for a single
// sampled edge in CL_HS_CLK: CL_HS_END (the block has no filter of its own; the activity window of
// 8 core_clk cycles is in Block No. 1, HAS 4.3, D9). cfg_clk_settle_cyc 33. Expected values: the
// reference model of the bench and the checker.

// CL_HS_CLK for len edges (line states varied when there is room), clk_active Low for 1 edge
// (single) or until LP-11, the D9 cases of CL_HS_END, LP-11.
task automatic tc006_loss(input int len, input bit single);
  int left, r;
  drv_ca(1'b0);
  hold_lp(LP01, $urandom_range(20, 3));
  drv_lp(LP00);
  tick($urandom_range(120, 55));
  drv_ca(1'b1);
  wait_st(CL_HS_CLK, 400);
  left = len - 1;                  // the first edge of CL_HS_CLK is sampled after this falling edge
  if (len > 330) begin
    for (int v = 0; v < 3; v++) begin
      r = $urandom_range(100, 3);
      hold_lp((v == 0) ? LP00 : (v == 1) ? LP01 : LP10, r);
      left -= r;
    end
    drv_lp(LP00);
  end
  if (left > 0) tick(left);
  drv_ca(1'b0);                    // sampled Low at the len-th edge of CL_HS_CLK
  tick(1);
  if (single) drv_ca(1'b1);        // a single sampled Low edge
  tick(1);
  expect_st(CL_HS_END, "TC-006 clock lost");
  // D9 in CL_HS_END: clk_active High again, LP-00, LP-01, LP-10
  drv_ca(1'b1);
  tick($urandom_range(100, 1));
  drv_ca($urandom_range(1, 0));
  for (int v = 0; v < 3; v++) hold_lp((v == 0) ? LP00 : (v == 1) ? LP01 : LP10, $urandom_range(100, 3));
  expect_st(CL_HS_END, "TC-006 CL_HS_END kept");
  drv_ca(1'b0);
  hold_lp(LP11, 3);
  expect_st(CL_STOP, "TC-006 LP-11 from CL_HS_END");
endtask

task automatic tc_006();
  b6_set(1'b1);
  lane_up();
  tc006_loss(1, 1'b0);
  tc006_loss(2, 1'b0);
  tc006_loss(3, 1'b0);
  for (int i = 0; i < 6; i++) tc006_loss($urandom_range(5000, 4), 1'b0);
  tc006_loss(4, 1'b0);
  for (int i = 0; i < 4; i++) tc006_loss($urandom_range(400, 5), 1'b1);
endtask
