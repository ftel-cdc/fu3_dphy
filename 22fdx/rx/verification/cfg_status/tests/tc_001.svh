// TC-001 REQ-029, REQ-030, REQ-395, REQ-210, REQ-407, REQ-424, REQ-425, REQ-426, REQ-427, REQ-428,
// REQ-429, REQ-408, REQ-409, REQ-411, REQ-413
// Reset: every word address 0x00 to 0x7C read after the release of presetn; cfg_* outputs at the
// reset values of Table 6-1 for the configuration. Done after power-up, then again after every
// read-write register was moved away from its reset value, every flag and counter was moved
// away from 0 (each toggle changed twice, so that it ends at 0) and presetn was pulsed between
// two edges.
// Expected values are written out here from Table 6-1 and Table 6-2; the model checks them too.

// Value of word w after reset: Table 6-1, CFG_LANE masked per configuration (Table 6-2), STS_STATE
// equal to the state inputs (held still during the reads).
function automatic bit [31:0] tc001_exp(input int w);
  bit [31:0] v;
  v = '0;
  if (w <= 5) v = RST_VAL[w];
  else if (w == 6) v = LANE_RST;
  else if (w == 7) begin
    v[3:0] = cl_state;
    for (int x = 0; x < N; x++) v[5*x+8 +: 5] = dl_state[5*x +: 5];
  end
  return v;
endfunction

// cfg_* at the reset values for the configuration: cfg_lane_map 0xE4 at 4 lanes, 2'b10 at 2 lanes
// (field 1 on physical lane 1), 0 at 1 lane; cfg_lane_pol 0.
function automatic void tc001_cfg_reset(input string when);
  bit [7:0] lm;
  lm = (N == 4) ? 8'hE4 : (N == 2) ? 8'h02 : 8'h00;
  expect_eq({"cfg_hs_settle_cyc ", when}, 32'(cfg_hs_settle), 32'h13);
  expect_eq({"cfg_clk_settle_cyc ", when}, 32'(cfg_clk_settle), 32'h21);
  expect_eq({"cfg_tinit_cyc ", when}, 32'(cfg_tinit), 32'h4E20);
  expect_eq({"cfg_hs_rx_timeout_cyc ", when}, 32'(cfg_hs_to), 32'h4_0000);
  expect_eq({"cfg_esc_timeout_cyc ", when}, 32'(cfg_esc_to), 32'h4_0000);
  expect_eq({"cfg_eot_skip_bytes ", when}, 32'(cfg_eot), 32'h0E);
  expect_eq({"cfg_lane_map ", when}, 32'(cfg_lane_map), 32'(lm));
  expect_eq({"cfg_lane_pol ", when}, 32'(cfg_lane_pol), 32'h0);
endfunction

task automatic tc001_read_all(input string when);
  bit [31:0] d;
  for (int w = 0; w < 32; w++) begin
    rd(7'(4 * w), d);
    expect_eq($sformatf("word 0x%h %s", 4 * w, when), d, tc001_exp(w));
  end
endtask

task automatic tc_001();
  bit [31:0] s [8];
  @(negedge clk);
  cl_state = 4'($urandom);
  for (int x = 0; x < N; x++) dl_state[5*x +: 5] = 5'($urandom);
  tc001_cfg_reset("after power-up");
  tc001_read_all("after power-up");
  // away from reset
  for (int r = 0; r < 7; r++) wr(7'(4 * r), RST_VAL[r] ^ 32'hFFFF_FFFF);
  for (int b = 0; b < 25; b++) if (ch_on(b)) flip(b);
  for (int b = 0; b < 25; b++) if (ch_on(b)) flip(b);
  repeat (6) @(posedge clk);
  rd_status(s);
  expect_eq("STS_STICKY before presetn", s[0], FLAG_RD);
  for (int b = 0; b < 25; b++)
    if (ch_on(b)) expect_eq($sformatf("counter %0d before presetn", b), cnt_of(s, b),
                            (CNT_MAX < 2) ? CNT_MAX : 2);
  // presetn between two edges, held 3 edges, released at a falling edge
  presetn_pulse(3);
  wait_quiet();
  tc001_cfg_reset("after presetn");
  tc001_read_all("after presetn");
endtask
