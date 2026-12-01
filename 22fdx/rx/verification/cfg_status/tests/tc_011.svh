// TC-011 REQ-029, REQ-030, REQ-054, REQ-394, REQ-059, REQ-060, REQ-061, REQ-395, REQ-396, REQ-397,
// REQ-398, REQ-400, REQ-407, REQ-432, REQ-436, REQ-437, REQ-438
// Destination clears (§4.10, Part 4 section 4): phy_core_rst pulses (one cycle, then 45 cycles) and
// lane disables (dl_enable_x Low, cl_enable Low) while the source toggles are cleared to 0 when the
// receiver core clears them (all at the assertion of phy_core_rst; the three Block No. 4 toggles of
// a lane in the cycle where the lane clear starts): no event is counted; events of the other
// channels during a lane disable count; the flags, the counters and the configuration keep their
// values; events after the release count; then enables changed at random times with random events.
// Expected values come from the status read before each step; the model checks every read too.

bit [31:0] tc011_cfg [7];

function automatic int tc011_sat(input int v);
  return (v >= CNT_MAX) ? CNT_MAX : v + 1;
endfunction

task automatic tc011_check_cfg(input string when);
  bit [31:0] d;
  for (int r = 0; r < 7; r++) begin
    rd(7'(4 * r), d);
    expect_eq($sformatf("register 0x%h %s", 4 * r, when), d, tc011_cfg[r] & rmask(r));
    expect_cfg(r, tc011_cfg[r] & STORE[r]);
  end
endtask

// Status after the events of the channels in m (one each), from the status s before them.
function automatic void tc011_exp(input bit [31:0] s [8], input bit [31:0] m,
                                  output bit [31:0] e [8]);
  e = s;
  for (int b = 0; b < 25; b++)
    if (ch_on(b) && m[b]) begin
      e[0][b] = 1'b1;
      if (b == 24) e[7][7:0] = 8'(tc011_sat(cnt_of(s, b)));
      else         e[1 + b / 4][8 * (b % 4) +: 8] = 8'(tc011_sat(cnt_of(s, b)));
    end
endfunction

task automatic tc011_cmp(input string what, input bit [31:0] e [8]);
  bit [31:0] s [8];
  rd_status(s);
  for (int i = 0; i < 8; i++) expect_eq($sformatf("%s, word 0x%h", what, 32 + 4 * i), s[i], e[i]);
endtask

task automatic tc_011();
  bit [31:0]  s [8];
  bit [31:0]  e [8];
  bit [31:0]  m, b4x, b4;
  bit [N-1:0] dl;
  bit [31:0]  d;
  for (int r = 0; r < 7; r++) begin
    tc011_cfg[r] = RST_VAL[r] ^ 32'h5A5A_5A5A;
    wr(7'(4 * r), tc011_cfg[r]);
  end
  b4 = '0;
  for (int b = 0; b < 12; b++) if (ch_on(b)) b4[b] = 1'b1;
  // 1. phy_core_rst pulses with every toggle at 1
  for (int p = 0; p < 2; p++) begin
    for (int b = 0; b < 25; b++) if (ch_on(b) && !tgl[b]) flip(b);
    repeat (6) @(posedge clk);
    rd_status(s);
    core_rst((p == 0) ? 1 : 45);
    repeat (10) @(posedge clk);
    tc011_cmp($sformatf("after a phy_core_rst pulse %0d with every toggle at 1", p), s);
    tc011_check_cfg("after a phy_core_rst pulse");
    for (int b = 0; b < 25; b++) if (ch_on(b)) flip(b);   // events after the release count
    repeat (6) @(posedge clk);
    tc011_exp(s, FLAG_RD, e);
    tc011_cmp("events after the release of phy_core_rst", e);
  end
  // 2. each lane disabled with its Block No. 4 toggles at 1
  for (int x = 0; x < N; x++) begin
    b4x = (32'd1 << x) | (32'd1 << (4 + x)) | (32'd1 << (8 + x));
    for (int k = 0; k < 3; k++) if (!tgl[4*k+x]) flip(4 * k + x);
    repeat (6) @(posedge clk);
    rd_status(s);
    @(posedge clk);
    #(rand_off());
    dl    = dl_enable;
    dl[x] = 1'b0;
    set_en(cl_enable, dl);
    repeat (6) @(posedge clk);
    m = FLAG_RD & ~b4x;
    for (int b = 0; b < 25; b++) if (ch_on(b) && m[b]) flip(b);
    repeat (6) @(posedge clk);
    tc011_exp(s, m, e);
    tc011_cmp($sformatf("lane %0d disabled: other channels count, its Block No. 4 ones not", x), e);
    @(posedge clk);
    #(rand_off());
    dl[x] = 1'b1;
    set_en(cl_enable, dl);
    repeat (8) @(posedge clk);
    tc011_cmp($sformatf("lane %0d enabled again", x), e);
    for (int k = 0; k < 3; k++) flip(4 * k + x);
    repeat (6) @(posedge clk);
    s = e;
    tc011_exp(s, b4x, e);
    tc011_cmp($sformatf("lane %0d: Block No. 4 events after the release count", x), e);
  end
  // 3. cl_enable Low with the Block No. 4 toggles of every lane at 1
  for (int b = 0; b < 12; b++) if (ch_on(b) && !tgl[b]) flip(b);
  repeat (6) @(posedge clk);
  rd_status(s);
  @(posedge clk);
  #(rand_off());
  set_en(1'b0, dl_enable);
  repeat (6) @(posedge clk);
  m = FLAG_RD & ~b4;
  for (int b = 0; b < 25; b++) if (ch_on(b) && m[b]) flip(b);
  repeat (6) @(posedge clk);
  tc011_exp(s, m, e);
  tc011_cmp("cl_enable Low: core-clear channels count, Block No. 4 ones not", e);
  @(posedge clk);
  #(rand_off());
  set_en(1'b1, dl_enable);
  repeat (8) @(posedge clk);
  tc011_cmp("cl_enable High again", e);
  tc011_check_cfg("after the lane disables");
  // 4. enables changed at random times, random events, random reads; the model checks the reads
  rnd_on      = 1'b1;
  ev_permille = 40;
  fork
    rnd_enables(40);
  join_none
  for (int i = 0; i < 600; i++) begin
    if ($urandom_range(3, 0) == 0) repeat ($urandom_range(3, 1)) @(posedge clk);
    rd(7'(A_STICKY + 4 * $urandom_range(7, 0)), d);
  end
  rnd_on      = 1'b0;
  ev_permille = 0;
  wait fork;
  set_en(1'b1, '1);
  repeat (12) @(posedge clk);
  rd_status(s);
  tc011_check_cfg("at the end");
endtask
