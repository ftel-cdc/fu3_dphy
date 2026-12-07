// TC-003 REQ-047, REQ-057, REQ-063, REQ-084, REQ-085, REQ-097, REQ-098, REQ-099, REQ-100, REQ-442,
// REQ-445, REQ-446, REQ-469, REQ-471, REQ-476, REQ-480
// en Low in every state (user decision D5: synchronous hold). For each of the 11 states, reached by
// the regular sequences (CL_WAIT by an aborted ULPS entry, so that the toggle stays), en falls at a
// falling edge for 1 cycle, 2 cycles and 10 to 100 cycles, with sts_abort_tgl at 0 and at 1: at the
// first edge that samples en Low the values of SVA-005 from the edge before (SVA-007 (a)), CL_INIT and
// the inactive values at every later edge m with en sampled Low at m - 1 (SVA-007 (b)), no output
// change between edges (SVA-010), the toggle unchanged (SVA-007 (c)); init_done from the model of
// Block No. 6, falling 0, 1 and 2 edges after en in turn, rising after the bench tinit of LP-11. In
// every disable of 2 cycles or more, cfg_clk_settle_cyc is written, while en is Low, with the next of
// 33, 1, 255, 0, and an HS entry follows the next CL_STOP: its CL_HS_TERM has the length of the new
// value (REQ-057). Directed (D7): an abort arc at edge j with the toggle at 0 and at 1, en sampled Low
// first at j + 1 and first at j + 2, for 1 and for 10 cycles: exactly one change in the window, none
// after it. en sampled Low in CL_HS_TERM at n(k) = 1, M / 2 and M - 1 (those that exist for
// M = max(cfg_clk_settle_cyc, 1)) at each of the four values, then a new HS entry: the count starts
// again from its own f (REQ-100). Expected values: the reference model of the bench and the checker.

// The FSM is in state c during the next cycle (en is then dropped at this falling edge).
task automatic tc003_reach(input int c);
  case (c)
    CL_INIT: begin
      b6_lag = 0;
      set_en(1'b0);
      tick(1);
      drv_lp(LP01);   // no LP-11: the model of Block No. 6 keeps init_done Low
      set_en(1'b1);
      tick(2);
    end
    CL_HS_TERM: begin
      reach(CL_HS_TERM, 3);
      tick($urandom_range(m_cur() > 1 ? m_cur() - 1 : 0, 0));
    end
    CL_HS_CLK: begin
      reach(CL_HS_CLK, 3);
      tick($urandom_range(5, 0));
    end
    default: reach(c, 3);
  endcase
  expect_st(c, "TC-003 state before en falls");
endtask

task automatic tc_003();
  int cfgs [4] = '{33, 1, 255, 0};
  int ci, lag_rot, dur, nv, m;
  int tgt [3];
  b6_set(1'b1);
  lane_up();
  ci      = 0;
  lag_rot = 0;
  for (int c = CL_INIT; c <= CL_WAIT; c++)
    for (int di = 0; di < 3; di++)
      for (int tv = 0; tv < 2; tv++) begin
        dur = (di == 0) ? 1 : (di == 1) ? 2 : $urandom_range(100, 10);
        to_stop();
        ensure_tgl(tv);
        tc003_reach(c);
        b6_lag  = lag_rot;
        lag_rot = (lag_rot + 1) % 3;
        nv      = (dur >= 2) ? cfgs[(ci + 1) % 4] : -1;
        en_low(dur, nv);
        if (nv >= 0) ci = (ci + 1) % 4;
        lane_up();
        if (nv >= 0) hs_burst($urandom_range(20, 1));   // HS entry after the change (REQ-057)
      end
  // D7: en sampled Low first at j + 1 or j + 2 after an abort arc at j, for 1 and for 10 cycles
  for (int tv = 0; tv < 2; tv++)
    for (int off = 1; off <= 2; off++)
      for (int di = 0; di < 2; di++) begin
        to_stop();
        ensure_tgl(tv);
        b6_lag = $urandom_range(2, 0);
        hold_lp(LP01, 3);
        drv_lp(LP10);
        tick(1);           // the arc is sampled at the edge just passed (j)
        if (off == 2) tick(1);
        en_low((di == 0) ? 1 : 10, -1);
        lane_up();
      end
  // REQ-100: en sampled Low in CL_HS_TERM at n(k) = 1, M / 2, M - 1, then a new entry
  for (int i = 0; i < 4; i++) begin
    to_stop();
    b6_lag = 0;
    en_low(3, cfgs[(ci + 1) % 4]);
    ci = (ci + 1) % 4;
    lane_up();
    m      = m_cur();
    tgt[0] = 1;
    tgt[1] = m / 2;
    tgt[2] = m - 1;
    for (int t = 0; t < 3; t++) begin
      if (tgt[t] < 1 || (t > 0 && tgt[t] == tgt[t-1]) || (t == 2 && tgt[t] == tgt[0])) continue;
      to_stop();
      reach(CL_HS_TERM, 3);
      while (st() == CL_HS_TERM && n_up() < tgt[t]) tick(1);
      en_low(2, -1);
      lane_up();
      hs_burst($urandom_range(10, 1));   // a new entry, clk_active High from before it: M cycles
    end
  end
  to_stop();
endtask
