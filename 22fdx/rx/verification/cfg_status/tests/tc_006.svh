// TC-006 REQ-029, REQ-030, REQ-055, REQ-395, REQ-212, REQ-216, REQ-407, REQ-430, REQ-431, REQ-414,
// REQ-415
// Lane states: every code of Table 6-3 and every other value of the state inputs on the clock lane
// (4 bits) and on each data lane (5 bits), read in STS_STATE at cl_state 3:0 and dl_state_x at
// 5x+12 to 5x+8; fields of lanes at or above PARA_NUM_LANES read 0 (no input). A state change in
// the setup cycle of the read is seen, one in the first access cycle gives the old or the new state
// in each field (no synchronizer, §4.10), one in the second access cycle is not seen.

function automatic bit [31:0] tc006_pack(input bit [3:0] cl, input bit [N*5-1:0] dl);
  bit [31:0] v;
  v = '0;
  v[3:0] = cl;
  for (int x = 0; x < N; x++) v[5*x+8 +: 5] = dl[5*x +: 5];
  return v;
endfunction

task automatic tc_006();
  bit [31:0]    d, e_old, e_new;
  bit [3:0]     cl_new;
  bit [N*5-1:0] dl_new;
  int           s;
  bit           ok;
  for (int v = 0; v < 32; v++) begin
    @(negedge clk);
    cl_state = 4'(v);
    for (int x = 0; x < N; x++) dl_state[5*x +: 5] = 5'(v + 9 * x);
    rd(A_STATE, d);
    expect_eq($sformatf("STS_STATE with the inputs at %0d", v), d, tc006_pack(cl_state, dl_state));
  end
  for (int i = 0; i < 90; i++) begin
    e_old  = tc006_pack(cl_state, dl_state);
    cl_new = ~cl_state;
    for (int x = 0; x < N; x++) dl_new[5*x +: 5] = 5'($urandom_range(16, 0)) ^ 5'h10;
    e_new  = tc006_pack(cl_new, dl_new);
    s      = slot_now() + 3;
    fork
      begin
        wait_slot(s + i % 3);
        cl_state = cl_new;
        dl_state = dl_new;
      end
    join_none
    rd(A_STATE, d, s);
    if (i % 3 == 0) expect_eq("STS_STATE, change in the setup cycle", d, e_new);
    if (i % 3 == 2) expect_eq("STS_STATE, change in the second access cycle", d, e_old);
    if (i % 3 == 1) begin
      ok = (d[3:0] == e_old[3:0]) || (d[3:0] == e_new[3:0]);
      for (int x = 0; x < N; x++)
        ok &= (d[5*x+8 +: 5] == e_old[5*x+8 +: 5]) || (d[5*x+8 +: 5] == e_new[5*x+8 +: 5]);
      if (!ok || (d & ~STATE_RD) != 0)
        sb_error($sformatf("STS_STATE %h, change in the first access cycle: old %h new %h", d,
                           e_old, e_new));
    end
  end
endtask
