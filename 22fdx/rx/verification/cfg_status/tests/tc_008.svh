// TC-008 REQ-029, REQ-030, REQ-393, REQ-054, REQ-059, REQ-060, REQ-061, REQ-395, REQ-212, REQ-215,
// REQ-407, REQ-411, REQ-439, REQ-440
// Saturation: 2^PARA_CNT_WIDTH + 3 events on every channel, each toggle changed every three
// cycles (the closest REQ-061 allows): each counter stops at all ones (PARA_CNT_WIDTH bits), the
// bits above PARA_CNT_WIDTH read 0, the flags stay set. Then every flag is cleared and one more
// event counts 1.

task automatic tc_008();
  bit [31:0] s [8];
  for (int i = 0; i < CNT_MAX + 4; i++) begin
    @(negedge clk);
    for (int b = 0; b < 25; b++) if (ch_on(b)) set_tgl(b, !tgl[b]);
    repeat (2) @(negedge clk);
    if (i == CNT_MAX / 2) begin
      // a read of every counter while they count
      for (int c = 0; c < 8; c++) rd(7'(A_STICKY + 4 * c), s[c]);
    end
  end
  repeat (6) @(posedge clk);
  rd_status(s);
  expect_eq("STS_STICKY after saturation", s[0], FLAG_RD);
  for (int k = 0; k < 6; k++)
    expect_eq($sformatf("counter register 0x%h after saturation", 36 + 4 * k), s[1+k], CNT_RD);
  expect_eq("CNT_CL_ABORT after saturation", s[7], 32'(CNT_MAX));
  wr(A_STICKY, 32'hFFFF_FFFF);
  for (int b = 0; b < 25; b++) if (ch_on(b)) flip(b);
  repeat (6) @(posedge clk);
  rd_status(s);
  expect_eq("STS_STICKY after the clear and one event", s[0], FLAG_RD);
  for (int b = 0; b < 25; b++)
    if (ch_on(b)) expect_eq($sformatf("counter %0d after the clear and one event", b),
                            cnt_of(s, b), 1);
endtask
