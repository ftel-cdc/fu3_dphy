// TC-007 REQ-047, REQ-061, REQ-084, REQ-087, REQ-095, REQ-549, REQ-097, REQ-098, REQ-551, REQ-552,
// REQ-442, REQ-445, REQ-446, REQ-469, REQ-476, REQ-477
// Aborted HS request and the abort toggle (user decisions D6, D7). LP-11, LP-01 (CL_HS_RQST) for 3 to
// 20 cycles, LP-10: CL_WAIT and exactly one change of sts_abort_tgl at the first or the second edge
// after the abort arc, no other output change; in CL_WAIT lp_state LP-10, LP-00 and LP-01 for 1 to 200
// cycles each (200 each once): no exit; LP-11: CL_STOP. 40 times with each line state held 3 cycles and
// 40 times with lp_state changed at every edge (LP-11, LP-01, LP-10 repeated: abort arcs three edges
// apart, CL_WAIT for one cycle). CL_HS_RQST also left on LP-11 and on LP-00: no change of the toggle
// (D6). Checked by the reference model (abort_toggle) and the checker: one change per abort arc, in both
// directions, two changes at least three edges apart with CL_STOP between their arcs (SVA-008,
// SVA-009). cfg_clk_settle_cyc 33.

task automatic tc_007();
  b6_set(1'b1);
  lane_up();
  // regular aborts with long CL_WAIT visits
  for (int i = 0; i < 10; i++) begin
    hold_lp(LP11, 3);
    hold_lp(LP01, $urandom_range(20, 3));
    hold_lp(LP10, (i == 0) ? 200 : $urandom_range(200, 1));
    hold_lp(LP00, (i == 0) ? 200 : $urandom_range(200, 1));
    hold_lp(LP01, (i == 0) ? 200 : $urandom_range(200, 1));
    expect_st(CL_WAIT, "TC-007 CL_WAIT kept");
    hold_lp(LP11, 3);
    expect_st(CL_STOP, "TC-007 LP-11 from CL_WAIT");
  end
  // 40 times with each line state held 3 cycles
  for (int i = 0; i < 40; i++) begin
    hold_lp(LP11, 3);
    hold_lp(LP01, 3);
    hold_lp(LP10, 3);
  end
  hold_lp(LP11, 3);
  // 40 times with lp_state changed at every edge: abort arcs three edges apart
  for (int i = 0; i < 40; i++) begin
    hold_lp(LP11, 1);
    hold_lp(LP01, 1);
    hold_lp(LP10, 1);
  end
  hold_lp(LP11, 3);
  // CL_HS_RQST left on LP-11 and on LP-00: no change of the toggle
  for (int i = 0; i < 5; i++) begin
    hold_lp(LP01, $urandom_range(20, 1));
    hold_lp(LP11, 3);
    hold_lp(LP01, $urandom_range(20, 1));
    hold_lp(LP00, $urandom_range(10, 2));
    hold_lp(LP11, 3);
  end
  expect_st(CL_STOP, "TC-007 end");
endtask
