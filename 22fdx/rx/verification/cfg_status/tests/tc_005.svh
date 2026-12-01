// TC-005 REQ-029, REQ-030, REQ-395, REQ-420, REQ-401, REQ-403, REQ-406, REQ-407, REQ-408
// Address map: a read, a write of all ones and a read at every byte address 0x00 to 0x7F. An
// address without a register (0x40 to 0x7F) reads 0 and ignores the write: after each such write
// the 16 registers are read and compared with the model, with the read-write registers at 0 so that
// a write landing on one of them shows. A write to a read-only register (STS_STATE, counters)
// changes nothing; STS_STICKY is write-1-to-clear and is done last.

task automatic tc005_map_unchanged();
  bit [31:0] d;
  for (int w = 0; w < 16; w++) rd(7'(4 * w), d);
endtask

task automatic tc_005();
  bit [31:0] d, prev_v;
  int        w;
  for (int r = 0; r < 7; r++) wr(7'(4 * r), 32'h0);
  for (int b = 0; b < 25; b++) if (ch_on(b)) flip(b);
  repeat (6) @(posedge clk);
  // addresses without a register
  for (int a = 64; a < 128; a++) begin
    rd(7'(a), d);
    expect_eq($sformatf("read of 0x%h", a), d, 32'h0);
    wr(7'(a), 32'hFFFF_FFFF);
    rd(7'(a), d);
    expect_eq($sformatf("read of 0x%h after the write", a), d, 32'h0);
    tc005_map_unchanged();
    for (int r = 0; r < 7; r++) expect_cfg(r, 32'h0);
  end
  // read-write registers and STS_STATE
  for (int a = 0; a < 32; a++) begin
    w = a / 4;
    rd(7'(a), prev_v);
    wr(7'(a), 32'hFFFF_FFFF);
    rd(7'(a), d);
    if (w <= 6) expect_eq($sformatf("read of 0x%h after all ones", a), d, rmask(w));
    else        expect_eq($sformatf("STS_STATE at 0x%h after a write", a), d, prev_v);
    if (w <= 6) wr(7'(a), 32'h0);
  end
  // counter registers: read only
  for (int a = 36; a < 64; a++) begin
    rd(7'(a), prev_v);
    wr(7'(a), 32'hFFFF_FFFF);
    rd(7'(a), d);
    expect_eq($sformatf("counter register at 0x%h after a write", a), d, prev_v);
  end
  // STS_STICKY: all ones clears every flag and counter
  for (int a = 32; a < 36; a++) begin
    for (int b = 0; b < 25; b++) if (ch_on(b)) flip(b);
    repeat (6) @(posedge clk);
    rd(7'(a), d);
    expect_eq($sformatf("STS_STICKY at 0x%h before the clear", a), d, FLAG_RD);
    wr(7'(a), 32'hFFFF_FFFF);
    rd(7'(a), d);
    expect_eq($sformatf("STS_STICKY at 0x%h after the clear", a), d, 32'h0);
    tc005_map_unchanged();
  end
endtask
