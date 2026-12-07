// TC-001 REQ-047, REQ-084, REQ-085, REQ-097, REQ-098, REQ-442, REQ-445, REQ-446, REQ-469, REQ-470,
// REQ-475, REQ-476
// Reset values and asynchronous reset in every state. core_rst_n is Low from time 0 for 5 rising
// edges and released at a falling edge with en and init_done Low (p_main): code 0 and the reset values
// from time 0 on (SVA-001 at the fall of time 0 and at every edge), CL_INIT until the edge after the
// first edge where en and init_done are both sampled High. Then the FSM is driven into each of the 11
// states, once with sts_abort_tgl at 0 and once at 1, and core_rst_n falls 0.5 to 4.5 ns after a
// rising edge for 1 to 40 cycles while lp_state, clk_active, en and init_done are set to values that
// would move the FSM; after each release CL_INIT until en and init_done, then the next aborted HS
// request inverts sts_abort_tgl from 0. Directed (user decision D7): core_rst_n falls inside the window
// of an abort arc sampled at edge j, between j and j + 1 and between j + 1 and j + 2, with the toggle
// at 0 and at 1 before the arc: 0 at once, the pending change cancelled, no change after the release.
// cfg_clk_settle_cyc 33. Expected values: the reference model of the bench and the checker.

// Inputs that would move the FSM out of state c at the next edge (Table 4-4).
function automatic void tc001_move(input int c);
  case (c)
    CL_INIT:      begin drv_id(1'b1); set_en(1'b1); drv_lp(LP11); end
    CL_STOP:      drv_lp($urandom_range(1, 0) ? LP01 : LP10);
    CL_HS_RQST:   drv_lp($urandom_range(1, 0) ? LP00 : LP10);
    CL_HS_PRPR:   drv_lp(LP11);
    CL_HS_TERM:   drv_lp(LP11);
    CL_HS_CLK:    drv_ca(1'b0);
    CL_ULPS_RQST: drv_lp($urandom_range(1, 0) ? LP00 : LP01);
    CL_ULPS:      drv_lp(LP10);
    default:      drv_lp(LP11);   // CL_HS_END, CL_ULPS_EXIT, CL_WAIT
  endcase
  if ($urandom_range(1, 0)) drv_ca(!ca_int && c != CL_HS_CLK);
endfunction

// core_rst_n falls 0.5 to 4.5 ns after the next rising edge, in the cycle where the FSM is in state c
// (st_after() == c), the moving inputs are applied at the falling edge of that cycle, core_rst_n is
// held for ncyc rising edges and released at a falling edge.
task automatic tc001_rst_in(input int c, input int ncyc);
  real t;
  if (st_after() != c) sb_error($sformatf("bench: TC-001 state %0d not held (%0d)", c, st_after()));
  t = $urandom_range(4500, 500) / 1000.0;
  @(posedge clk);
  fork
    begin #(t); rst_n = 1'b0; end
    begin #2.5; tc001_move(c); end
  join
  repeat (ncyc) @(posedge clk);
  @(negedge clk);
  rst_n = 1'b1;
endtask

task automatic tc_001();
  real t;
  tick(3);
  for (int tv = 0; tv < 2; tv++)
    for (int c = CL_INIT; c <= CL_WAIT; c++) begin
      b6_set(tv == 1 && c != CL_INIT);
      lane_up();
      ensure_tgl(tv);
      // bring the FSM into c for the next cycle, with inputs that keep it there
      case (c)
        CL_INIT: begin
          set_en(1'b0);
          drv_id(1'b0);
          tick(1);
          drv_lp(LP01);
          set_en(1'b1);
          tick(2);
        end
        CL_HS_PRPR: begin hold_lp(LP01, 3); drv_lp(LP00); end
        default:    reach(c, 3);
      endcase
      tc001_rst_in(c, $urandom_range(40, 1));
      tick(2);
      lane_up();           // CL_INIT until en and init_done (model of Block No. 6 or driven)
      hs_abort(3);         // the next aborted HS request inverts sts_abort_tgl from 0
    end
  // D7: core_rst_n falls in the window of an abort arc at j, between j and j + 1 or j + 1 and j + 2
  b6_set(1'b1);
  for (int tv = 0; tv < 2; tv++)
    for (int w = 0; w < 2; w++) begin
      lane_up();
      ensure_tgl(tv);
      hold_lp(LP01, 3);
      drv_lp(LP10);        // sampled at the next edge j in CL_HS_RQST: the abort arc
      @(posedge clk);      // edge j
      if (w == 1) @(posedge clk);
      t = $urandom_range(4500, 500) / 1000.0;
      #(t);
      rst_n = 1'b0;
      repeat ($urandom_range(40, 1)) @(posedge clk);
      @(negedge clk);
      rst_n = 1'b1;
      tick(2);
      lane_up();
      hs_abort(3);
    end
  to_stop();
endtask
