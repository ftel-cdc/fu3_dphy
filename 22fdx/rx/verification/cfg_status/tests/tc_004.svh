// TC-004 REQ-029, REQ-030, REQ-395, REQ-401, REQ-403, REQ-422, REQ-423, REQ-407
// APB timing (§5.3): reads and writes back to back and with idle cycles between them, paddr bits
// 1:0 at 0, 1, 2 and 3; pready Low in the first and High in the second access cycle (the manager
// counts the access cycles, SVA-001 checks it); a write takes effect at the end of the first access
// cycle (cfg_hs_settle_cyc sampled in the first and in the second access cycle); a read returns the
// first access cycle (a counter or a flag that changes at the edge ending the cycle before the
// setup cycle or the setup cycle is seen, one that changes at the end of the first or of the
// second access cycle is not).

bit [7:0] tc004_old, tc004_new;

task automatic tc_004();
  bit [31:0] d, v;
  bit [7:0]  prev_v;
  int        r, s, te, b;
  int        chans [7] = '{0, 4, 8, 12, 16, 20, 24};
  // 1. 300 accesses to the read-write registers, back to back or after 1 to 3 idle cycles
  for (int i = 0; i < 300; i++) begin
    r = $urandom_range(6, 0);
    if ($urandom_range(1, 0)) repeat ($urandom_range(3, 1)) @(posedge clk);
    if ($urandom_range(1, 0)) wr(7'(4 * r + i % 4), $urandom);
    else rd(7'(4 * r + i % 4), d);
  end
  // 2. a write and a read of the same register back to back, different paddr bits 1:0
  for (r = 0; r < 7; r++) begin
    v = $urandom;
    wr(7'(4 * r + 3), v);
    rd(7'(4 * r + 1), d);
    expect_eq($sformatf("read after write of 0x%h", 4 * r), d, v & rmask(r));
    rd(7'(4 * r + 2), d);
    expect_eq($sformatf("second read of 0x%h", 4 * r), d, v & rmask(r));
  end
  // 3. a write takes effect at the end of the first access cycle
  for (int i = 0; i < 8; i++) begin
    v      = $urandom;
    prev_v = cfg_hs_settle;
    s      = slot_now() + 3;
    fork
      begin
        wait_slot(s + 1);
        tc004_old = cfg_hs_settle;
        wait_slot(s + 2);
        tc004_new = cfg_hs_settle;
      end
    join_none
    wr(A_HS_SETTLE, v, s);
    expect_eq("cfg_hs_settle_cyc in the first access cycle", 32'(tc004_old), 32'(prev_v));
    expect_eq("cfg_hs_settle_cyc in the second access cycle", 32'(tc004_new), 32'(v[7:0]));
  end
  // 4. a read returns the first access cycle: the counter (or the flag) of a channel changes at
  //    edge s + 1 + dd, s the setup edge of the read; dd < 0: seen, dd >= 0: not seen
  for (int c = 0; c < 7; c++) begin
    b = chans[c];
    if (!ch_on(b)) continue;
    for (int kind = 0; kind < 2; kind++)
      for (int dd = -2; dd <= 1; dd++) begin
        wr(A_STICKY, 32'd1 << b);                 // flag and counter of b at 0
        s  = slot_now() + 6;
        te = s + 1 + dd - 2;                      // toggle change: event at edge s + 1 + dd
        fork
          begin
            wait_slot(te);
            set_tgl(b, !tgl[b]);
          end
        join_none
        if (kind == 0) begin
          rd(cnt_addr(b), d, s);
          expect_eq($sformatf("counter %0d, change at edge s%0d", b, 1 + dd),
                    (d >> cnt_sh(b)) & 32'hFF, (dd < 0) ? 1 : 0);
        end else begin
          rd(A_STICKY, d, s);
          expect_eq($sformatf("flag %0d, change at edge s%0d", b, 1 + dd), 32'(d[b]),
                    (dd < 0) ? 1 : 0);
        end
        repeat (4) @(posedge clk);
      end
  end
endtask
