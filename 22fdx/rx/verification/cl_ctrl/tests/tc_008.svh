// TC-008 REQ-047, REQ-084, REQ-086, REQ-092, REQ-093, REQ-094, REQ-549, REQ-097, REQ-098, REQ-442,
// REQ-444, REQ-445, REQ-469, REQ-475, REQ-476
// Clock-lane ULPS entry and exit. LP-11, LP-10 (CL_ULPS_RQST) for 3 to 20 cycles, LP-00: CL_ULPS with
// ulpsclknot 0 and ulpsactivenot 0, held 10 to 20000 cycles (20000 and more than 1000 once each) while
// lp_state also shows LP-01 for 3 to 50 cycles and clk_active toggles (no exit, user decision D9);
// LP-10 (Mark-1): CL_ULPS_EXIT, ulpsactivenot 1, ulpsclknot 0, held 3 to 2000 cycles while lp_state also
// shows LP-00 and LP-01 for 3 to 50 cycles (no exit, D9); LP-11: CL_STOP, ulpsclknot 1, stopstate 1.
// Also CL_ULPS left on LP-11 directly (CL_STOP, ulpsclknot and ulpsactivenot 1 at the same edge) and
// CL_ULPS_RQST left on LP-11. cfg_clk_settle_cyc 33. Expected values: the reference model of the bench
// and the checker.

// n cycles of a state, the line state v with spans of the other values (3 to 50 cycles) mixed in.
task automatic tc008_hold(input logic [1:0] v, input logic [1:0] o1, input logic [1:0] o2, input int n,
                          input bit ca_toggle);
  int left, r;
  left = n;
  while (left > 0) begin
    r = (left < 3) ? left : $urandom_range((left < 50) ? left : 50, 3);
    case ($urandom_range(3, 0))
      0:       drv_lp(o1);
      1:       drv_lp(o2);
      default: drv_lp(v);
    endcase
    if (left - r < 3) drv_lp(v);
    if (ca_toggle) drv_ca($urandom_range(1, 0));
    tick(r);
    left -= r;
  end
  drv_lp(v);
  drv_ca(1'b0);
endtask

task automatic tc_008();
  int nu, nx;
  b6_set(1'b1);
  lane_up();
  for (int i = 0; i < 10; i++) begin
    nu = (i == 0) ? 20000 : (i == 1) ? 1500 : $urandom_range(3000, 10);
    nx = (i == 0) ? 2000 : $urandom_range(2000, 3);
    hold_lp(LP11, 3);
    hold_lp(LP10, $urandom_range(20, 3));
    hold_lp(LP00, 3);
    expect_st(CL_ULPS, "TC-008 CL_ULPS");
    tc008_hold(LP00, LP01, LP01, nu, 1'b1);
    hold_lp(LP10, 3);
    expect_st(CL_ULPS_EXIT, "TC-008 CL_ULPS_EXIT");
    tc008_hold(LP10, LP00, LP01, nx, 1'b0);
    hold_lp(LP11, 3);
    expect_st(CL_STOP, "TC-008 LP-11 from CL_ULPS_EXIT");
  end
  // CL_ULPS left on LP-11 directly
  for (int i = 0; i < 3; i++) begin
    hold_lp(LP10, $urandom_range(20, 3));
    hold_lp(LP00, $urandom_range(50, 3));
    hold_lp(LP11, 3);
    expect_st(CL_STOP, "TC-008 LP-11 from CL_ULPS");
  end
  // CL_ULPS_RQST left on LP-11
  for (int i = 0; i < 3; i++) begin
    hold_lp(LP10, $urandom_range(20, 3));
    hold_lp(LP11, 3);
    expect_st(CL_STOP, "TC-008 LP-11 from CL_ULPS_RQST");
  end
endtask
