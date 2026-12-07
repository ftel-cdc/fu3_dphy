// TC-004 REQ-047, REQ-084, REQ-086, REQ-087, REQ-088, REQ-089, REQ-090, REQ-091, REQ-549, REQ-097,
// REQ-098, REQ-101, REQ-102, REQ-442, REQ-444, REQ-445, REQ-469, REQ-473, REQ-475, REQ-476, REQ-478,
// REQ-479
// Regular HS clock entry and exit, 50 times: LP-11 (CL_STOP), LP-01 for 3 to 20 cycles (CL_HS_RQST),
// LP-00 (CL_HS_PRPR for one cycle, then CL_HS_TERM); clk_active first High 55 to 120 edges after the
// first edge that samples LP-00 (the late rise of the field at 33), High until 1 to 2000 cycles after
// CL_HS_CLK is entered (1, 2 and 3 in the first three), lp_state LP-00 throughout; clk_active Low
// (CL_HS_END); LP-11 1 to 30 cycles later (CL_STOP). Two continuous-clock runs hold CL_HS_CLK for 20000
// cycles. Checked by the reference model and the checker: the codes 1, 2, 3, 4, 5, 6, 1, code 5 at the
// edge after the first edge with clk_active sampled High (D1), the outputs of each state (SVA-003), the
// one-edge reactions of SVA-005 and SVA-011. cfg_clk_settle_cyc 33.

// One HS burst from CL_STOP: LP-01 for n01 cycles, clk_active first sampled High d edges after the
// first edge that samples LP-00, CL_HS_CLK for hold cycles, LP-11 r11 cycles after the clock loss.
task automatic tc004_burst(input int n01, input int d, input int hold, input int r11);
  drv_ca(1'b0);
  hold_lp(LP01, n01);
  drv_lp(LP00);        // first sampled at the next edge e00
  tick(d);
  drv_ca(1'b1);        // first sampled High at e00 + d
  wait_st(CL_HS_CLK, 400);
  if (hold > 1) tick(hold - 1);
  drv_ca(1'b0);        // CL_HS_CLK lasts hold edges
  tick(r11);
  drv_lp(LP11);
  wait_st(CL_STOP, 40);
  tick(3);
endtask

task automatic tc_004();
  b6_set(1'b1);
  lane_up();
  for (int i = 0; i < 50; i++)
    tc004_burst($urandom_range(20, 3), $urandom_range(120, 55),
                (i < 3) ? i + 1 : $urandom_range(2000, 1), $urandom_range(30, 1));
  // two continuous-clock runs
  tc004_burst($urandom_range(20, 3), $urandom_range(120, 55), 20000, $urandom_range(30, 1));
  tc004_burst(3, 55, 20001, 1);
endtask
