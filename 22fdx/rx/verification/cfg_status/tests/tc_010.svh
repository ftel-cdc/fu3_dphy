// TC-010 REQ-029, REQ-030, REQ-054, REQ-059, REQ-060, REQ-061, REQ-395, REQ-399, REQ-423, REQ-407
// Clear against event: on every channel, an event at every cycle offset from -4 to +4 around the
// edge where a write of 1 to its flag takes effect (the end of the first access cycle, §5.3):
// offset 0, the event in that cycle, wins (flag 1, counter 1, §4.10); an earlier one is cleared
// (flag 0, counter 0); a later one counts from 0 (flag 1, counter 1). The flag is set before each
// write so that the clear is visible.

task automatic tc_010();
  bit [31:0] d, c;
  int        st, te;
  for (int b = 0; b < 25; b++) begin
    if (!ch_on(b)) continue;
    for (int off = -4; off <= 4; off++) begin
      if (!m_flag[b]) begin   // stimulus only: an event first when the flag is 0
        flip(b);
        repeat (6) @(posedge clk);
      end
      st = slot_now() + 8;     // setup edge of the write; the clear is at edge st + 1
      te = st - 1 + off;       // toggle change: its event is at edge st + 1 + off
      fork
        begin
          wait_slot(te);
          set_tgl(b, !tgl[b]);
        end
      join_none
      wr(A_STICKY, 32'd1 << b, st);
      repeat (8) @(posedge clk);
      rd(A_STICKY, d);
      rd(cnt_addr(b), c);
      expect_eq($sformatf("flag %0d, event at offset %0d from its clear", b, off), 32'(d[b]),
                (off >= 0) ? 1 : 0);
      expect_eq($sformatf("counter %0d, event at offset %0d from its clear", b, off),
                (c >> cnt_sh(b)) & 32'hFF, (off >= 0) ? 1 : 0);
    end
  end
endtask
