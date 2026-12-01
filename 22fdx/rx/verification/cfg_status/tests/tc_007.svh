// TC-007 REQ-029, REQ-030, REQ-393, REQ-054, REQ-059, REQ-060, REQ-061, REQ-395, REQ-212, REQ-215,
// REQ-407, REQ-432, REQ-433, REQ-434, REQ-435, REQ-410, REQ-411, REQ-439, REQ-440
// Single events: each of the 6 x PARA_NUM_LANES + 1 status toggles changed once in each direction;
// only its own flag and counter move: flag 1, counter 1, then 2 (1 when PARA_CNT_WIDTH is 1). The
// latency is pinned (Part 4 section 3, §4.1): a toggle changed in slot t gives the event in cycle
// t+2, so a read whose first access cycle is cycle t+2 returns the old count and one whose first
// access cycle is cycle t+3 the new count. Every flag is cleared before the next channel.

task automatic tc_007();
  bit [31:0] s [8];
  bit [31:0] d;
  int        t, two;
  two = (CNT_MAX < 2) ? CNT_MAX : 2;
  for (int b = 0; b < 25; b++) begin
    if (!ch_on(b)) continue;
    // rising change
    t = slot_now() + 3;
    fork
      begin
        wait_slot(t);
        set_tgl(b, 1'b1);
      end
    join_none
    rd(cnt_addr(b), d, t + 1);
    expect_eq($sformatf("counter %0d in the cycle of its event", b), (d >> cnt_sh(b)) & 32'hFF,
              32'h0);
    rd_status(s);
    expect_eq($sformatf("STS_STICKY after the rise of toggle %0d", b), s[0], 32'd1 << b);
    for (int c = 0; c < 25; c++)
      if (ch_on(c)) expect_eq($sformatf("counter %0d after the rise of toggle %0d", c, b),
                              cnt_of(s, c), (c == b) ? 1 : 0);
    // falling change
    t = slot_now() + 3;
    fork
      begin
        wait_slot(t);
        set_tgl(b, 1'b0);
      end
    join_none
    rd(cnt_addr(b), d, t + 2);
    expect_eq($sformatf("counter %0d in the cycle after its event", b), (d >> cnt_sh(b)) & 32'hFF,
              two);
    rd_status(s);
    expect_eq($sformatf("STS_STICKY after the fall of toggle %0d", b), s[0], 32'd1 << b);
    for (int c = 0; c < 25; c++)
      if (ch_on(c)) expect_eq($sformatf("counter %0d after the fall of toggle %0d", c, b),
                              cnt_of(s, c), (c == b) ? two : 0);
    wr(A_STICKY, 32'hFFFF_FFFF);
    rd_status(s);
    for (int i = 0; i < 8; i++) expect_eq("status after the clear of every flag", s[i], 32'h0);
  end
endtask
