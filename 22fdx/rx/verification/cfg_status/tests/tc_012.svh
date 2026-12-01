// TC-012 REQ-029, REQ-030, REQ-054, REQ-394, REQ-059, REQ-060, REQ-061, REQ-395, REQ-398, REQ-400,
// REQ-441, REQ-402, REQ-407, REQ-436
// Resets: presetn asserted at random times between two edges, during an access; presetn released
// with source toggles at 1 and phy_core_rst Low (each counted once, §4.10) and with phy_core_rst
// High (nothing counted); phy_core_rst and lane disables during traffic never reset the
// configuration, the flags or the counters. After each release the bench keeps the quiet window.

task automatic tc012_after_presetn(input string what);
  bit [31:0] s [8];
  bit [31:0] d;
  for (int r = 0; r < 7; r++) begin
    rd(7'(4 * r), d);
    expect_eq($sformatf("register 0x%h %s", 4 * r, what), d, RST_VAL[r] & rmask(r));
  end
  repeat (6) @(posedge clk);
  rd_status(s);
  for (int b = 0; b < 25; b++)
    if (ch_on(b)) begin
      expect_eq($sformatf("flag %0d %s", b, what), 32'(s[0][b]), 32'(tgl[b]));
      expect_eq($sformatf("counter %0d %s", b, what), cnt_of(s, b), tgl[b] ? 1 : 0);
    end
endtask

task automatic tc_012();
  bit [31:0]  s [8];
  bit [31:0]  d;
  bit [31:0]  cfgv [7];
  // 1. presetn during accesses, with some toggles at 1 and phy_core_rst Low
  for (int i = 0; i < 10; i++) begin
    for (int r = 0; r < 7; r++) wr(7'(4 * r), $urandom);
    for (int b = 0; b < 25; b++) if (ch_on(b) && $urandom_range(1, 0)) flip(b);
    repeat (6) @(posedge clk);
    fork
      begin
        bit [31:0] t;
        apb(1'($urandom), 7'($urandom_range(63, 0)), $urandom, t);
      end
    join_none
    repeat (i % 2) @(posedge clk);
    presetn_pulse($urandom_range(4, 1));
    wait fork;
    wait_quiet();
    tc012_after_presetn($sformatf("after presetn %0d (toggles at 1 counted once)", i));
  end
  // 2. presetn released while phy_core_rst is High: the toggles were cleared, nothing counted
  for (int b = 0; b < 25; b++) if (ch_on(b) && !tgl[b]) flip(b);
  repeat (6) @(posedge clk);
  fork
    core_rst(60);
  join_none
  wait (phy_core_rst === 1'b1);
  presetn_pulse(3);
  wait fork;
  repeat (12) @(posedge clk);
  wait_quiet();
  tc012_after_presetn("after presetn with phy_core_rst High");
  rd_status(s);
  for (int i = 0; i < 8; i++) expect_eq("nothing counted", s[i], 32'h0);
  // 3. phy_core_rst pulses and lane disables during traffic
  for (int r = 0; r < 7; r++) begin
    cfgv[r] = $urandom;
    wr(7'(4 * r), cfgv[r]);
  end
  rnd_on      = 1'b1;
  ev_permille = 30;
  fork
    rnd_enables(20);
    begin
      for (int p = 0; p < 6; p++) begin
        repeat ($urandom_range(300, 100)) @(posedge clk);
        core_rst((p % 3 == 0) ? 1 : $urandom_range(50, 2));
      end
    end
  join_none
  for (int i = 0; i < 700; i++) begin
    if ($urandom_range(3, 0) == 0) repeat ($urandom_range(3, 1)) @(posedge clk);
    rd(7'(4 * $urandom_range(15, 0)), d);
  end
  rnd_on      = 1'b0;
  ev_permille = 0;
  wait fork;
  set_en(1'b1, '1);
  repeat (12) @(posedge clk);
  for (int r = 0; r < 7; r++) begin
    rd(7'(4 * r), d);
    expect_eq($sformatf("register 0x%h kept through phy_core_rst and disables", 4 * r), d,
              cfgv[r] & rmask(r));
  end
  rd_status(s);
endtask
