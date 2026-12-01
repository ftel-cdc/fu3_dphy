// TC-013 REQ-029, REQ-030, REQ-393, REQ-054, REQ-055, REQ-394, REQ-057, REQ-059, REQ-060,
// REQ-061, REQ-395, REQ-212, REQ-214, REQ-215, REQ-396, REQ-397, REQ-398, REQ-399, REQ-421,
// REQ-216, REQ-400, REQ-401, REQ-422, REQ-423, REQ-406, REQ-407, REQ-432, REQ-433, REQ-434,
// REQ-435, REQ-436, REQ-437, REQ-438, REQ-410, REQ-411, REQ-439, REQ-440
// Random: 50000 cycles of random APB accesses at random byte addresses, random events on every
// channel at least three cycles apart, random clears of flags, state changes, phy_core_rst pulses
// and lane enables, one presetn at a random time; every read and every cfg_* output is checked
// against the reference model of the bench (and the reads of status by the checker).

task automatic tc_013();
  int        t_end, t_rst;
  bit [31:0] d, v;
  bit [6:0]  a;
  t_end       = cyc + 50000;
  t_rst       = cyc + $urandom_range(40000, 10000);
  rnd_on      = 1'b1;
  ev_permille = 25;
  fork
    rnd_states();
    rnd_enables(4);
    begin
      while (rnd_on) begin
        @(negedge clk);
        if (rnd_on && $urandom_range(1999, 0) == 0)
          core_rst(($urandom_range(3, 0) == 0) ? 1 : $urandom_range(60, 2));
      end
    end
    begin
      wait (cyc >= t_rst);
      presetn_pulse($urandom_range(5, 1));
    end
  join_none
  while (cyc < t_end) begin
    if ($urandom_range(9, 0) < 4) repeat ($urandom_range(3, 1)) @(posedge clk);
    case ($urandom_range(9, 0))
      0, 1, 2: rd(7'(28 + 4 * $urandom_range(8, 0) + $urandom_range(3, 0)), d);
      3:       rd(7'($urandom_range(127, 0)), d);
      4, 5:    wr(7'(4 * $urandom_range(6, 0) + $urandom_range(3, 0)), $urandom);
      6: begin
        v = ($urandom_range(1, 0)) ? (32'd1 << $urandom_range(24, 0)) : ($urandom & $urandom);
        wr(7'(32 + $urandom_range(3, 0)), v);
      end
      7:       wr(7'($urandom_range(127, 0)), $urandom);
      default: rd(7'(4 * $urandom_range(6, 0) + $urandom_range(3, 0)), d);
    endcase
  end
  rnd_on      = 1'b0;
  ev_permille = 0;
  wait fork;
  set_en(1'b1, '1);
  repeat (12) @(posedge clk);
  for (int w = 0; w < 16; w++) rd(7'(4 * w), d);
endtask
