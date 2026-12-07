// TC-009 REQ-047, REQ-061, REQ-084, REQ-092, REQ-095, REQ-549, REQ-097, REQ-098, REQ-551, REQ-552,
// REQ-442, REQ-445, REQ-446, REQ-469, REQ-476, REQ-477
// Aborted ULPS entry (user decision D6: no change of sts_abort_tgl). LP-11, LP-10 (CL_ULPS_RQST), LP-01:
// CL_WAIT with every output inactive and sts_abort_tgl unchanged, with the toggle at 0 and at 1 (an
// aborted HS request between); LP-10, LP-00 and LP-01 in CL_WAIT for 1 to 200 cycles each: no exit;
// LP-11 right after LP-01 (CL_WAIT for one cycle) and later: CL_STOP. 40 times with each line state
// held 3 cycles and 40 times changed at every edge, mixed at random with the aborted HS requests of
// TC-007, so that only those change the toggle. cfg_clk_settle_cyc 33. Expected values: the reference
// model of the bench (abort_toggle) and the checker (SVA-008 (b)).

task automatic tc_009();
  int h;
  b6_set(1'b1);
  lane_up();
  for (int i = 0; i < 80; i++) begin
    h = (i < 40) ? 3 : 1;
    // an aborted HS request in about one case out of three (the toggle at 0 and at 1)
    if ($urandom_range(2, 0) == 0) begin
      hold_lp(LP01, h);
      hold_lp(LP10, h);
      hold_lp(LP11, h);
    end
    // the aborted ULPS entry
    hold_lp(LP10, h);
    hold_lp(LP01, (i % 4 == 1 && h == 3) ? 1 : h);   // LP-11 right after LP-01 in some held cases
    if (i % 8 == 2) begin
      hold_lp(LP10, $urandom_range(200, 1));
      hold_lp(LP00, $urandom_range(200, 1));
      hold_lp(LP01, $urandom_range(200, 1));
      expect_st(CL_WAIT, "TC-009 CL_WAIT kept");
    end
    hold_lp(LP11, h);
  end
  hold_lp(LP11, 3);
  expect_st(CL_STOP, "TC-009 end");
endtask
