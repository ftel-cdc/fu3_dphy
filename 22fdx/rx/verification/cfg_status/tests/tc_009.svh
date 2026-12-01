// TC-009 REQ-029, REQ-030, REQ-054, REQ-059, REQ-060, REQ-061, REQ-395, REQ-399, REQ-421, REQ-407,
// REQ-408, REQ-410
// Sticky clear: writes of 1 to single flags, to groups and to every flag, and writes of 0; each
// flag and its counter clear alone at the end of the first access cycle; the other flags and
// counters keep their values (expected values from the read before the write); a write of 1 to a
// bit without a flag (lanes at or above PARA_NUM_LANES, bits 31:25) changes nothing.

function automatic void tc009_exp(input bit [31:0] s [8], input bit [31:0] m,
                                  output bit [31:0] e [8]);
  e = s;
  for (int b = 0; b < 25; b++)
    if (ch_on(b) && m[b]) begin
      e[0][b] = 1'b0;
      if (b == 24) e[7][7:0] = 8'h0;
      else         e[1 + b / 4][8 * (b % 4) +: 8] = 8'h0;
    end
endfunction

task automatic tc009_check(input string what, input bit [31:0] e [8]);
  bit [31:0] s [8];
  rd_status(s);
  for (int i = 0; i < 8; i++) expect_eq($sformatf("%s, word 0x%h", what, 32 + 4 * i), s[i], e[i]);
endtask

task automatic tc009_set(input bit [31:0] m);   // one event on every channel of m
  for (int b = 0; b < 25; b++) if (ch_on(b) && m[b]) flip(b);
  repeat (6) @(posedge clk);
endtask

task automatic tc_009();
  bit [31:0] s [8];
  bit [31:0] e [8];
  bit [31:0] m;
  for (int b = 0; b < 25; b++)
    if (ch_on(b)) repeat (1 + $urandom_range(2, 0)) flip(b);
  repeat (6) @(posedge clk);
  // single flags
  for (int b = 0; b < 25; b++) begin
    if (!ch_on(b)) continue;
    rd_status(s);
    tc009_exp(s, 32'd1 << b, e);
    wr(A_STICKY, 32'd1 << b);
    tc009_check($sformatf("after the clear of flag %0d", b), e);
    tc009_set(32'd1 << b);
  end
  // groups
  for (int i = 0; i < 24; i++) begin
    rd_status(s);
    m = $urandom & $urandom & FLAG_RD;
    tc009_exp(s, m, e);
    wr(A_STICKY, m);
    tc009_check($sformatf("after the clear of the flags %h", m), e);
    tc009_set(m);
  end
  // every flag
  wr(A_STICKY, 32'hFFFF_FFFF);
  for (int i = 0; i < 8; i++) e[i] = 32'h0;
  tc009_check("after the clear of every flag", e);
  // writes of 0 and of the bits without a flag
  tc009_set(FLAG_RD);
  rd_status(s);
  wr(A_STICKY, 32'h0);
  tc009_check("after a write of 0", s);
  wr(A_STICKY, ~FLAG_RD);
  tc009_check("after a write of 1 to the bits without a flag", s);
  for (int b = 0; b < 24; b++)
    if (!ch_on(b)) begin
      wr(A_STICKY, 32'd1 << b);
      tc009_check($sformatf("after a write of 1 to bit %0d (lane outside the configuration)", b),
                  s);
    end
endtask
