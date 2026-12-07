// TC-011 REQ-047, REQ-061, REQ-084, REQ-085, REQ-086, REQ-087, REQ-088, REQ-089, REQ-090, REQ-091,
// REQ-092, REQ-093, REQ-094, REQ-095, REQ-549, REQ-096, REQ-097, REQ-098, REQ-442, REQ-444, REQ-445,
// REQ-469, REQ-473, REQ-475, REQ-476
// Every input combination in every state. With en High, for each state of codes 0 to 10 and each
// combination of lp_state (4), clk_active (2) and init_done (2), the bench drives the state by its
// regular sequence, applies the combination at one edge, and again for 3 edges; the reference model
// and SVA-005 check the next state and the outputs. In CL_HS_TERM each combination before and after the
// settle end (n(k) < M and n(k) >= M); in CL_HS_PRPR the combination at the edge that samples
// CL_HS_PRPR. 12 situations x 16 combinations = 192 cases at cfg_clk_settle_cyc 33; at 1, M = 1 and every
// edge of CL_HS_TERM has n(k) >= M, so the 16 cases before the settle end do not exist there and 176
// cases run (open point for Gate 3b). init_done is driven by the bench (no model of Block No. 6).

// Back to CL_STOP from any state: en and init_done High, LP-11.
task automatic tc011_recover();
  set_en(1'b1);
  drv_id(1'b1);
  drv_ca(1'b0);
  drv_lp(LP11);
  wait_st(CL_STOP, 10);
  tick(1);
endtask

// The FSM in situation sit during the next cycle: codes 0 to 10, 11 = CL_HS_TERM after the settle end.
task automatic tc011_drive(input int sit, input int m);
  case (sit)
    CL_INIT: begin
      set_en(1'b0);
      drv_id(1'b0);
      tick(1);
      set_en(1'b1);
      drv_lp(LP01);
    end
    11: begin
      reach(CL_HS_TERM, 3);
      while (st() == CL_HS_TERM && n_up() < m + int'($urandom_range(2, 0))) tick(1);
    end
    default: reach(sit, 3);
  endcase
  expect_st((sit == 11) ? CL_HS_TERM : sit, "TC-011 situation");
endtask

task automatic tc_011();
  int vals [2] = '{33, 1};
  int m, ncase;
  b6_set(1'b0);
  lane_up();
  foreach (vals[vi]) begin
    to_stop();
    en_low(3, vals[vi]);
    lane_up();
    m     = m_cur();
    ncase = 0;
    for (int sit = 0; sit < 12; sit++) begin
      if (sit == CL_HS_TERM && m < 2) continue;   // no edge with n(k) < M = 1
      for (int combo = 0; combo < 16; combo++)
        for (int hd = 0; hd < 2; hd++) begin
          tc011_recover();
          tc011_drive(sit, m);
          drv_lp(2'(combo % 4));
          drv_ca(combo / 4 % 2);
          drv_id(combo / 8);
          tick((hd == 0) ? 1 : 3);
          if (hd == 0) ncase++;
        end
    end
    $display("TC-011: cfg_clk_settle_cyc %0d, %0d cases (situation x combination)", vals[vi], ncase);
  end
  tc011_recover();
endtask
