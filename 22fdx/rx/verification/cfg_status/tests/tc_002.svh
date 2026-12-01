// TC-002 REQ-029, REQ-030, REQ-057, REQ-395, REQ-210, REQ-420, REQ-214, REQ-407, REQ-424, REQ-425,
// REQ-426, REQ-427, REQ-408, REQ-409, REQ-412
// Read-write registers: all-ones, all-zeros, walking-one and random writes to the seven read-write
// registers, each read back; the cfg_* outputs follow at the end of the first access cycle (the
// model compares them at every falling edge; here they are also checked after each write against
// the written value); bits not listed in Table 6-2 read 0 (read masks of Table 6-2).

task automatic tc002_one(input int r, input bit [31:0] v);
  bit [31:0] d;
  wr(7'(4 * r), v);
  expect_cfg(r, v & STORE[r]);
  rd(7'(4 * r), d);
  expect_eq($sformatf("read-back of 0x%h after writing %h", 4 * r, v), d, v & rmask(r));
endtask

task automatic tc_002();
  bit [31:0] d;
  for (int r = 0; r < 7; r++) begin
    tc002_one(r, 32'hFFFF_FFFF);
    tc002_one(r, 32'h0000_0000);
    for (int b = 0; b < 32; b++) tc002_one(r, 32'd1 << b);
    for (int b = 0; b < 32; b++) tc002_one(r, ~(32'd1 << b));
    repeat (16) tc002_one(r, $urandom);
  end
  // the seven registers written back to back with random values, then read back to back
  for (int i = 0; i < 4; i++) begin
    bit [31:0] v [7];
    for (int r = 0; r < 7; r++) begin
      v[r] = $urandom;
      wr(7'(4 * r), v[r]);
    end
    for (int r = 0; r < 7; r++) begin
      rd(7'(4 * r), d);
      expect_eq($sformatf("register 0x%h after the block of writes", 4 * r), d, v[r] & rmask(r));
      expect_cfg(r, v[r] & STORE[r]);
    end
  end
  // the reset values written again
  for (int r = 0; r < 7; r++) tc002_one(r, RST_VAL[r]);
endtask
