// TC-001 Count: the enable High for 300 cycles, so the count wraps once, then Low (REQ-001, REQ-002,
// REQ-004).
task automatic tc_001();
  en <= 1'b1;
  cycles(300);
  en <= 1'b0;
  cycles(6);
endtask
