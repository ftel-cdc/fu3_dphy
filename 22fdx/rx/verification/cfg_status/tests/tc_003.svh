// TC-003 REQ-029, REQ-030, REQ-419, REQ-395, REQ-210, REQ-407, REQ-428, REQ-429, REQ-413
// Lane map and polarity: CFG_LANE written with every value of bits 11:0 and random upper bits; the
// read value is masked for the configuration (Table 6-2: low log2(PARA_NUM_LANES) bits of each
// lane_map field below PARA_NUM_LANES, low PARA_NUM_LANES bits of lane_pol); cfg_lane_map field x
// is the low PARA_LANE_SEL_W bits of lane_map field x with the bits not kept at 0, cfg_lane_pol the
// low PARA_NUM_LANES bits of lane_pol (Part 4 section 2).

task automatic tc_003();
  bit [31:0] v, d;
  for (int i = 0; i < 4096; i++) begin
    v = {20'($urandom), 12'(i)};
    wr(A_LANE, v);
    expect_cfg(6, v);
    rd(A_LANE, d);
    expect_eq($sformatf("CFG_LANE after writing %h", v), d, v & LANE_RD);
  end
  wr(A_LANE, RST_VAL[6]);
  expect_cfg(6, RST_VAL[6]);
endtask
