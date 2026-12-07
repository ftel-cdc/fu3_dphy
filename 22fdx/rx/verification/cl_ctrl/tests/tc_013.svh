// TC-013 REQ-047, REQ-057, REQ-061, REQ-063, REQ-084, REQ-089, REQ-090, REQ-093, REQ-549, REQ-096,
// REQ-550, REQ-097, REQ-098, REQ-551, REQ-552, REQ-099, REQ-100, REQ-101, REQ-103, REQ-442, REQ-445,
// REQ-446, REQ-469, REQ-470, REQ-471, REQ-472, REQ-476, REQ-477
// Random sequences against the reference model, 200000 cycles: line-state sequences drawn from the
// regular HS entry and exit, the ULPS entry and exit, the two aborts, LP-11 from any state and random
// values (20 percent), each value held 1 to 300 cycles (3 or more in 80 percent); clk_active following
// the HS windows with random rise and fall times, plus random toggles (10 percent of the sequences); en
// Low 20 times at random (1 to 100 cycles), cfg_clk_settle_cyc changed to a random one of 33, 1, 255, 0
// while it is Low, init_done from the model of Block No. 6 with a random lag of 0, 1 or 2 edges on its
// fall; core_rst_n asserted 5 times at random times between edges (1 to 40 cycles). Every property and
// the reference model check every edge. The seed: +ntb_random_seed=<n> (or +SEED=<n>).

function automatic int tc013_hold();   // 1 to 300 cycles, 3 or more in 80 percent
  return ($urandom_range(9, 0) < 8) ? $urandom_range(300, 3) : $urandom_range(2, 1);
endfunction

task automatic tc013_lp(input logic [1:0] v, input bit ca_rnd);
  int n;
  n = tc013_hold();
  drv_lp(v);
  if (ca_rnd) begin
    for (int i = 0; i < n; i++) begin
      if ($urandom_range(9, 0) == 0) drv_ca(!ca_int);
      tick(1);
    end
  end else tick(n);
endtask

task automatic tc_013();
  int t_end, ev_en [20], ev_rst [5], ne, nr;
  int cfgs [4] = '{33, 1, 255, 0};
  b6_set(1'b1);
  b6_lag_rnd = 1'b1;
  lane_up();
  t_end = cyc + 200000;
  for (int i = 0; i < 20; i++) ev_en[i] = cyc + $urandom_range(199000, 500);
  for (int i = 0; i < 5; i++) ev_rst[i] = cyc + $urandom_range(199000, 500);
  ev_en.sort();
  ev_rst.sort();
  ne = 0;
  nr = 0;
  fork
    // en Low events, cfg_clk_settle_cyc written while en is Low
    begin
      while (ne < 20) begin
        while (cyc < ev_en[ne]) tick(1);
        en_low($urandom_range(100, 1), cfgs[$urandom_range(3, 0)]);
        set_en(1'b1);
        ne++;
      end
    end
    // core_rst_n events between two edges
    begin
      while (nr < 5) begin
        while (cyc < ev_rst[nr]) @(posedge clk);
        #($urandom_range(4500, 500) / 1000.0);
        rst_n = 1'b0;
        repeat ($urandom_range(40, 1)) @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;
        nr++;
      end
    end
    // line states and clk_active
    begin
      bit cr;
      while (cyc < t_end) begin
        cr = ($urandom_range(9, 0) == 0);
        case ($urandom_range(9, 0))
          0, 1, 2: begin   // regular HS entry and exit
            drv_ca(1'b0);
            tc013_lp(LP11, cr);
            tc013_lp(LP01, cr);
            drv_lp(LP00);
            tick($urandom_range(300, 1));
            drv_ca(1'b1);
            tick($urandom_range(3000, 1));
            drv_ca(1'b0);
            tick($urandom_range(30, 1));
            tc013_lp(LP11, cr);
          end
          3: begin         // ULPS entry and exit
            tc013_lp(LP10, cr);
            tc013_lp(LP00, cr);
            tc013_lp(LP10, cr);
            tc013_lp(LP11, cr);
          end
          4: begin         // aborted HS request
            tc013_lp(LP01, cr);
            tc013_lp(LP10, cr);
            tc013_lp(2'($urandom_range(2, 0)), cr);
            tc013_lp(LP11, cr);
          end
          5: begin         // aborted ULPS entry
            tc013_lp(LP10, cr);
            tc013_lp(LP01, cr);
            tc013_lp(LP11, cr);
          end
          6: tc013_lp(LP11, cr);   // LP-11 from any state
          default: begin   // random values
            drv_ca($urandom_range(1, 0));
            tc013_lp(2'($urandom_range(3, 0)), cr);
          end
        endcase
      end
    end
  join
  b6_lag_rnd = 1'b0;
  drv_ca(1'b0);
  lane_up();
endtask
